import os
import importlib.util
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from dotenv import find_dotenv, load_dotenv

# Load environment reliably from the workspace root or parent folders
# Prefer .env.local, then fall back to .env, then find_dotenv()
root = Path(__file__).resolve().parent.parent
local_env = root / ".env.local"
dot_env = root / ".env"
if local_env.exists():
    load_dotenv(dotenv_path=str(local_env), override=True)
elif dot_env.exists():
    load_dotenv(dotenv_path=str(dot_env), override=True)
else:
    load_dotenv(find_dotenv(), override=True)

# Optional bridge to src core config for unified settings
_src_cfg = None
try:
    src_cfg_file = root / "src" / "magic_agent" / "core" / "config.py"
    if src_cfg_file.exists():
        spec = importlib.util.spec_from_file_location("_ma_src_core_config", src_cfg_file)
        if spec and spec.loader:
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)  # type: ignore[attr-defined]
            # Preload cache non-strictly
            try:
                getattr(mod, "load")(required_keys=[])
            except Exception:
                pass
            _src_cfg = mod
except Exception:
    _src_cfg = None


@dataclass
class Settings:
    data_dir: str = os.getenv("MAGIC_DATA_DIR", os.path.join(".", "magic_agent", "data"))
    vector_dir: str = os.getenv("MAGIC_VECTOR_DIR", os.path.join(".", "magic_agent", "vectorstore"))

    # Embeddings
    embedding_provider: str = os.getenv(
        "EMBEDDING_PROVIDER", "auto"
    )  # "auto", "openai", "sentence-transformers"
    st_model_name: str = os.getenv("ST_MODEL", "all-MiniLM-L6-v2")
    openai_embeddings_model: str = os.getenv("OPENAI_EMBED_MODEL", "text-embedding-3-small")

    # LLM
    openai_api_key: str | None = os.getenv("OPENAI_API_KEY")
    openai_base_url: str | None = os.getenv("OPENAI_BASE_URL")
    llm_model: str = os.getenv("LLM_MODEL", "gpt-4o-mini")

    # Retrieval
    top_k: int = int(os.getenv("TOP_K", "8"))
    # Phrase boost for exact oracle phrases
    phrase_boost_enabled: bool = os.getenv("MAGIC_PHRASE_BOOST", "1").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }
    phrase_boost_weight: float = float(os.getenv("MAGIC_PHRASE_BOOST_WEIGHT", "0.15"))

    # Chunking
    chunk_size: int = int(os.getenv("MAGIC_CHUNK_SIZE", "225"))
    chunk_overlap: int = int(os.getenv("MAGIC_CHUNK_OVERLAP", "25"))

    def resolve_embedding_provider(self) -> str:
        if self.embedding_provider in {"openai", "sentence-transformers"}:
            return self.embedding_provider
        # auto
        return "openai" if self.openai_api_key else "sentence-transformers"


def _get_from_src(key: str, default: Optional[str] = None) -> Optional[str]:
    try:
        if _src_cfg is not None and hasattr(_src_cfg, "get"):
            val = getattr(_src_cfg, "get")(key, default)
            return val
    except Exception:
        return default
    return default


def get_settings() -> Settings:
    s = Settings()

    # Prefer src config cache; fall back to environment defaults used above
    def read(key: str, default: Optional[str] = None) -> Optional[str]:
        val = _get_from_src(key, default)
        if val is None:
            val = os.getenv(key, default)
        return val

    # Paths
    s.data_dir = read("MAGIC_DATA_DIR", s.data_dir) or s.data_dir
    s.vector_dir = read("MAGIC_VECTOR_DIR", s.vector_dir) or s.vector_dir

    # Embeddings
    s.embedding_provider = read("EMBEDDING_PROVIDER", s.embedding_provider) or s.embedding_provider
    s.st_model_name = read("ST_MODEL", s.st_model_name) or s.st_model_name
    s.openai_embeddings_model = read("OPENAI_EMBED_MODEL", s.openai_embeddings_model) or s.openai_embeddings_model

    # LLM
    s.openai_api_key = read("OPENAI_API_KEY", s.openai_api_key) or s.openai_api_key
    s.openai_base_url = read("OPENAI_BASE_URL", s.openai_base_url) or s.openai_base_url
    s.llm_model = read("LLM_MODEL", s.llm_model) or s.llm_model

    # Retrieval
    try:
        s.top_k = int(read("TOP_K", str(s.top_k)) or s.top_k)
    except Exception:
        pass

    # Phrase boost
    try:
        pb_raw = read("MAGIC_PHRASE_BOOST", "1")
        s.phrase_boost_enabled = str(pb_raw).strip().lower() in {"1", "true", "yes", "on"}
    except Exception:
        pass
    try:
        s.phrase_boost_weight = float(read("MAGIC_PHRASE_BOOST_WEIGHT", str(s.phrase_boost_weight)) or s.phrase_boost_weight)
    except Exception:
        pass

    # Chunking
    try:
        s.chunk_size = int(read("MAGIC_CHUNK_SIZE", str(s.chunk_size)) or s.chunk_size)
    except Exception:
        pass
    try:
        s.chunk_overlap = int(read("MAGIC_CHUNK_OVERLAP", str(s.chunk_overlap)) or s.chunk_overlap)
    except Exception:
        pass

    return s
