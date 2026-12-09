"""Temporary administrator-run network isolation trial for a single AppContainer."""

import argparse
import ctypes as ct
import ipaddress
import json
import os
import re
import shutil
import socket
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import httpx
from probe_lab_appcontainer import check_token, checked, hresult, native_apis, suspended_job
from qualify_lab_offline import DIGEST, MODEL, OVERHEAD, Results, verified_runtime

from ml_workspace.llm_contracts import GenerateRequest, evaluate_answer
from ml_workspace.llm_ollama import PORT, Session, sha256
from ml_workspace.llm_windows import api, exited, job_metrics, name_for, owns_listener, stop
from ml_workspace.profile_worker import _worker_job

SYSTEM = Path(os.environ["SystemRoot"]) / "System32"
PS = SYSTEM / "WindowsPowerShell/v1.0/powershell.exe"
NET = SYSTEM / "CheckNetIsolation.exe"
PREFIX = "MLWorkspace.Trial."
RANGES = (
    "0.0.0.0-127.0.0.0",
    "127.0.0.2-255.255.255.255",
    "::2-ffff:ffff:ffff:ffff:ffff:ffff:ffff:ffff",
)
TARGETS = ("1.1.1.1", "2606:4700:4700::1111")


def ps(code):
    result = subprocess.run(
        [
            str(PS),
            "-NoProfile",
            "-NonInteractive",
            "-Command",
            "$ErrorActionPreference='Stop';" + code,
        ],
        capture_output=True,
        check=False,
        timeout=25,
    )
    if result.returncode:
        raise RuntimeError(result.stderr.decode(errors="replace") or "PowerShell command failed.")
    return result.stdout.decode(errors="replace").strip()


def sid_text(sid, kernel, advapi):
    text = ct.c_wchar_p()
    advapi.ConvertSidToStringSidW.argtypes = (ct.c_void_p, ct.POINTER(ct.c_wchar_p))
    kernel.LocalFree.argtypes = (ct.c_void_p,)
    kernel.LocalFree.restype = ct.c_void_p
    checked(advapi.ConvertSidToStringSidW(sid, ct.byref(text)))
    try:
        return text.value
    finally:
        kernel.LocalFree(text)


def exemption(action, sid):
    return subprocess.run(
        [str(NET), "LoopbackExempt", action, "-p=" + sid],
        capture_output=True,
        check=True,
        timeout=15,
    )


def firewall(name, sid, *, create):
    if create:
        remote = ",".join("'" + address + "'" for address in RANGES)
        ps(
            f"New-NetFirewallRule -PolicyStore PersistentStore -Name '{name}' "
            f"-DisplayName '{name}' -Package '{sid}' -Direction Outbound -Action Block "
            f"-Profile Any -RemoteAddress @({remote}) | Out-Null"
        )
    else:
        ps(
            f"$r=Get-NetFirewallRule -PolicyStore PersistentStore -Name '{name}' "
            "-ErrorAction SilentlyContinue;"
            f"if ($r) {{ if (($r | Get-NetFirewallApplicationFilter).Package -ne '{sid}') "
            "{throw 'Rule is outside the trial identity.'};$r | Remove-NetFirewallRule};"
            f"if (Get-NetFirewallRule -PolicyStore ActiveStore -Name '{name}' "
            "-ErrorAction SilentlyContinue) {throw 'Trial rule remains active.'}"
        )


def normalized_ranges(values):
    """Read explicit address intervals without accepting aliases or broadening coverage."""
    if isinstance(values, dict):
        if (
            set(values) != {"value", "Count"}
            or not isinstance(values["value"], list)
            or type(values["Count"]) is not int
            or values["Count"] != len(values["value"])
        ):
            raise ValueError("Unexpected Windows address array wrapper.")
        values = values["value"]
    if not isinstance(values, (list, tuple)) or not values:
        raise ValueError("Expected an explicit Windows address array.")
    ranges = set()
    for value in values:
        if not isinstance(value, str) or "%" in value:
            raise ValueError("Expected an unscoped IP address, network or range.")
        if "-" in value:
            first, last = map(ipaddress.ip_address, value.split("-", 1))
        elif "/" in value:
            network = ipaddress.ip_network(value)
            first, last = network.network_address, network.broadcast_address
        else:
            first = last = ipaddress.ip_address(value)
        if first.version != last.version or int(first) > int(last):
            raise ValueError("Invalid Windows address interval.")
        ranges.add((first, last))
    return ranges


