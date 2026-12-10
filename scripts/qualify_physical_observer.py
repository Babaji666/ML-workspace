"""Read-only standalone Windows physical interface transition rehearsal."""

import argparse
import ctypes as ct
import json
import math
import queue
import sys
import threading
import time
from pathlib import Path

from ml_workspace.llm_offline import IpRow, LinkRow, validate_layout

PERIOD_NS = 50_000_000
BRACKET_NS = 150_000_000
TIMEOUT_SECONDS = 45
QUERY_TIMEOUT_SECONDS = 0.5
ERROR_NOT_FOUND = 1168
DOWN_OPER_STATES = {2, 6, 7}


def classify(media, oper, admin, ip):
    if any(value is True for value in ip):
        if media == 1 and oper == 1 and admin == 1:
            return "up"
        if media == 2 or oper in DOWN_OPER_STATES or admin == 2:
            return "contradictory"
        return "unknown"
    if media == 2 and oper in DOWN_OPER_STATES:
        return "down"
    if media == 1 and oper == 1 and admin == 1 and False in ip:
        return "link_only"
    return "unknown"


def transition_bracket(down, up, *, clock_resolution_ns=0):
    if down is None or down["state"] not in {"down", "link_only"} or up["state"] != "up":
        raise RuntimeError("Transition endpoints were not independently verified.")
    earliest, latest = down["begin_ns"], up["end_ns"]
    if not earliest <= down["end_ns"] <= up["begin_ns"] <= latest:
        raise RuntimeError("Transition sample times overlap or are unordered.")
    earliest -= clock_resolution_ns
    latest += clock_resolution_ns
    if latest - earliest > BRACKET_NS:
        raise RuntimeError("Transition bracket exceeded the 150 ms observer budget.")
    return {"earliest_ns": earliest, "latest_ns": latest, "width_ns": latest - earliest}


class NativeObserver:
    def __init__(self, index):
        validate_layout()
        self.api = ct.WinDLL("iphlpapi")
        self.api.GetIfEntry2.argtypes = (ct.POINTER(LinkRow),)
        self.api.GetIpInterfaceEntry.argtypes = (ct.POINTER(IpRow),)
        self.api.ConvertInterfaceGuidToLuid.argtypes = (
            ct.POINTER(ct.c_uint32 * 4),
            ct.POINTER(ct.c_uint64),
        )
        row = LinkRow(index=index)
        code = self.api.GetIfEntry2(ct.byref(row))
        if code or not self.physical(row) or not row.luid or not any(row.guid):
            raise RuntimeError("Selected index did not resolve to a verified physical adapter.")
        self.guid = row.guid[:]
        self.kind = row.kind

    @staticmethod
    def physical(row):
        return bool(row.flags & 1) and not (row.flags & 2) and row.kind != 24

    def link(self):
        guid = (ct.c_uint32 * 4)(*self.guid)
        luid = ct.c_uint64()
        code = self.api.ConvertInterfaceGuidToLuid(ct.byref(guid), ct.byref(luid))
        if code or not luid:
            raise OSError(f"Adapter GUID lookup failed ({code}).")
        row = LinkRow(luid=luid.value)
        code = self.api.GetIfEntry2(ct.byref(row))
        if code:
            raise OSError(f"Physical media query failed ({code}).")
        if row.guid[:] != self.guid or not self.physical(row):
            raise RuntimeError("Physical adapter identity changed.")
        return row

    def sample(self):
        first = self.link()
        ip = []
        for family in (2, 23):
            row = IpRow(family=family, luid=first.luid, index=first.index)
            code = self.api.GetIpInterfaceEntry(ct.byref(row))
            if code == ERROR_NOT_FOUND:
                ip.append(None)
            elif code:
                raise OSError(f"IPv{4 if family == 2 else 6} state query failed ({code}).")
            elif (row.family, row.luid, row.index) != (family, first.luid, first.index):
                raise RuntimeError("IP interface identity did not match the physical adapter.")
            elif row.connected not in (0, 1):
                raise RuntimeError("Unexpected native IP connectivity value.")
            else:
                ip.append(bool(row.connected))
        last = self.link()
        fields = ("luid", "index", "status", "media_status", "admin_status")
        if any(getattr(first, field) != getattr(last, field) for field in fields):
            return {"state": "unstable"}
        return {
            "state": classify(last.media_status, last.status, last.admin_status, tuple(ip)),
            "media": last.media_status,
            "oper": last.status,
            "admin": last.admin_status,
            "ipv4_connected": ip[0],
            "ipv6_connected": ip[1],
        }


