"""Module entry for src layout.
Delegates to the inner CLI app for now.
"""

from ..magic_agent.cli_mod import mod as app


def main() -> None:
    app()


if __name__ == "__main__":
    main()
