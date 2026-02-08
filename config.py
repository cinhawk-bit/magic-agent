"""Top-level config proxy.
Exposes inner package config for compatibility with existing imports.
"""

from .magic_agent.config import Settings, get_settings  # re-export

__all__ = ["Settings", "get_settings"]