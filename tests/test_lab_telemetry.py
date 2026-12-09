"""Exercise evidence decisions without installing any Windows policy."""

import importlib
from pathlib import Path

import pytest


@pytest.fixture
def checker(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    return importlib.import_module("lab_telemetry")


def fixture(checker):
    flow = checker.Flow(4, 17, "192.0.2.10", 42123, "198.51.100.6", 53)
    attempt = checker.Attempt(28, r"C:\test\probe.exe", flow, 100, 200)
    denial = checker.Denial(5157, 5, attempt.pid, attempt.image, flow, 150, "19")
    return attempt, denial


def test_explicit_wfp_denial_requires_observation_on_every_expected_interface(checker):
    attempt, denial = fixture(checker)
    checker.verify_denial(attempt, [denial], "19", [], {"wifi"}, {"wifi"}, lost=0)
    for observed, lost, egress in (
        (set(), 0, []),
        ({"wifi"}, 1, []),
        ({"wifi"}, 0, [attempt.flow]),
    ):
        with pytest.raises(ValueError):
            checker.verify_denial(attempt, [denial], "19", egress, {"wifi"}, observed, lost=lost)


def test_no_denial_or_ambiguous_denials_fail_closed(checker):
    attempt, denial = fixture(checker)
    for records in ([], [denial, denial]):
        with pytest.raises(ValueError):
            checker.verify_denial(attempt, records, "19", [], {"wifi"}, {"wifi"}, lost=0)


def test_brokered_encrypted_dns_requires_proven_flow_link(checker):
    flow = checker.Flow(4, 6, "192.0.2.10", 42123, "198.51.100.6", 443)
    expected = checker.DnsTransport("probe.example", 28, 40, "doh", "request-71", flow)
    checker.verify_dns_link(expected, expected)
    for observed in (
        checker.DnsTransport("probe.example", 28, 40, "doh", None, flow),
        checker.DnsTransport("probe.example", 28, 40, "doh", "request-71", None),
        checker.DnsTransport("probe.example", 28, 40, "doh", "request-72", flow),
        checker.DnsTransport("probe.example", 28, 28, "doh", "request-71", flow),
    ):
        with pytest.raises(ValueError):
            checker.verify_dns_link(expected, observed)


def test_dual_stack_controls_bracket_restricted_tests_and_configuration_is_stable(checker):
    checker.verify_controls({4, 6}, {4, 6}, ["snapshot", "snapshot", "snapshot"])
    for before, after, snapshots in (
        ({4}, {4, 6}, ["snapshot", "snapshot"]),
        ({4, 6}, {4}, ["snapshot", "snapshot"]),
        ({4, 6}, {4, 6}, ["snapshot", "changed", "snapshot"]),
    ):
        with pytest.raises(ValueError):
            checker.verify_controls(before, after, snapshots)
