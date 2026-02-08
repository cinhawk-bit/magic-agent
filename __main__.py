"""
Top-level module entrypoint to delegate to the inner package CLI.
Allows `python -m magic_agent` from the workspace root.
"""

import sys


def main():
    # Ensure .env is loaded into process env via python-dotenv
    try:
        from .magic_agent import config as _legacy_cfg  # noqa: F401
    except Exception:
        pass
    # Initialize src core config cache if available (non-fatal if missing)
    try:
        from .src.magic_agent.core.config import load as _ma_load_cfg

        _ma_load_cfg(required_keys=[])
    except Exception:
        pass
    try:
        # Legacy/current layout: magic_agent/magic_agent/cli_mod.py
        from .magic_agent.cli_mod import mod as app
    except Exception:
        # Future src layout: magic_agent/src/magic_agent/cli_mod.py
        try:
            from .src.magic_agent.cli_mod import mod as app
        except Exception as e:
            print("[magic_agent] Unable to locate CLI app (cli_mod.mod)", file=sys.stderr)
            raise e
    app()


if __name__ == "__main__":
    main()