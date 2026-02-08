"""Vectorstore path utilities with src-bridge.

Tries to delegate to src/magic_agent/rag/vectorstore.py for single-source paths.
Falls back to local Settings-based resolution when src is unavailable.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Optional, Callable

from .config import get_settings


_src_get: Callable[[], Path] | None = None
_src_resolve: Callable[[Optional[str]], Path] | None = None

# Attempt to load src vectorstore
try:
    pkg_root = Path(__file__).resolve().parents[1]
    vs_file = pkg_root / "src" / "magic_agent" / "rag" / "vectorstore.py"
    if vs_file.exists():
        spec = importlib.util.spec_from_file_location("_ma_src_vectorstore", vs_file)
        if spec and spec.loader:
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)  # type: ignore[attr-defined]
            _src_get = getattr(mod, "get_vectorstore_dir", None)
            _src_resolve = getattr(mod, "resolve_index_dir", None)
except Exception:
    _src_get = None
    _src_resolve = None


def get_vectorstore_dir() -> Path:
    if _src_get is not None:
        try:
            return _src_get()
        except Exception:
            pass
    s = get_settings()
    p = Path(s.vector_dir)
    p.mkdir(parents=True, exist_ok=True)
    return p.resolve()


def resolve_index_dir(index_name: Optional[str]) -> Path:
    if _src_resolve is not None:
        try:
            return _src_resolve(index_name)
        except Exception:
            pass
    base = get_vectorstore_dir()
    if index_name:
        idx = base / str(index_name)
        idx.mkdir(parents=True, exist_ok=True)
        return idx.resolve()
    return base