def verify_policy(name, sid, *, diagnostics=None):
    state = json.loads(
        ps(
            f"$r=Get-NetFirewallRule -PolicyStore ActiveStore -Name '{name}';"
            "$a=$r | Get-NetFirewallApplicationFilter; $n=$r | Get-NetFirewallAddressFilter;"
            "if (@($r).Count -ne 1 -or @($a).Count -ne 1 -or @($n).Count -ne 1) "
            "{throw 'Expected one trial rule and its associated filters.'};"
            "[pscustomobject]@{package=$a.Package;enabled=$r.Enabled.ToString();"
            "direction=$r.Direction.ToString();action=$r.Action.ToString();"
            "remote=@($n.RemoteAddress | ForEach-Object {[string]$_});"
            "remote_provider=$n.RemoteAddress;"
            "disabled_profiles=@(Get-NetFirewallProfile -PolicyStore ActiveStore | "
            "Where-Object Enabled -ne True | Select-Object -ExpandProperty Name)} "
            "| ConvertTo-Json -Compress -Depth 6"
        )
    )

    if diagnostics is not None:
        diagnostics["policy_observation"] = state
    try:
        remote = normalized_ranges(state["remote"])
    except ValueError as error:
        raise RuntimeError("The active rule returned an invalid address filter.") from error

    if (
        state["package"] != sid
        or state["disabled_profiles"]
        or state["enabled"] != "True"
        or state["direction"] != "Outbound"
        or state["action"] != "Block"
        or remote != normalized_ranges(RANGES)
    ):
        raise RuntimeError("The package-scoped rule did not verify in the active policy.")
    return state


def independent_snapshot():
    listeners = json.loads(
        ps(
            "$r=@(Get-NetTCPConnection -LocalPort 11434 -State Listen "
            "-ErrorAction SilentlyContinue "
            "| Sort-Object LocalAddress,OwningProcess | Select-Object LocalAddress,OwningProcess);"
            "ConvertTo-Json -InputObject $r -Compress"
        )
    )
    version = None
    if any(row["LocalAddress"] in {"0.0.0.0", "127.0.0.1"} for row in listeners):
        with httpx.Client(trust_env=False, timeout=3, follow_redirects=False) as client:
            response = client.get("http://127.0.0.1:11434/api/version")
            response.raise_for_status()
            version = response.json()["version"]
    return {"listeners": listeners, "version": version}


def verify_members(job, sid, kernel, advapi):
    opener = api()
    data = (ct.c_size_t * 17)()
    checked(opener.QueryInformationJobObject(job, 3, ct.byref(data), ct.sizeof(data), None))
    header = ct.cast(data, ct.POINTER(ct.c_uint32))
    if header[0] != header[1] or not 0 < header[1] <= 8:
        raise RuntimeError("Could not enumerate all live sandbox processes.")
    start = 8 // ct.sizeof(ct.c_size_t)
    pids = list(data[start : start + header[1]])
    for pid in pids:
        process = opener.OpenProcess(0x1000, False, pid)
        checked(bool(process))
        try:
            check_token(advapi, kernel, process, sid)
        finally:
            opener.CloseHandle(process)
    return pids


def stage_model(runtime, scratch):
    relative = Path("manifests/registry.ollama.ai/library/qwen2.5/0.5b")
    source = runtime.models_root
    target = scratch / "models" / relative
    target.parent.mkdir(parents=True)
    shutil.copyfile(source / relative, target)
    if sha256(source / relative) != sha256(target):
        raise RuntimeError("Staged manifest digest differs.")
    blobs = scratch / "models/blobs"
    blobs.mkdir()
    manifest = json.loads(target.read_bytes())
    for layer in [manifest["config"], *manifest["layers"]]:
        name = layer["digest"].replace(":", "-")
        shutil.copyfile(source / "blobs" / name, blobs / name)
        if sha256(blobs / name) != layer["digest"][7:]:
            raise RuntimeError("Staged model digest differs.")
    return scratch / "models"


