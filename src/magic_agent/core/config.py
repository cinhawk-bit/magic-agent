"""Centralized configuration handling for Magic Agent.

- Loads environment variables from OS and optional .env file.
- Validates required keys; fails fast with clear messages.
- Provides `get()` accessor and `mode()` for dev/prod/test switching.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Dict, Iterable, Optional

def _detect_env_file() -> Path:
    base = Path(__file__).resolve()
    # Candidate locations in typical workspace setups
    candidates = [
        base.parents[2] / ".env",                 # workspace root
        base.parents[2] / "magic_agent" / ".env", # project subfolder
        base.parents[1] / ".env",                 # package root
    ]
    for c in candidates:
        try:
            if c.exists():
                return c
        except Exception:
            continue
    return candidates[0]

DEFAULT_ENV_FILE = _detect_env_file()
REQUIRED_KEYS = [
    # Keep minimal; expand as integrations are added
    "MAGIC_AGENT_MODE",  # dev | prod | test
]
OPTIONAL_KEYS = [
    "OPENAI_API_KEY",
    "AIRTABLE_API_KEY",
    "PINECONE_API_KEY",
    "PINECONE_INDEX_HOST",
    "PINECONE_MODEL",
    "PINECONE_EMBED_URL",
]

_cache: Dict[str, str] = {}


def _parse_env_file(env_file: Path) -> Dict[str, str]:
    values: Dict[str, str] = {}
    if not env_file.exists():
        return values
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            continue
        k, v = line.split("=", 1)
        values[k.strip()] = v.strip().strip("\"\'")
    return values


def load(required_keys: Optional[Iterable[str]] = None, env_file: Optional[Path] = None) -> Dict[str, str]:
    """Load and validate configuration.

    - Reads `.env` if present, then overlays `os.environ`.
    - Validates required keys (default: REQUIRED_KEYS).
    - Caches values for subsequent `get()` calls.
    """
    env_file = env_file or DEFAULT_ENV_FILE
    required = list(required_keys or REQUIRED_KEYS)

    file_values = _parse_env_file(env_file)
    merged = {**file_values, **os.environ}

    missing = [k for k in required if k not in merged or not str(merged[k]).strip()]
    if missing:
        raise RuntimeError(
            "Missing required configuration keys: " + ", ".join(missing) +
            f". Set them in {env_file} or as environment variables."
        )

    global _cache
    _cache = {k: str(v) for k, v in merged.items()}
    return _cache


def get(key: str, default: Optional[str] = None) -> Optional[str]:
    return _cache.get(key, default)


def mode() -> str:
    return (_cache.get("MAGIC_AGENT_MODE") or os.environ.get("MAGIC_AGENT_MODE") or "dev").lower()
