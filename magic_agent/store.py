from __future__ import annotations

import json
from dataclasses import dataclass
import os
import importlib.util
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

from .vs_paths import resolve_index_dir

# Lightweight bridge to src core config
_cfg_mod = None
try:
    pkg_root = Path(__file__).resolve().parents[1]
    cfg_file = pkg_root / "src" / "magic_agent" / "core" / "config.py"
    if cfg_file.exists():
        spec = importlib.util.spec_from_file_location("_ma_src_core_config", cfg_file)
        if spec and spec.loader:
            _cfg_mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(_cfg_mod)  # type: ignore[attr-defined]
            try:
                getattr(_cfg_mod, "load")(required_keys=[])
            except Exception:
                pass
except Exception:
    _cfg_mod = None

# Fallback: load .env directly if src core config isn't available
def _load_env_fallback() -> None:
    try:
        base = Path(__file__).resolve()
        candidates = [
            base.parents[2] / ".env",                 # workspace root
            base.parents[2] / "magic_agent" / ".env", # project subfolder
            base.parents[1] / ".env",                 # package root
        ]
        env_file = None
        for c in candidates:
            try:
                if c.exists():
                    env_file = c
                    break
            except Exception:
                continue
        if env_file is None:
            return
        for line in env_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k = k.strip(); v = v.strip().strip("\"'")
            if k and v and (k not in os.environ):
                os.environ[k] = v
    except Exception:
        pass

if _cfg_mod is None:
    _load_env_fallback()

def _cfg_get(key: str, default: Any | None = None) -> Any | None:
    try:
        if _cfg_mod is not None and hasattr(_cfg_mod, "get"):
            return getattr(_cfg_mod, "get")(key, default)
    except Exception:
        pass
    # Fallback to OS environment when src config isn't available
    try:
        return os.environ.get(key, default)
    except Exception:
        return default


class EmbeddingBackend:
    def embed_texts(self, texts: list[str]) -> NDArray[np.float32]:  # (n, d)
        raise NotImplementedError

    def embed_query(self, text: str) -> NDArray[np.float32]:  # (d,)
        return self.embed_texts([text])[0]


class OpenAIEmbeddingBackend(EmbeddingBackend):
    def __init__(self, model: str, api_key: str | None = None, base_url: str | None = None) -> None:
        from openai import OpenAI

        self.client = (
            OpenAI(base_url=base_url, api_key=api_key) if api_key or base_url else OpenAI()
        )
        self.model = model

    def embed_texts(self, texts: list[str]) -> NDArray[np.float32]:
        # Batching for stability
        batch = 500
        vecs: list[NDArray[np.float32]] = []
        for i in range(0, len(texts), batch):
            part = texts[i : i + batch]
            out = self.client.embeddings.create(model=self.model, input=part)
            vecs.extend(np.array([d.embedding for d in out.data], dtype=np.float32))
        return np.vstack(vecs) if vecs else np.zeros((0, 1536), dtype=np.float32)


class STEmbeddingBackend(EmbeddingBackend):
    def __init__(self, model_name: str) -> None:
        from sentence_transformers import SentenceTransformer

        self.model = SentenceTransformer(model_name)

    def embed_texts(self, texts: list[str]) -> NDArray[np.float32]:
        emb = self.model.encode(
            texts, show_progress_bar=False, convert_to_numpy=True, normalize_embeddings=True
        )
        return emb.astype(np.float32)


@dataclass
class Record:
    id: str
    text: str
    metadata: dict[str, Any]