class ProcessMemory(ct.Structure):
    _fields_ = [
        ("size", ct.c_uint32),
        ("faults", ct.c_uint32),
        ("counters", ct.c_size_t * 9),
    ]


def observe(index, report, samples_only=0, *, armed_file=None, cue_file=None):
    kernel = ct.WinDLL("kernel32")
    kernel.GetCurrentProcess.restype = ct.c_void_p
    kernel.K32GetProcessMemoryInfo.argtypes = (
        ct.c_void_p,
        ct.POINTER(ProcessMemory),
        ct.c_uint32,
    )
    handle = kernel.GetCurrentProcess()

    def private_commit():
        memory = ProcessMemory(ct.sizeof(ProcessMemory))
        if not kernel.K32GetProcessMemoryInfo(handle, ct.byref(memory), memory.size):
            return None
        return memory.counters[-1]

    initial_commit = peak_commit = private_commit()

    requests = queue.Queue(maxsize=1)
    results = queue.Queue(maxsize=1)

    def worker():
        native = None
        while requests.get():
            try:
                if native is None:
                    native = NativeObserver(index)
                results.put(native.sample())
            except Exception as error:
                results.put(error)

    samples = report["samples"]
    origin_cpu = time.process_time()
    origin_perf = time.perf_counter_ns()
    resolution_ns = math.ceil(time.get_clock_info("monotonic").resolution * 1e9)
    origin = time.monotonic_ns()
    threading.Thread(target=worker, daemon=True).start()
    scheduled = origin
    last_down = first_up = None
    stable_down = 0
    missed = 0
    try:
        while time.monotonic_ns() - origin < TIMEOUT_SECONDS * 1_000_000_000:
            begin = time.monotonic_ns()
            query_start = time.perf_counter_ns()
            requests.put_nowait(True)
            try:
                result = results.get(timeout=QUERY_TIMEOUT_SECONDS)
            except queue.Empty:
                samples.append(
                    {
                        "state": "timeout",
                        "begin_ns": begin,
                        "end_ns": time.monotonic_ns(),
                    }
                )
                missed += 1
                raise RuntimeError("Native observation timed out.") from None
            end = time.monotonic_ns()
            query_ns = time.perf_counter_ns() - query_start
            if isinstance(result, Exception):
                samples.append(
                    {
                        "state": "query_error",
                        "begin_ns": begin,
                        "end_ns": end,
                        "error": str(result),
                        "query_ns": query_ns,
                    }
                )
                if isinstance(result, RuntimeError):
                    raise result
                result = {"state": "unknown"}
            else:
                samples.append(dict(result, begin_ns=begin, end_ns=end, query_ns=query_ns))
            commit = private_commit()
            if commit is not None and (peak_commit is None or commit > peak_commit):
                peak_commit = commit
            if samples_only and len(samples) >= samples_only:
                return
            if not samples_only:
                state = result["state"]
                if state == "contradictory":
                    raise RuntimeError("Media and IP connectivity observations contradicted.")
                if state == "down":
                    report["last_verified_media_down"] = samples[-1]
                if "cue_ns" not in report:
                    stable_down = stable_down + 1 if state == "down" else 0
                    if cue_file is None and stable_down >= 3:
                        last_down = samples[-1]
                        report["cue_ns"] = time.monotonic_ns()
                        print("Reconnect the selected physical adapter now.", flush=True)
                    elif cue_file is not None:
                        if state == "down":
                            last_down = samples[-1]
                        if stable_down >= 3 and not armed_file.exists():
                            armed_file.touch()
                        if armed_file.exists() and state == "up" and not cue_file.exists():
                            raise RuntimeError("The adapter connected before the generation cue.")
                        if cue_file.exists():
                            report["cue_ns"] = int(cue_file.read_text(encoding="ascii"))
                            if state == "up":
                                first_up = samples[-1]
                elif state in {"down", "link_only"}:
                    last_down = samples[-1]
                    first_up = None
                elif state == "up":
                    if first_up is None:
                        first_up = samples[-1]
                    else:
                        report["last_verified_down"] = last_down
                        report["first_verified_up"] = first_up
                        report["transition_bracket"] = transition_bracket(
                            last_down, first_up, clock_resolution_ns=resolution_ns
                        )
                        return
                else:
                    first_up = last_down = None
            scheduled += PERIOD_NS
            while scheduled <= end:
                missed += 1
                scheduled += PERIOD_NS
            time.sleep(max(0, scheduled - time.monotonic_ns()) / 1e9)
        raise RuntimeError("No qualified physical transition was observed within 45 seconds.")
    finally:
        try:
            requests.put_nowait(False)
        except queue.Full:
            pass
        elapsed = (time.perf_counter_ns() - origin_perf) / 1e9

        def p95(values):
            return sorted(values)[math.ceil(len(values) * 0.95) - 1] if values else None

        gaps = [(b["begin_ns"] - a["begin_ns"]) / 1e6 for a, b in zip(samples, samples[1:])]
        latency = [sample["query_ns"] / 1e6 for sample in samples if "query_ns" in sample]
        cpu = time.process_time() - origin_cpu
        report["metrics"] = {
            "elapsed_seconds": elapsed,
            "scheduled_period_ms": PERIOD_NS / 1e6,
            "monotonic_clock_resolution_ms": time.get_clock_info("monotonic").resolution * 1000,
            "sample_count": len(samples),
            "missed_schedule_slots": missed,
            "inconclusive_samples": sum(
                sample["state"] in {"unknown", "unstable", "query_error", "timeout"}
                for sample in samples
            ),
            "interval_p95_ms": p95(gaps),
            "interval_max_ms": max(gaps, default=None),
            "query_p95_ms": p95(latency),
            "query_max_ms": max(latency, default=None),
            "process_cpu_seconds": cpu,
            "process_cpu_pct_one_core": cpu * 100 / elapsed,
            "incremental_sampled_peak_private_commit_bytes": (
                peak_commit - initial_commit if initial_commit is not None else None
            ),
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--interface-index", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--samples-only", type=int, choices=range(1, 121), metavar="1..120")
    parser.add_argument("--armed-file", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--cue-file", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if bool(args.armed_file) != bool(args.cue_file):
        parser.error("External cue mode requires both marker paths.")
    if sys.platform != "win32" or args.interface_index < 1:
        parser.error("A Windows interface index is required.")
    report = {"interface_index_at_start": args.interface_index, "samples": []}
    with args.output.open("x", encoding="utf-8") as target:
        try:
            observe(
                args.interface_index,
                report,
                args.samples_only or 0,
                armed_file=args.armed_file,
                cue_file=args.cue_file,
            )
            report["status"] = "static_samples" if args.samples_only else "passed"
        except (RuntimeError, KeyboardInterrupt) as error:
            report["status"] = "inconclusive"
            report["error"] = str(error)
        finally:
            json.dump(report, target, indent=2)
            target.write("\n")
    print(f"{report['status']}. Results at {args.output.resolve()}", flush=True)
    return int(report["status"] == "inconclusive")


if __name__ == "__main__":
    raise SystemExit(main())