def environment(runtime, scratch, models):
    return {
        "SystemRoot": str(SYSTEM.parent),
        "WINDIR": str(SYSTEM.parent),
        "PATH": str(SYSTEM),
        "TEMP": str(scratch),
        "TMP": str(scratch),
        "HOME": str(scratch),
        "USERPROFILE": str(scratch),
        "LOCALAPPDATA": str(scratch),
        "APPDATA": str(scratch),
        "MLW_TRIAL_OLLAMA": str(runtime.executable),
        "MLW_TRIAL_SCRATCH": str(scratch),
        "OLLAMA_MODELS": str(models),
        "OLLAMA_HOST": f"127.0.0.1:{PORT}",
        "OLLAMA_NO_CLOUD": "1",
        "OLLAMA_NOPRUNE": "1",
        "OLLAMA_LLM_LIBRARY": "cpu",
        "CUDA_VISIBLE_DEVICES": "-1",
        "ROCR_VISIBLE_DEVICES": "-1",
        "GGML_VK_VISIBLE_DEVICES": "-1",
        "OLLAMA_NUM_PARALLEL": "1",
        "OLLAMA_MAX_LOADED_MODELS": "1",
        "OLLAMA_KEEP_ALIVE": "0",
        "NO_PROXY": "*",
    }


def grant_scratch(scratch, sid_string):
    subprocess.run(
        [str(SYSTEM / "icacls.exe"), str(scratch), "/grant", f"*{sid_string}:(OI)(CI)M"],
        capture_output=True,
        check=True,
        timeout=15,
    )


