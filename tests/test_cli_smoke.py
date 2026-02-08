import subprocess
import sys

def test_cli_help_runs():
    # Ensure the unified CLI responds to --help
    result = subprocess.run([sys.executable, "-m", "magic_agent", "--help"], capture_output=True)
    assert result.returncode == 0
    assert b"Usage" in result.stdout or b"Usage" in result.stderr