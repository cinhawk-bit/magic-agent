"""
Compatibility proxy for Python's stdlib logging to avoid import conflicts.

This file exists because the package previously had a helper named logging.py.
To prevent shadowing the stdlib "logging" module when running scripts directly
from the package directory, we proxy to the real stdlib logging here.
"""

import importlib.util
import logging as _stdlib_logging
from pathlib import Path
from typing import Optional


_src_get_logger = None

# Attempt to load src core logging
try:
    pkg_root = Path(__file__).resolve().parents[1]
    log_file = pkg_root / "src" / "magic_agent" / "core" / "logging.py"
    if log_file.exists():
        spec = importlib.util.spec_from_file_location("_ma_src_logging", log_file)
        if spec and spec.loader:
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)  # type: ignore[attr-defined]
            _src_get_logger = getattr(mod, "get_logger", None)
except Exception:
    _src_get_logger = None


def get_logger(name: Optional[str] = None) -> "_stdlib_logging.Logger":
    if _src_get_logger is not None:
        try:
            return _src_get_logger(name)
        except Exception:
            pass
    # Fallback minimal stdlib configuration
    if not _stdlib_logging.getLogger().handlers:
        _stdlib_logging.basicConfig(
            level=_stdlib_logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
        )
    return _stdlib_logging.getLogger(name or "magic_agent")
