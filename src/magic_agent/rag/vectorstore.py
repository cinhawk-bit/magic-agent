"""Unified vectorstore path utilities.

This module centralizes vectorstore directory handling.
It will be used by ingestion and retrieval code as we refactor.
"""

from __future__ import annotations

from pathlib import Path

from ..core.config import get, load


def get_vectorstore_dir() -> Path:
    if not get("MAGIC_VECTOR_DIR"):
        # Load env if not already loaded
        try:
            load()
        except Exception:
            pass
    raw = get("MAGIC_VECTOR_DIR", "./magic_agent/vectorstore") or "./magic_agent/vectorstore"
    p = Path(raw)
    p.mkdir(parents=True, exist_ok=True)
    return p.resolve()


def resolve_index_dir(index_name: str | None) -> Path:
    base = get_vectorstore_dir()
    if not index_name:
        return base
    idx = base / str(index_name)
    idx.mkdir(parents=True, exist_ok=True)
    return idx.resolve()