class SimpleVectorStore:
    def __init__(self, persist_dir: Path) -> None:
        self.persist_dir = persist_dir
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        self.records_file = self.persist_dir / "records.jsonl"
        self.emb_file = self.persist_dir / "embeddings.npy"
        self._records: list[Record] = []
        self._emb: NDArray[np.float32] | None = None

    @staticmethod
    def _cosine_sim(a: NDArray[np.float32], b: NDArray[np.float32]) -> NDArray[np.float32]:
        a_norm = a / (np.linalg.norm(a, axis=1, keepdims=True) + 1e-12)
        b_norm = b / (np.linalg.norm(b) + 1e-12)
        return a_norm @ b_norm

    def load(self) -> None:
        if self.records_file.exists():
            with self.records_file.open("r", encoding="utf-8") as f:
                self._records = [Record(**json.loads(line)) for line in f]
        if self.emb_file.exists():
            self._emb = np.load(self.emb_file)
        else:
            self._emb = None

    def save(self) -> None:
        with self.records_file.open("w", encoding="utf-8") as f:
            for r in self._records:
                f.write(json.dumps(r.__dict__, ensure_ascii=False) + "\n")
        if self._emb is not None:
            np.save(self.emb_file, self._emb)

    def clear(self) -> None:
        """Delete persisted files and clear in-memory state."""
        self._records = []
        self._emb = None
        if self.records_file.exists():
            try:
                self.records_file.unlink()
            except Exception:
                pass
        if self.emb_file.exists():
            try:
                self.emb_file.unlink()
            except Exception:
                pass

    def add(
        self,
        texts: list[str],
        metadatas: list[dict[str, Any]],
        ids: list[str],
        backend: EmbeddingBackend,
    ) -> None:
        if len(texts) == 0:
            return
        new_emb = backend.embed_texts(texts)
        if self._emb is None:
            self._emb = new_emb
        else:
            self._emb = np.vstack([self._emb, new_emb])
        self._records.extend(
            Record(id=i, text=t, metadata=m) for i, t, m in zip(ids, texts, metadatas, strict=False)
        )

    def query(
        self,
        query_text: str,
        backend: EmbeddingBackend,
        top_k: int,
        filters: dict[str, Any] | None = None,
        keywords: list[str] | None = None,
        alpha: float = 0.8,
        hybrid: bool = False,
        hybrid_alpha: float | None = None,
        phrase_terms: list[str] | None = None,
        phrase_boost_weight_override: float | None = None,
        require_signals_sources: list[str] | None = None,
        require_signals_payoffs: list[str] | None = None,
        signals_boost_weight_override: float | None = None,
        require_tags: list[str] | None = None,
        tags_boost_weight_override: float | None = None,
        require_any_tags: list[str] | None = None,
        any_tags_boost_weight_override: float | None = None,
    ) -> list[dict[str, Any]]:
        if not self._records or self._emb is None:
            return []
        q = backend.embed_query(query_text)
        sims = self._cosine_sim(self._emb, q)

        # Metadata-aware filtering and simple hybrid scoring
        filt_colors = None
        if filters and "colors" in filters and filters["colors"]:
            val = filters["colors"]
            if isinstance(val, str):
                filt_colors = set([c for c in val.upper() if c in {"W", "U", "B", "R", "G"}])
            elif isinstance(val, list | tuple | set):
                filt_colors = set(
                    [str(c).upper() for c in val if str(c).upper() in {"W", "U", "B", "R", "G"}]
                )

        kw = [k.strip().lower() for k in (keywords or []) if k and str(k).strip()]
        pterms = [p.strip().lower() for p in (phrase_terms or []) if p and str(p).strip()]
        sym = np.zeros(len(self._records), dtype=np.float32)
        # Phrase-boost signal (exact match in oracle_text)
        # Config values from src core config
        default_pb_weight = 0.15
        try:
            default_pb_weight = float(_cfg_get("MAGIC_PHRASE_BOOST_WEIGHT", "0.15") or 0.15)
        except Exception:
            default_pb_weight = 0.15
        phrase_boost_weight: float = (
            float(phrase_boost_weight_override)
            if phrase_boost_weight_override is not None
            else default_pb_weight
        )
        try:
            pb_flag = str(_cfg_get("MAGIC_PHRASE_BOOST", "1")).strip().lower() in {
                "1",
                "true",
                "yes",
                "on",
            }
        except Exception:
            pb_flag = True
        phrase_boost_enabled: bool = pb_flag and phrase_boost_weight > 0
        phrase_score = np.zeros(len(self._records), dtype=np.float32)
        # Signals boost
        signals_boost_weight: float = 0.0
        if signals_boost_weight_override is not None:
            signals_boost_weight = float(signals_boost_weight_override)
        signal_score = np.zeros(len(self._records), dtype=np.float32)
        # Tags boost
        tags_boost_weight: float = 0.0
        if tags_boost_weight_override is not None:
            tags_boost_weight = float(tags_boost_weight_override)
        tags_score = np.zeros(len(self._records), dtype=np.float32)
        # Any-tags (OR) boost
        any_tags_boost_weight: float = 0.0
        if any_tags_boost_weight_override is not None:
            any_tags_boost_weight = float(any_tags_boost_weight_override)
        any_tags_score = np.zeros(len(self._records), dtype=np.float32)
        for i, rec in enumerate(self._records):
            if filt_colors is not None:
                ci_val = (
                    rec.metadata.get("color_identity")
                    or rec.metadata.get("color_identities")
                    or rec.metadata.get("colors")
                )
                row_ci: set[str] = set()
                if isinstance(ci_val, str):
                    row_ci = set([c for c in ci_val.upper() if c in {"W", "U", "B", "R", "G"}])
                elif isinstance(ci_val, list | tuple | set):
                    row_ci = set(
                        [
                            str(c).upper()
                            for c in ci_val
                            if str(c).upper() in {"W", "U", "B", "R", "G"}
                        ]
                    )
                if not row_ci.issubset(filt_colors):
                    sims[i] = -1e9
                    continue
            if kw:
                parts = []
                for k2 in (
                    "name",
                    "types",
                    "tags",
                    "type_line",
                    "oracle_text",
                    "rule_id",
                    "section",
                    "header",
                    "Title",
                    "Section",
                ):
                    v = rec.metadata.get(k2)
                    if v:
                        parts.append(str(v))
                parts.append(rec.text)
                blob = "\n".join(parts).lower()
                hits = sum(1 for k3 in kw if k3 in blob)
                sym[i] = hits / max(1, len(kw))
                # Exact phrase boost anchored to oracle_text
                if phrase_boost_enabled:
                    otext = str(rec.metadata.get("oracle_text") or "").lower()
                    if otext:
                        base_terms = pterms if pterms else kw
                        matches = sum(1 for p in base_terms if p and p in otext)
                        if matches:
                            denom = max(1, len(base_terms))
                            phrase_score[i] = matches / denom
            # Signals filtering and boost
            req_src = [
                x.strip().lower() for x in (require_signals_sources or []) if x and str(x).strip()
            ]
            req_pay = [
                x.strip().lower() for x in (require_signals_payoffs or []) if x and str(x).strip()
            ]
            if req_src or req_pay:
                src_list = rec.metadata.get("signals_sources") or []
                pay_list = rec.metadata.get("signals_payoffs") or []
                src_set = set([str(x).strip().lower() for x in src_list])
                pay_set = set([str(x).strip().lower() for x in pay_list])
                if req_src and not set(req_src).issubset(src_set):
                    sims[i] = -1e9
                    continue
                if req_pay and not set(req_pay).issubset(pay_set):
                    sims[i] = -1e9
                    continue
                if signals_boost_weight > 0:
                    total_terms = len(req_src) + len(req_pay)
                    matched = len(set(req_src).intersection(src_set)) + len(
                        set(req_pay).intersection(pay_set)
                    )
                    if total_terms > 0 and matched > 0:
                        signal_score[i] = matched / float(total_terms)
            # Tags filtering and boost
            req_tags = [x.strip().lower() for x in (require_tags or []) if x and str(x).strip()]
            req_any = [x.strip().lower() for x in (require_any_tags or []) if x and str(x).strip()]
            if req_tags or req_any:
                tag_blob = str(rec.metadata.get("tags") or "")
                row_tags = [t.strip().lower() for t in tag_blob.split(",") if t.strip()]
                row_set = set(row_tags)
                if req_tags and not set(req_tags).issubset(row_set):
                    sims[i] = -1e9
                    continue
                if req_any and set(req_any).isdisjoint(row_set):
                    sims[i] = -1e9
                    continue
                if tags_boost_weight > 0:
                    matched = len(set(req_tags).intersection(row_set))
                    if matched > 0:
                        tags_score[i] = matched / float(len(req_tags))
                if any_tags_boost_weight > 0:
                    matched_any = len(set(req_any).intersection(row_set))
                    if matched_any > 0:
                        any_tags_score[i] = matched_any / float(len(req_any))
        if kw:
            sims = alpha * sims + (1 - alpha) * sym
            # Apply additive phrase boost after hybrid blend
            if phrase_boost_enabled and phrase_boost_weight > 0:
                sims = sims + phrase_boost_weight * phrase_score
        # Apply signals boost
        if signals_boost_weight > 0:
            sims = sims + signals_boost_weight * signal_score
        # Apply tags boost
        if tags_boost_weight > 0:
            sims = sims + tags_boost_weight * tags_score
        # Apply any-tags boost
        if any_tags_boost_weight > 0:
            sims = sims + any_tags_boost_weight * any_tags_score

        idx = np.argsort(-sims)[:top_k]
        results: list[dict[str, Any]] = []
        for rank, i in enumerate(idx.tolist()):
            r = self._records[i]
            results.append(
                {
                    "id": r.id,
                    "text": r.text,
                    "metadata": r.metadata,
                    "score": float(sims[i]),
                    "rank": rank + 1,
                }
            )
        return results


