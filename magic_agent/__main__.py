# Ensure environment is loaded from .env before CLI starts
from .config import get_settings  # triggers dotenv loading
from .cli_mod import mod as app


def main() -> None:
    # Preload settings (optional) to ensure env is ready
    try:
        _ = get_settings()
    except Exception:
        pass
    app()


if __name__ == "__main__":
    main()
