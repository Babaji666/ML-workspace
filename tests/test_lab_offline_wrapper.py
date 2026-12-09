"""Check that the owner-run wrapper records silent and failed probes."""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows PowerShell wrapper")


@pytest.mark.parametrize("probe_exit", [0, 7])
def test_offline_wrapper_records_console_even_when_probe_is_silent(tmp_path, probe_exit):
    shell = shutil.which("powershell.exe")
    if not shell:
        pytest.skip("Windows PowerShell is unavailable.")
    root = Path(__file__).resolve().parents[1]
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    wrapper = scripts / "qualify_lab_offline.ps1"
    shutil.copyfile(root / "scripts" / wrapper.name, wrapper)
    (scripts / "qualify_lab_offline.py").write_text(
        f"raise SystemExit({probe_exit})\n", encoding="utf-8"
    )
    subprocess.run(
        [sys.executable, "-m", "venv", "--without-pip", str(tmp_path / ".stage7-venv")],
        check=True,
        timeout=30,
    )
    result = subprocess.run(
        [shell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(wrapper)],
        capture_output=True,
        check=False,
        timeout=30,
    )
    assert result.returncode == probe_exit, (result.stdout, result.stderr)
    logs = list((tmp_path / ".cache").glob("stage9-offline-*/console.log"))
    assert len(logs) == 1
    text = logs[0].read_text(encoding="utf-8-sig")
    assert "Offline qualification started at" in text
    assert f"with exit code {probe_exit}" in text