NETWORK_PROBE = r"""
param([string]$Save,[int]$Port,[string]$Name,[string]$OtherName,[switch]$Parent,
      [string]$Fixture='production')
$ErrorActionPreference='Stop'
$role=if ($Parent) {'parent'} else {'child'}
$scratch=$PSScriptRoot
trap {
    $detail=$_.Exception.Message + [Environment]::NewLine + $_.InvocationInfo.PositionMessage
    if ($detail.Length -gt 4096) { $detail=$detail.Substring(0,4096) }
    try { Set-Content -LiteralPath (Join-Path $scratch ($role + '.error.txt')) -Value $detail }
    catch { }
    exit 21
}
function Write-Report([string]$Path,$Value) {
    $Value | ConvertTo-Json -Compress | Set-Content -LiteralPath $Path -Encoding UTF8
    # Publish a marker only after Set-Content has closed the report.
    [IO.File]::Open($Path+'.done',[IO.FileMode]::CreateNew).Dispose()
}
if ($Parent) {
    $childOut=Join-Path $scratch 'child.json'
    $exe=Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
    $launch=[Diagnostics.ProcessStartInfo]::new()
    $launch.FileName=$exe
    $launch.UseShellExecute=$false
    $launch.CreateNoWindow=$true
    $launch.Arguments=@(
        '-NoProfile','-ExecutionPolicy','Bypass','-File',('"' + $PSCommandPath + '"'),
        ('"' + $childOut + '"'),$Port,$OtherName,$Name,'-Fixture',$Fixture
    ) -join ' '
    $child=[Diagnostics.Process]::Start($launch)
}
Write-Report (Join-Path $scratch ($role + '.ready.json')) @{
    pid=$PID; role=$role; temp=$env:TEMP; scratch=$scratch
}
$until=[DateTime]::UtcNow.AddSeconds(12)
while (!(Test-Path -LiteralPath (Join-Path $scratch 'proceed'))) {
    if ($Parent -and $child.HasExited) {
        Write-Report (Join-Path $scratch 'child.exit.json') @{pid=$child.Id; code=$child.ExitCode}
        throw 'Child exited before the start marker.'
    }
    if ([DateTime]::UtcNow -ge $until) { throw 'Timed out waiting for the start marker.' }
    Start-Sleep -Milliseconds 100
}
if (!$Parent) {
    if ($Fixture -eq 'crash') { exit 17 }
    if ($Fixture -eq 'hang') { Start-Sleep -Seconds 30 }
    if ($Fixture -eq 'denied') {
        Set-Content -LiteralPath (Join-Path $scratch 'blocked/write.txt') -Value 'test'
    }
}
function Test-TrialTcp([string]$Address,[int]$TargetPort) {
    $ip=[Net.IPAddress]::Parse($Address)
    $tcp=[Net.Sockets.TcpClient]::new($ip.AddressFamily)
    try {
        $pending=$tcp.ConnectAsync($ip,$TargetPort)
        if (!$pending.Wait(2500)) { return 'timeout' }
        return 'connected'
    } catch {
        $err=$_.Exception
        while ($err.InnerException) { $err=$err.InnerException }
        if ($err -is [Net.Sockets.SocketException]) { return $err.NativeErrorCode }
        throw
    } finally { $tcp.Dispose() }
}
function Test-TrialDnsUdp {
    $udp=[Net.Sockets.UdpClient]::new()
    try {
        $udp.Connect('1.1.1.1',53)
        [byte[]]$rootNsQuery=0,1,1,0,0,1,0,0,0,0,0,0,0,0,2,0,1
        [void]$udp.Send($rootNsQuery,$rootNsQuery.Length)
        return 'send accepted'
    } catch {
        $err=$_.Exception
        while ($err.InnerException) { $err=$err.InnerException }
        if ($err -is [Net.Sockets.SocketException]) { return $err.NativeErrorCode }
        throw
    } finally { $udp.Dispose() }
}
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class DnsTrial {
 [DllImport("dnsapi.dll", CharSet=CharSet.Unicode, ExactSpelling=true)]
 public static extern int DnsQuery_W(string name, ushort type, uint options,
    IntPtr servers, out IntPtr records, IntPtr reserved);
 [DllImport("dnsapi.dll")]
 public static extern void DnsRecordListFree(IntPtr records, int freeType);
}
'@
if ($Fixture -ne 'production') {
    Write-Report $Save @{pid=$PID; compiler_ready=($null -ne ('DnsTrial' -as [type]));
                       temp=$env:TEMP; scratch=$scratch; configured_scratch=$env:MLW_TRIAL_SCRATCH;
                       home=$env:USERPROFILE; model_store=$env:OLLAMA_MODELS}
} else {
$records=[IntPtr]::Zero
try {
    # Query the Windows DNS API with its cache bypass flag. Require explicit access denial.
    $dns=[DnsTrial]::DnsQuery_W($Name,1,8,[IntPtr]::Zero,[ref]$records,[IntPtr]::Zero)
} finally {
    if ($records -ne [IntPtr]::Zero) { [DnsTrial]::DnsRecordListFree($records,1) }
}
Write-Report $Save ([pscustomobject]@{
    pid=$PID; ipv4=(Test-TrialTcp '1.1.1.1' 443)
    ipv6=(Test-TrialTcp '2606:4700:4700::1111' 443)
    dns_status=$dns; direct_dns_udp=(Test-TrialDnsUdp)
    loopback=(Test-TrialTcp '127.0.0.1' $Port)
})
}
if ($Parent) {
    if (!$child.WaitForExit(15000)) { throw 'Timed out waiting for child completion.' }
    Write-Report (Join-Path $scratch 'child.exit.json') @{pid=$child.Id; code=$child.ExitCode}
    if ($child.ExitCode -ne 0) { exit 2 }
}
"""


def check_network(results, sid, kernel, advapi, scratch, env, operation):
    # No prompts or workspace data go to these connectivity controls.
    results.report["network_controls"] = {"tcp": {}}
    controls = results.report["network_controls"]
    for address in TARGETS:
        try:
            with socket.create_connection((address, 443), timeout=4):
                controls["tcp"][address] = "connected"
        except OSError as error:
            controls["tcp"][address] = str(error)
            raise RuntimeError("The host control could not reach " + address) from error
    dns_suffix = ".1-1-1-1.sslip.io"
    socket.getaddrinfo(uuid4().hex + dns_suffix, None, family=socket.AF_INET)
    names = [uuid4().hex + dns_suffix for _ in range(2)]
    controls["uncached_dns_names"] = names
    observed = run_report_probe(results, sid, kernel, advapi, scratch, env, operation, names)
    results.report["sandbox_network"] = observed
    validate_network(observed, results.report["probe_observation"]["verified_members"])


