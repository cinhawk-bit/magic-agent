"""Root-level shim delegating to inner package utilities.

Avoids duplicate logic and import ambiguity between layouts.
"""

from __future__ import annotations

from .magic_agent.vs_paths import get_vectorstore_dir, resolve_index_dir  # re-export
