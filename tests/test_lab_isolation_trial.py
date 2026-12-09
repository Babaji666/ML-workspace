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
