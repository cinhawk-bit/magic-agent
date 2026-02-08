import logging
import os


def get_logger(name: str = "magic_agent") -> logging.Logger:
    """Create or retrieve a module logger.

    Respects environment variable MAGIC_VERBOSE:
    - "0" or unset → INFO
    - "1" → DEBUG
    """
    level = logging.INFO
    try:
        if os.environ.get("MAGIC_VERBOSE") == "1":
            level = logging.DEBUG
    except Exception:
        level = logging.INFO
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("[%(levelname)s] %(message)s"))
        logger.addHandler(handler)
    logger.setLevel(level)
    return logger