def read_probe_file(path, *, text=False):
    if not text and not path.with_name(path.name + ".done").is_file():
        return None
    if not path.is_file():
        return None
    with path.open("rb") as source:
        payload = source.read(8193)
    if len(payload) > 8192:
        raise ValueError(f"{path.name} exceeds the report limit.")
    content = payload.decode("utf-8-sig", errors="replace" if text else "strict")
    if text:
        return content
    value = json.loads(content)
    if not isinstance(value, dict):
        raise ValueError(f"{path.name} is not a JSON object.")
    return value


def process_exit(kernel, handle):
    if kernel.WaitForSingleObject(handle, 0) != 0:
        return None
    code = ct.c_uint32()
    checked(kernel.GetExitCodeProcess(handle, ct.byref(code)))
    return code.value


def collect_probe_files(scratch, observation):
    errors = observation.setdefault("collection_errors", [])

    def read(name, *, text=False):
        try:
            return read_probe_file(scratch / name, text=text)
        except (OSError, ValueError) as error:
            errors.append(f"{name}: {error}")
            return None

    roles = ("parent", "child")
    observation["reports"] = {role: read(role + ".json") for role in roles}
    observation["ready"] = {role: read(role + ".ready.json") for role in roles}
    observation["diagnostics"] = {role: read(role + ".error.txt", text=True) for role in roles}
    observation["child_exit"] = read("child.exit.json")


def run_report_probe(
    results,
    sid,
    kernel,
    advapi,
    scratch,
    env,
    operation,
    names,
    *,
    fixture="production",
    completion_ms=35_000,
):
    probe_script = scratch / "network.ps1"
    probe_script.write_text(NETWORK_PROBE, encoding="utf-8-sig")
    observation = {"parent_exit": None, "verified_members": []}
    results.report["probe_observation"] = observation
    with socket.socket() as server:
        server.bind(("127.0.0.1", 0))
        server.listen(4)
        with suspended_job(
            sid,
            kernel,
            advapi,
            PS,
            [
                "-NoProfile",
                "-NonInteractive",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(probe_script),
                str(scratch / "parent.json"),
                str(server.getsockname()[1]),
                *names,
                "-Parent",
                "-Fixture",
                fixture,
            ],
            env=env,
            job_name=name_for(operation),
        ) as (process, job):
            try:
                deadline = time.monotonic() + 10
                while True:
                    code = process_exit(kernel, process.process)
                    if code is not None:
                        raise RuntimeError(f"Sandbox parent exited before readiness (code {code}).")
                    parent = read_probe_file(scratch / "parent.ready.json")
                    child = read_probe_file(scratch / "child.ready.json")
                    if parent is not None and child is not None:
                        break
                    if time.monotonic() >= deadline:
                        raise RuntimeError("Sandbox parent or child readiness timed out.")
                    time.sleep(0.05)
                members = verify_members(job, sid, kernel, advapi)
                pids = [parent.get("pid"), child.get("pid")]
                if (
                    parent.get("role") != "parent"
                    or child.get("role") != "child"
                    or pids[0] != process.pid
                    or pids[0] == pids[1]
                    or any(type(pid) is not int or pid not in members for pid in pids)
                ):
                    raise RuntimeError(
                        "Sandbox readiness receipt has an unverified process identity."
                    )
                observation["verified_members"] = pids
                (scratch / "proceed").touch(exist_ok=False)
                if kernel.WaitForSingleObject(process.process, completion_ms) != 0:
                    raise RuntimeError("Sandbox connectivity probes timed out.")
            finally:
                observation["parent_exit"] = process_exit(kernel, process.process)
                collect_probe_files(scratch, observation)
    child_exit = observation["child_exit"]
    if (
        observation["parent_exit"] != 0
        or child_exit is None
        or child_exit.get("code") != 0
        or child_exit.get("pid") != pids[1]
    ):
        raise RuntimeError(
            f"Sandbox probe exit check failed: parent={observation['parent_exit']}, "
            f"child={child_exit}. See probe_observation in results.json."
        )
    reports = [observation["reports"][role] for role in ("parent", "child")]
    if any(row is None for row in reports):
        raise RuntimeError("A sandbox process exited without its report. See probe_observation.")
    if [row.get("pid") for row in reports] != pids:
        raise RuntimeError("Sandbox report process identity did not match readiness.")
    return reports


