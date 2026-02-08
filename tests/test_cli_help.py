import subprocess
import sys
from pathlib import Path

import pytest


CMD_LIST = [
    ["-m", "magic_agent", "--help"],
    ["-m", "magic_agent", "basics", "--help"],
    ["-m", "magic_agent", "chat", "--help"],
    ["-m", "magic_agent", "rules", "--help"],
    ["-m", "magic_agent", "ingest", "--help"],
    ["-m", "magic_agent", "presets", "--help"],
    ["-m", "magic_agent", "airtable", "--help"],
]


@pytest.mark.parametrize("args", CMD_LIST)
def test_cli_help(args):
    root = Path(__file__).resolve().parents[1]
    proc = subprocess.run([sys.executable, *args], cwd=str(root), capture_output=True, text=True)
    out = (proc.stdout or "") + (proc.stderr or "")
    assert proc.returncode == 0, out
    assert ("Usage" in out) or ("--help" in out)
