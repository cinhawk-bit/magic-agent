"""Bridge module to expose vectorstore utilities.
Allows inner package to import unified path helpers without deep src imports.
"""

from .src.magic_agent.rag.vectorstore import (  # type: ignore[F401]
    get_vectorstore_dir,
    resolve_index_dir,
)

__all__ = ["get_vectorstore_dir", "resolve_index_dir"]