def qualify_report_transport(results, *, fault="none"):
    """Exercise production process and file handshakes without network or firewall changes."""
    userenv, kernel, advapi = native_apis()
    runtime = type("FixtureRuntime", (), {"executable": PS})()
    operation = uuid4().hex
    name = PREFIX + operation
    sid = ct.c_void_p()
    hresult(
        userenv.CreateAppContainerProfile(
            name, name, "Report transport fixture", None, 0, ct.byref(sid)
        )
    )
    try:
        text = sid_text(sid, kernel, advapi)
        with tempfile.TemporaryDirectory(prefix="mlw-report-") as folder:
            scratch = Path(folder)
            grant_scratch(scratch, text)
            if fault == "denied":
                # Windows denies a file write at a directory path.
                (scratch / "blocked/write.txt").mkdir(parents=True)
            run_report_probe(
                results,
                sid,
                kernel,
                advapi,
                scratch,
                environment(runtime, scratch, scratch),
                operation,
                ("unused", "unused"),
                fixture=fault,
                completion_ms=3000 if fault == "hang" else 15_000,
            )
            # The Ollama launcher uses this same environment and explicit log destination.
            with suspended_job(
                sid,
                kernel,
                advapi,
                PS,
                [
                    "-NoProfile",
                    "-NonInteractive",
                    "-Command",
                    "& { 'launcher log fixture' } *> "
                    "(Join-Path $env:MLW_TRIAL_SCRATCH 'runtime.log')",
                ],
                env=environment(runtime, scratch, scratch),
                job_name=name_for(operation),
            ) as (process, _):
                if kernel.WaitForSingleObject(process.process, 5000) != 0:
                    raise RuntimeError("Sandbox launcher log fixture timed out.")
                if process_exit(kernel, process.process) != 0:
                    raise RuntimeError("Sandbox launcher log fixture exited with an error.")
                log = (scratch / "runtime.log").read_text(encoding="utf-16")
                if log.strip() != "launcher log fixture":
                    raise RuntimeError("Sandbox launcher did not write the expected log.")
                results.report["runtime_log_path_verified"] = True
    finally:
        try:
            clean_jobs(operation)
        finally:
            advapi.FreeSid(sid)
            remove_profile(userenv, name)
        results.report["transport_cleanup_confirmed"] = True


def validate_network(observed, members):
    if len(observed) != 2 or len({row["pid"] for row in observed}) != 2:
        raise RuntimeError("Two distinct sandbox processes did not provide evidence.")
    for row in observed:
        if (
            row["pid"] not in members
            or row["ipv4"] != 10013
            or row["ipv6"] != 10013
            or row["dns_status"] not in {5, 10013}
            or row["direct_dns_udp"] != 10013
            or row["loopback"] != "connected"
        ):
            raise RuntimeError("Isolation evidence was inconclusive. No prompt sent.")