class PineconeVectorStore:
    """
    Lightweight Pinecone retrieval client using REST API.

    Requires env:
    - PINECONE_API_KEY
    - PINECONE_INDEX_HOST (e.g., myindex-xxxxx.svc.us-east1-gcp.pinecone.io)

    Uses `index_name` as the namespace when provided.
    """

    def __init__(self, api_key: str, host: str, namespace: str | None = None, model: str | None = None, embed_url: str | None = None) -> None:
        self.api_key = api_key
        self.host = host.rstrip("/")
        self.namespace = namespace
        self.model = (model or "").strip().lower() or None
        # Inference endpoint for sparse encoders (defaults to Pinecone embeddings API)
        self.embed_url = (embed_url or "https://api.pinecone.io/v1/embeddings").rstrip("/")
        self.use_sparse = bool(self.model and ("sparse" in self.model))

    def _encode_sparse_texts(self, texts: list[str]) -> list[dict[str, Any]]:
        """Call Pinecone inference API to encode texts into sparse indices/values."""
        if not texts:
            return []
        import json
        from urllib.request import Request, urlopen
        body = {
            "model": self.model or "pinecone-sparse-english-v0",
            # Support common payload shapes
            "input": texts,
        }
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Api-Key": self.api_key,
        }
        req = Request(self.embed_url, data=json.dumps(body).encode("utf-8"), headers=headers, method="POST")
        try:
            with urlopen(req, timeout=60) as resp:
                data = resp.read().decode("utf-8")
                obj = json.loads(data)
        except Exception:
            return []
        out: list[dict[str, Any]] = []
        # Expected: {data: [{sparse: {indices: [...], values: [...]}}]}
        items = obj.get("data") or obj.get("results") or []
        for it in items:
            sp = it.get("sparse") or {}
            inds = sp.get("indices") or []
            vals = sp.get("values") or []
            out.append({"indices": inds, "values": vals})
        return out

    def query(
        self,
        query_text: str,
        backend: EmbeddingBackend,
        top_k: int,
        filters: dict[str, Any] | None = None,
        keywords: list[str] | None = None,
        alpha: float = 0.8,
        hybrid: bool = False,
        hybrid_alpha: float | None = None,
        phrase_terms: list[str] | None = None,
        phrase_boost_weight_override: float | None = None,
        require_signals_sources: list[str] | None = None,
        require_signals_payoffs: list[str] | None = None,
        signals_boost_weight_override: float | None = None,
        require_tags: list[str] | None = None,
        tags_boost_weight_override: float | None = None,
        require_any_tags: list[str] | None = None,
        any_tags_boost_weight_override: float | None = None,
    ) -> list[dict[str, Any]]:
        body: dict[str, Any] = {
            "topK": int(top_k),
            "includeValues": False,
            "includeMetadata": True,
        }
        # Dense / sparse / hybrid query
        q_vec = backend.embed_query(query_text).astype(float).tolist()
        sp_vec = None
        if self.use_sparse:
            enc = self._encode_sparse_texts([query_text])
            if enc:
                sp_vec = enc[0]
        # Hybrid: include both vectors and scale by alpha
        use_hybrid = bool(hybrid and (sp_vec is not None))
        if use_hybrid:
            a = float(hybrid_alpha if hybrid_alpha is not None else alpha)
            # Scale dense vector
            try:
                q_vec = [float(a) * float(x) for x in q_vec]
            except Exception:
                pass
            # Scale sparse values
            try:
                sv = sp_vec.get("values") or []
                sp_vec["values"] = [float(1.0 - a) * float(x) for x in sv]
            except Exception:
                pass
            body["vector"] = q_vec
            body["sparse"] = sp_vec
        else:
            if self.use_sparse and sp_vec is not None:
                body["sparse"] = sp_vec
            else:
                body["vector"] = q_vec
        if self.namespace:
            body["namespace"] = self.namespace
        # Optional metadata filters: use simple tag filter if provided
        # Pinecone supports metadata filtering; keep minimal here.
        if require_tags:
            try:
                body["filter"] = {"tags": {"$in": [str(t) for t in require_tags]}}
            except Exception:
                pass
        url = f"https://{self.host}/query"
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Api-Key": self.api_key,
        }
        import json
        from urllib.request import Request, urlopen
        req = Request(url, data=json.dumps(body).encode("utf-8"), headers=headers, method="POST")
        try:
            with urlopen(req, timeout=30) as resp:
                data = resp.read().decode("utf-8")
                obj = json.loads(data)
        except Exception:
            return []
        matches = obj.get("matches") or []
        out: list[dict[str, Any]] = []
        for rank, m in enumerate(matches[:top_k]):
            meta = dict(m.get("metadata") or {})
            # Fallback metadata keys for text content
            txt = (
                str(meta.get("text") or meta.get("chunk") or meta.get("content") or "")
            )
            out.append(
                {
                    "id": str(m.get("id")),
                    "text": txt,
                    "metadata": meta,
                    "score": float(m.get("score") or 0.0),
                    "rank": rank + 1,
                }
            )
        return out

    def add(
        self,
        texts: list[str],
        metadatas: list[dict[str, Any]],
        ids: list[str],
        backend: EmbeddingBackend,
    ) -> None:
        if not texts:
            return
        vectors: list[dict[str, Any]] = []
        # Always compute dense values for compatibility with dense indexes
        try:
            vecs = backend.embed_texts(texts)
        except Exception:
            vecs = np.zeros((len(texts), 0), dtype=np.float32)
        # Optionally compute sparse encodings when model configured
        encs = self._encode_sparse_texts(texts) if self.use_sparse else []
        for i, (vid, meta) in enumerate(zip(ids, metadatas, strict=False)):
            md = dict(meta or {})
            if "text" not in md:
                md["text"] = texts[i]
            try:
                values = [float(x) for x in (vecs[i].tolist() if vecs.size else [])]
            except Exception:
                values = []
            vec: dict[str, Any] = {"id": str(vid), "values": values, "metadata": md}
            if self.use_sparse and i < len(encs):
                sp = encs[i]
                vec["sparseValues"] = {"indices": sp.get("indices", []), "values": sp.get("values", [])}
            vectors.append(vec)
        import json
        from urllib.request import Request, urlopen
        url = f"https://{self.host}/vectors/upsert"
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Api-Key": self.api_key,
        }
        # Batch upserts to avoid payload size limits
        batch_size = 100
        for i in range(0, len(vectors), batch_size):
            chunk = vectors[i : i + batch_size]
            body: dict[str, Any] = {"vectors": chunk}
            if self.namespace:
                body["namespace"] = self.namespace
            req = Request(url, data=json.dumps(body).encode("utf-8"), headers=headers, method="POST")
            try:
                with urlopen(req, timeout=60) as resp:
                    _ = resp.read()
            except Exception as e:
                try:
                    detail = ""
                    try:
                        # HTTPError supports reading response body
                        detail = getattr(e, "read", lambda: b"")().decode("utf-8")
                    except Exception:
                        detail = ""
                    msg = f"Pinecone upsert error (batch {i}-{i+len(chunk)}): {e}"
                    if detail:
                        msg += f" | body: {detail}"
                    print(msg)
                except Exception:
                    pass

    def save(self) -> None:
        # No-op for remote store
        return


