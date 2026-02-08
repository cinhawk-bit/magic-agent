from __future__ import annotations

import subprocess
import sys
from pathlib import Path

CMD_LIST = [
    ["-m", "magic_agent.cli_mod", "--help"],
    ["-m", "magic_agent.cli_mod", "basics", "--help"],
    ["-m", "magic_agent.cli_mod", "chat", "--help"],
    ["-m", "magic_agent.cli_mod", "rules", "--help"],
    ["-m", "magic_agent.cli_mod", "ingest", "--help"],
    ["-m", "magic_agent.cli_mod", "presets", "--help"],
    ["-m", "magic_agent.cli_mod", "airtable", "--help"],
]


def run_cmd(args: list[str], cwd: Path) -> tuple[int, str]:
    proc = subprocess.run([sys.executable, *args], cwd=str(cwd), capture_output=True, text=True)
    out = (proc.stdout or "") + (proc.stderr or "")
    return proc.returncode, out


def main() -> int:
    here = Path(__file__).resolve()
    fun_stuff = here.parents[1]
    print("=== CLI Smoke Tests ===")
    all_ok = True
    for args in CMD_LIST:
        print("$", sys.executable, *args)
        code, out = run_cmd(args, cwd=fun_stuff)
        print(out.strip()[:4000])
        if code != 0:
            print(f"Command failed with exit code {code}")
            all_ok = False
    print("=== DONE ===")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