def qualify_qwen(results, runtime, sid, kernel, advapi, scratch, env, operation, name, sid_string):
    log_path = scratch / "runtime.log"
    try:
        with suspended_job(
            sid,
            kernel,
            advapi,
            PS,
            [
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                "& $env:MLW_TRIAL_OLLAMA serve *> (Join-Path $env:MLW_TRIAL_SCRATCH 'runtime.log');"
                " exit $LASTEXITCODE",
            ],
            env=env,
            job_name=name_for(operation),
        ) as (process, job):
            deadline = time.monotonic() + 20
            while time.monotonic() < deadline:
                code = process_exit(kernel, process.process)
                if code is not None:
                    raise RuntimeError(
                        f"Restricted Ollama launcher exited during startup (code {code})."
                    )
                if log_path.exists():
                    with log_path.open("rb") as source:
                        data = source.read(512 * 1024)
                    codec = "utf-16" if data.startswith(b"\xff\xfe") else "utf-8"
                    if "Ollama cloud disabled: true" in data.decode(
                        codec, errors="replace"
                    ) and owns_listener(job, PORT, runtime.executable):
                        break
                time.sleep(0.15)
            else:
                raise RuntimeError("Owned listener or cloud-disabled startup could not verify.")
            verify_policy(name, sid_string)
            results.report["startup_members"] = verify_members(job, sid, kernel, advapi)
            request = GenerateRequest(
                model=MODEL, digest=DIGEST, prompt="Reply with OK.", output_tokens=16
            )
            with httpx.Client(
                base_url=f"http://127.0.0.1:{PORT}",
                trust_env=False,
                follow_redirects=False,
                timeout=15,
            ) as client:
                session = Session(client, request, {"template_token_upper_bound": OVERHEAD})
                identity = session.identity()
                pieces, runner_pids = [], []

                def fragment(text):
                    if not pieces:
                        runner_pids.extend(verify_members(job, sid, kernel, advapi))
                    pieces.append(text)

                watchdog = threading.Timer(30, stop, args=(operation,))
                watchdog.start()
                try:
                    metrics, settings = session.generate("", request.prompt, fragment)
                finally:
                    watchdog.cancel()
                    watchdog.join()
                if not pieces or len(runner_pids) < 3 or identity != session.identity():
                    raise RuntimeError("Inference output or live runner identity did not verify.")
            output = "".join(pieces)
            results.report["inference"] = {
                "identity": identity,
                "output": output,
                "frames": len(pieces),
                "metrics": metrics,
                "settings": settings,
                "runner_pids": runner_pids,
                "reference": evaluate_answer(output, "OK"),
                "job": job_metrics(operation),
            }
    finally:
        if log_path.exists():
            with log_path.open("rb") as source:
                results.log(source.read(512 * 1024))


def clean_jobs(operation):
    for key in (operation, operation + "-loopback"):
        stop(key)
        deadline = time.monotonic() + 10
        while not exited(key):
            if time.monotonic() >= deadline:
                raise RuntimeError("Trial job is still active. Its filters were kept in place.")
            time.sleep(0.05)


def remove_exemption(sid):
    def listed():
        report = subprocess.check_output([str(NET), "LoopbackExempt", "-s"], timeout=15)
        return sid.encode() in report or sid.encode("utf-16-le") in report

    if listed():
        exemption("-d", sid)
    if listed():
        raise RuntimeError("The trial loopback exemption is still present.")


def remove_profile(userenv, name):
    status = userenv.DeleteAppContainerProfile(name)
    if status & 0xFFFFFFFF not in {0, 0x80070002, 0x80070490}:
        hresult(status)


def clean_trial(userenv, operation, name, sid):
    clean_jobs(operation)
    try:
        remove_exemption(sid)
    finally:
        try:
            firewall(name, sid, create=False)
        finally:
            remove_profile(userenv, name)


