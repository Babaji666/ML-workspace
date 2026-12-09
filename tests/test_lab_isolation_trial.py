"""Check diagnostics and fail-closed conditions without administrator privileges."""

import importlib
import json
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows trial entry point")


@pytest.fixture
def trial(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    return importlib.import_module("qualify_lab_isolation")


def test_probe_requires_explicit_denial_and_known_child(trial):
    observation = {
        "ipv4": 10013,
        "ipv6": 10013,
        "direct_dns_udp": 10013,
        "dns_status": 5,
        "loopback": "connected",
    }
    rows = [dict(observation, pid=10), dict(observation, pid=20)]
    trial.validate_network(rows, [10, 20])
    with pytest.raises(RuntimeError, match="inconclusive"):
        trial.validate_network(rows, [10, 30])
    for key, value in (
        ("dns_status", 9003),
        ("direct_dns_udp", "send accepted"),
        ("ipv6", "timeout"),
        ("loopback", 10013),
    ):
        with pytest.raises(RuntimeError, match="inconclusive"):
            trial.validate_network([rows[0], rows[1] | {key: value}], [10, 20])


def test_policy_check_rejects_shared_scope_and_rollback_rejects_foreign_identity(
    trial, monkeypatch, tmp_path
):
    state = {
        "package": "sandbox",
        "disabled_profiles": [],
        "enabled": "True",
        "direction": "Outbound",
        "action": "Block",
        "remote": trial.RANGES,
    }
    monkeypatch.setattr(trial, "ps", lambda _: json.dumps(state))
    trial.verify_policy("trial", "sandbox")
    state["package"] = "unrelated"
    with pytest.raises(RuntimeError, match="did not verify"):
        trial.verify_policy("trial", "sandbox")
    record = tmp_path / "rollback.json"
    record.write_text(json.dumps({"operation": "0" * 32, "name": "Unrelated"}), encoding="utf-8")
    with pytest.raises(ValueError, match="identity"):
        trial.rollback(record)


def test_windows_powershell_wrapped_address_array_preserves_exact_scope(trial, monkeypatch):
    raw = trial.ps(
        "$remote=Write-Output -NoEnumerate ([string[]]@('0.0.0.0-127.0.0.0',"
        "'127.0.0.2-255.255.255.255','::2-ffff:ffff:ffff:ffff:ffff:ffff:ffff:ffff'));"
        "[pscustomobject]@{package='sandbox';enabled='True';direction='Outbound';"
        "action='Block';disabled_profiles=@();remote=$remote} | ConvertTo-Json -Compress -Depth 6"
    )
    payload = json.loads(raw)
    assert payload["remote"] == {"value": list(trial.RANGES), "Count": 3}
    monkeypatch.setattr(trial, "ps", lambda _: raw)
    trial.verify_policy("trial", "sandbox")

    payload["remote"]["Count"] = 2
    monkeypatch.setattr(trial, "ps", lambda _: json.dumps(payload))
    with pytest.raises(RuntimeError, match="invalid address filter"):
        trial.verify_policy("trial", "sandbox")


def test_windows_address_forms_keep_exact_bounds(trial):
    actual_forms = ["127.0.0.0/255.0.0.0", "::/127", "::2-ffff:ffff:ffff:ffff:ffff:ffff:ffff:ffff"]
    explicit = ["127.0.0.0-127.255.255.255", "::-::1", trial.RANGES[2]]
    assert trial.normalized_ranges(actual_forms) == trial.normalized_ranges(explicit)
    for invalid in ("Any", "LocalSubnet", "::1%7", "10.0.0.0-::1", "127.0.0.1-127.0.0.0"):
        with pytest.raises(ValueError):
            trial.normalized_ranges([invalid])


def test_changed_coverage_is_rejected_and_recorded(trial, monkeypatch):
    payload = {
        "package": "sandbox",
        "disabled_profiles": [],
        "enabled": "True",
        "direction": "Outbound",
        "action": "Block",
        "remote": [*trial.RANGES, "127.0.0.1"],
    }
    monkeypatch.setattr(trial, "ps", lambda _: json.dumps(payload))
    diagnostics = {}
    with pytest.raises(RuntimeError, match="did not verify"):
        trial.verify_policy("trial", "sandbox", diagnostics=diagnostics)
    assert diagnostics["policy_observation"] == payload


@pytest.mark.parametrize("fault", ["none", "crash", "denied", "hang"])
def test_real_sandbox_reports_and_failure_diagnostics(trial, tmp_path, fault):
    report = trial.Results(tmp_path)
    if fault == "none":
        trial.qualify_report_transport(report, fault=fault)
        evidence = report.report["probe_observation"]
        assert evidence["parent_exit"] == evidence["child_exit"]["code"] == 0
        rows = evidence["reports"]
        assert rows["parent"]["pid"] != rows["child"]["pid"]
        assert rows["parent"]["compiler_ready"] and rows["child"]["compiler_ready"]
        assert rows["parent"]["temp"] != rows["parent"]["scratch"]
        for row in rows.values():
            assert row["configured_scratch"] == row["scratch"]
            assert row["model_store"] == row["scratch"]
            assert row["home"] == row["scratch"]
        assert report.report["runtime_log_path_verified"]
    else:
        with pytest.raises(
            RuntimeError, match={"crash": "exit", "denied": "exit", "hang": "timed out"}[fault]
        ):
            trial.qualify_report_transport(report, fault=fault)
        evidence = report.report["probe_observation"]
        assert evidence["reports"]["child"] is None
        if fault == "denied":
            assert "denied" in evidence["diagnostics"]["child"].lower()
    assert report.report["transport_cleanup_confirmed"]


def test_report_requires_completion_marker_and_bounds_diagnostics(trial, tmp_path):
    report = tmp_path / "report.json"
    report.write_text('{"pid":', encoding="utf-8")
    assert trial.read_probe_file(report) is None
    report.write_text('{"pid":123}', encoding="utf-8")
    (tmp_path / "report.json.done").touch()
    assert trial.read_probe_file(report) == {"pid": 123}
    diagnostic = tmp_path / "parent.error.txt"
    diagnostic.write_bytes(b"x" * 8193)
    with pytest.raises(ValueError, match="exceeds the report limit"):
        trial.read_probe_file(diagnostic, text=True)