def get_backend() -> EmbeddingBackend:
    # Prefer application config which loads dotenv reliably
    try:
        from .config import get_settings
        settings = get_settings()
        provider = settings.resolve_embedding_provider()
        st_model = settings.st_model_name
        openai_model = settings.openai_embeddings_model
        openai_key = settings.openai_api_key
        base_url = settings.openai_base_url
    except Exception:
        provider = str(_cfg_get("EMBEDDING_PROVIDER", "auto") or "auto").strip().lower()
        st_model = str(_cfg_get("ST_MODEL", "all-MiniLM-L6-v2") or "all-MiniLM-L6-v2")
        openai_model = str(
            _cfg_get("OPENAI_EMBED_MODEL", "text-embedding-3-small") or "text-embedding-3-small"
        )
        openai_key = _cfg_get("OPENAI_API_KEY", None)
        base_url = _cfg_get("OPENAI_BASE_URL", None)
        if provider not in {"openai", "sentence-transformers"}:
            provider = "openai" if openai_key else "sentence-transformers"
    try:
        print(f"Embedding backend chosen: {provider} | model: {openai_model if provider=='openai' else st_model}")
    except Exception:
        pass
    if provider == "openai":
        return OpenAIEmbeddingBackend(model=openai_model, api_key=openai_key, base_url=base_url)
    return STEmbeddingBackend(model_name=st_model)


def get_store(index_name: str | None = None):
    # Prefer Pinecone when configured
    api_key = str(_cfg_get("PINECONE_API_KEY", os.environ.get("PINECONE_API_KEY")) or "").strip()
    host = str(_cfg_get("PINECONE_INDEX_HOST", os.environ.get("PINECONE_INDEX_HOST")) or "").strip()
    model = str(_cfg_get("PINECONE_MODEL", os.environ.get("PINECONE_MODEL")) or "").strip()
    embed_url = str(_cfg_get("PINECONE_EMBED_URL", os.environ.get("PINECONE_EMBED_URL")) or "").strip()
    if api_key and host:
        return PineconeVectorStore(api_key=api_key, host=host, namespace=index_name, model=model or None, embed_url=embed_url or None)
    # Fallback to local disk vectorstore
    persist = resolve_index_dir(index_name)
    store = SimpleVectorStore(persist)
    store.load()
    return store


def reset_store(index_name: str | None = None) -> None:
    """Convenience to clear the vector store on disk and memory."""
    persist = resolve_index_dir(index_name)
    store = SimpleVectorStore(persist)
    store.clear()