def run_trial(root, results):
    before = independent_snapshot()
    results.report["independent_before"] = before
    runtime = verified_runtime(root, results)
    with socket.socket() as probe:
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        probe.bind(("127.0.0.1", PORT))
    userenv, kernel, advapi = native_apis()
    operation = uuid4().hex
    name = PREFIX + operation
    scratch = Path(tempfile.gettempdir()) / ("mlw-isolation-" + operation)
    sid = ct.c_void_p()
    hresult(
        userenv.CreateAppContainerProfile(
            name, name, "Disposable ML Workspace isolation trial", None, 0, ct.byref(sid)
        )
    )
    recorded = False
    try:
        sid_string = sid_text(sid, kernel, advapi)
        if not re.fullmatch(r"S-1-15-2-(?:[0-9]+-){6}[0-9]+", sid_string):
            raise RuntimeError("Unexpected sandbox SID format.")
        state = {"operation": operation, "name": name, "sid": sid_string}
        (results.folder / "rollback.json").write_text(json.dumps(state, indent=2), encoding="utf-8")
        recorded = True
        try:
            scratch.mkdir()
            models = stage_model(runtime, scratch)
            (scratch / ".ollama").mkdir()
            (scratch / ".ollama/server.json").write_text('{"disable_ollama_cloud":true}')
            grant_scratch(scratch, sid_string)
            env = environment(runtime, scratch, models)
            firewall(name, sid_string, create=True)
            results.report["effective_policy"] = verify_policy(
                name, sid_string, diagnostics=results.report
            )
            exemption("-a", sid_string)
            with (results.folder / "loopback.log").open("wb") as log:
                helper = subprocess.Popen(
                    [str(NET), "LoopbackExempt", "-is", "-p=" + sid_string],
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )
            try:
                with _worker_job(
                    SimpleNamespace(sentinel=int(helper._handle)),
                    256 * 1024**2,
                    single_process=True,
                    name=name_for(operation + "-loopback"),
                ):
                    check_network(results, sid, kernel, advapi, scratch, env, operation)
                    if helper.poll() is not None:
                        raise RuntimeError("Inbound loopback helper did not stay active.")
                    qualify_qwen(
                        results,
                        runtime,
                        sid,
                        kernel,
                        advapi,
                        scratch,
                        env,
                        operation,
                        name,
                        sid_string,
                    )
            finally:
                if helper.poll() is None:
                    helper.terminate()
                helper.wait(timeout=8)
        finally:
            clean_trial(userenv, operation, name, sid_string)
            remove_scratch(operation)
            results.report["cleanup"] = "owned jobs, rule, exemption, profile and scratch cleared"
    finally:
        advapi.FreeSid(sid)
        if not recorded:
            remove_profile(userenv, name)
        results.report["independent_after"] = independent_snapshot()
        if results.report["independent_after"] != before:
            raise RuntimeError("Independent Ollama state differed after the trial.")
        if results.report.get("inference"):
            after = []
            for address in TARGETS:
                with socket.create_connection((address, 443), timeout=4):
                    after.append(address)
            results.report["host_tcp_after"] = after


def remove_scratch(operation):
    scratch = Path(tempfile.gettempdir()).resolve() / ("mlw-isolation-" + operation)
    if scratch.exists():
        if scratch.resolve() != scratch:
            raise RuntimeError("Trial scratch path has an unexpected redirect.")
        shutil.rmtree(scratch)


def rollback(path):
    record = json.loads(path.read_bytes())
    operation, name = record["operation"], record["name"]
    if not re.fullmatch("[0-9a-f]{32}", operation) or name != PREFIX + operation:
        raise ValueError("Invalid ML Workspace trial identity.")
    userenv, kernel, advapi = native_apis()
    sid = ct.c_void_p()
    userenv.DeriveAppContainerSidFromAppContainerName.argtypes = (
        ct.c_wchar_p,
        ct.POINTER(ct.c_void_p),
    )
    userenv.DeriveAppContainerSidFromAppContainerName.restype = ct.c_long
    hresult(userenv.DeriveAppContainerSidFromAppContainerName(name, ct.byref(sid)))
    try:
        text = sid_text(sid, kernel, advapi)
        if text != record["sid"]:
            raise RuntimeError("Rollback SID does not match the recorded identity.")
        clean_trial(userenv, operation, name, text)
        remove_scratch(operation)
    finally:
        advapi.FreeSid(sid)
    print("Removed only the recorded trial identity, policy and scratch.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models-dir", type=Path)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--rollback", type=Path)
    args = parser.parse_args()
    if not ct.windll.shell32.IsUserAnAdmin():
        parser.error("Use an administrator PowerShell session.")
    if args.rollback:
        rollback(args.rollback)
        return
    if not (args.models_dir and args.output_dir):
        parser.error("Specify the model store and evidence directory.")
    results = Results(args.output_dir)
    try:
        run_trial(args.models_dir, results)
        results.report["status"] = "trial passed; review required"
    except Exception as error:
        results.report["status"] = "failed or blocked"
        results.report["failure"] = str(error)
        raise
    finally:
        results.save()


if __name__ == "__main__":
    main()
