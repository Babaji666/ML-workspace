import importlib.util
from pathlib import Path

import pytest

from ml_workspace.storage import Workspace

SCRIPT = Path(__file__).parents[1] / "scripts" / "owner_switch.py"


def load_script():
    spec = importlib.util.spec_from_file_location("owner_switch", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_refuses_missing_workspace_without_initializing(tmp_path):
    switch = load_script()
    with pytest.raises(ValueError, match="existing"):
        switch.existing_workspace(tmp_path / "workspace")
    assert list(tmp_path.iterdir()) == []


def test_refuses_configuration_without_database(tmp_path):
    switch = load_script()
    workspace = Workspace.initialize(tmp_path / "workspace")
    with pytest.raises(ValueError, match="existing"):
        switch.existing_workspace(workspace.root)


def test_refuses_unknown_listener_and_stale_marker(tmp_path):
    switch = load_script()
    marker = tmp_path / "active.json"
    marker.write_text('{"pid": 123, "token": "' + "a" * 32 + '"}', encoding="ascii")
    with pytest.raises(ValueError, match="listener"):
        switch.owned_record(marker, 456)
    with pytest.raises(ValueError, match="listener"):
        switch.owned_record(marker, None)
    assert not list(tmp_path.glob("stop-*"))
