"""Centralized logging configuration for Magic Agent.

Use `get_logger(__name__)` to obtain a configured logger.
Levels are adjusted by `MAGIC_AGENT_MODE` (dev=DEBUG, test=INFO, prod=WARNING).
"""

from __future__ import annotations

import logging
from typing import Optional

from .config import mode

_LEVELS = {
    "dev": logging.DEBUG,
    "test": logging.INFO,
    "prod": logging.WARNING,
}

_is_configured = False


def _configure_root(level: int) -> None:
    global _is_configured
    if _is_configured:
        return
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )
    _is_configured = True


def get_logger(name: Optional[str] = None) -> logging.Logger:
    lvl = _LEVELS.get(mode(), logging.DEBUG)
    _configure_root(lvl)
    return logging.getLogger(name or "magic_agent")
