"""Standalone observer acceptance checks."""

import runpy
from pathlib import Path

import pytest


@pytest.fixture
def observer():
    script = Path(__file__).resolve().parents[1] / "scripts" / "qualify_physical_observer.py"
    return runpy.run_path(str(script))


def test_observer_classifies_connectivity(observer):
    classify = observer["classify"]
    assert classify(2, 2, 2, (None, None)) == "down"
    assert classify(1, 1, 1, (False, True)) == "up"
    assert classify(1, 1, 1, (False, False)) == "link_only"
    assert classify(2, 2, 1, (True, False)) == "contradictory"
    assert classify(0, 1, 1, (False, False)) == "unknown"


def test_conservative_bracket_and_rejection(observer):
    bracket = observer["transition_bracket"]
    down = {"state": "down", "begin_ns": 100, "end_ns": 110}
    up = {"state": "up", "begin_ns": 180, "end_ns": 200}
    assert bracket(down, up) == {"earliest_ns": 100, "latest_ns": 200, "width_ns": 100}
    assert bracket(down, up, clock_resolution_ns=15)["width_ns"] == 130
    with pytest.raises(RuntimeError):
        bracket({**down, "state": "unknown"}, up)
    with pytest.raises(RuntimeError):
        bracket(down, {**up, "begin_ns": 90})
    with pytest.raises(RuntimeError):
        bracket(down, {**up, "end_ns": 200_000_000})


@pytest.mark.skipif(__import__("sys").platform != "win32", reason="Windows process accounting")
def test_observer_waits_for_down_baseline_and_brackets_first_up(observer, monkeypatch, capsys):
    states = iter(("down", "down", "down", "link_only", "up", "up"))

    class SyntheticObserver:
        def __init__(self, index):
            assert index == 12

        def sample(self):
            return {"state": next(states)}

    observe = observer["observe"]
    monkeypatch.setitem(observe.__globals__, "NativeObserver", SyntheticObserver)
    report = {"samples": []}
    observe(12, report)
    assert capsys.readouterr().out.count("Reconnect") == 1
    assert report["last_verified_media_down"]["state"] == "down"
    assert report["last_verified_down"]["state"] == "link_only"
    assert report["first_verified_up"] == report["samples"][4]
    assert report["transition_bracket"]["width_ns"] <= 150_000_000
