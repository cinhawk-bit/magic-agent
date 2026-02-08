from __future__ import annotations

import json
import os
import time
from collections.abc import Iterable
from pathlib import Path
from typing import Any, TypedDict
from urllib.parse import quote as urlquote

import requests


class ScryfallCard(TypedDict, total=False):
    id: str | None
    oracle_id: str | None
    name: str | None
    type_line: str | None
    oracle_text: str | None
    colors: list[str] | None
    color_identity: list[str] | None
    set: str | None
    collector_number: str | None
    rarity: str | None
    uri: str | None
    scryfall_uri: str | None
    prices: dict[str, Any] | None
    cmc: float | None
    mana_value: float | None


def iter_text_files(root: Path) -> Iterable[Path]:
    exts = {".txt", ".md", ".markdown"}
    for p in root.rglob("*"):
        if p.is_file() and p.suffix.lower() in exts:
            yield p


def read_file(path: Path) -> str:
    # Simple UTF-8 read with fallback
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return path.read_text(errors="ignore")


def chunk_text(text: str, chunk_size: int = 800, chunk_overlap: int = 100) -> list[str]:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    chunks: list[str] = []
    for para in paragraphs:
        start = 0
        while start < len(para):
            end = min(len(para), start + chunk_size)
            chunks.append(para[start:end])
            start = end - chunk_overlap
            if start < 0:
                start = 0
            if start >= len(para):
                break
            if end == len(para):
                break
    # Fallback when no paragraphs
    if not chunks and text:
        for i in range(0, len(text), chunk_size - chunk_overlap):
            chunks.append(text[i : i + chunk_size])
    return chunks


def build_prompt(context_chunks: list[str], question: str) -> str:
    """Construct the user prompt from retrieved context and the question.

    Behavior can be toggled via STRICT_CONTEXT env var (default: false):
    - STRICT_CONTEXT=true: Only answer from context; otherwise say "I don't know".
    - STRICT_CONTEXT=false: Prioritize context; if insufficient, provide a concise best-effort answer.
    """
    context = "\n\n".join(f"[Source {i+1}] {c}" for i, c in enumerate(context_chunks))
    strict = os.environ.get("STRICT_CONTEXT", "false").lower() in {"1", "true", "yes"}
    if strict:
        instructions = (
            "You are a helpful assistant. Use ONLY the provided context to answer.\n"
            "If the answer is not in the context, say you don't know.\n"
        )
    else:
        instructions = (
            "You are a helpful assistant. Prioritize the provided context to answer.\n"
            "If the context seems insufficient, provide a concise best-effort answer and note assumptions.\n"
        )
    return f"{instructions}\nContext:\n{context}\n\nQuestion: {question}\nAnswer:"


# --- Scryfall helpers ---


def _scryfall_cache_path(data_dir: str) -> Path:
    p = Path(data_dir) / "scryfall_cache.jsonl"
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def load_scryfall_cache(data_dir: str) -> dict[str, ScryfallCard]:
    cache_file = _scryfall_cache_path(data_dir)
    cache: dict[str, ScryfallCard] = {}
    if cache_file.exists():
        with cache_file.open("r", encoding="utf-8") as f:
            for line in f:
                try:
                    item = json.loads(line)
                    key = item.get("id") or item.get("scryfall_id")
                    if key:
                        cache[str(key)] = item  # type: ignore[assignment]
                except Exception:
                    continue
    return cache


def append_scryfall_cache(data_dir: str, item: ScryfallCard) -> None:
    cache_file = _scryfall_cache_path(data_dir)
    with cache_file.open("a", encoding="utf-8") as f:
        f.write(json.dumps(item, ensure_ascii=False) + "\n")


def fetch_scryfall_card(
    *,
    scryfall_id: str | None = None,
    name: str | None = None,
    data_dir: str | None = None,
    timeout: float = 10.0,
    retries: int = 2,
) -> ScryfallCard | None:
    """Fetch a card from Scryfall by UUID or name, with simple JSONL cache in data_dir.

    Returns a dict with keys like: id, name, type_line, oracle_text, colors, keywords, etc.
    """
    from .config import get_settings

    settings = get_settings()
    dd = data_dir or settings.data_dir
    cache = load_scryfall_cache(dd)
    if scryfall_id and scryfall_id in cache:
        return cache[scryfall_id]

    base = "https://api.scryfall.com/cards"
    url = None
    if scryfall_id:
        url = f"{base}/{scryfall_id}"
    elif name:
        # Use named endpoint exact match first
        url = f"{base}/named?exact={urlquote(name)}"
    else:
        return None

    for _attempt in range(retries + 1):
        try:
            resp = requests.get(url, timeout=timeout)
            if resp.status_code == 200:
                data = resp.json()
                card: ScryfallCard = {
                    "id": data.get("id"),
                    "oracle_id": data.get("oracle_id"),
                    "name": data.get("name"),
                    "type_line": data.get("type_line"),
                    "oracle_text": data.get("oracle_text"),
                    "colors": data.get("colors"),
                    "color_identity": data.get("color_identity"),
                    "set": data.get("set"),
                    "collector_number": data.get("collector_number"),
                    "rarity": data.get("rarity"),
                    # API URI (JSON endpoint)
                    "uri": data.get("uri"),
                    # Public website URL for the card page
                    "scryfall_uri": data.get("scryfall_uri"),
                    "prices": data.get("prices"),
                    "cmc": data.get("cmc"),
                    "mana_value": data.get("mana_value"),
                }
                append_scryfall_cache(dd, card)
                return card
            else:
                Exception(f"HTTP {resp.status_code}: {resp.text[:120]}")
        except Exception:
            pass
        time.sleep(0.5)
    return None


def search_scryfall(
    query: str, *, max_results: int = 40, timeout: float = 10.0
) -> list[ScryfallCard]:
    """Search Scryfall and return lightweight card dicts (name, id, uri, prices, type_line, oracle_text).

    `query` uses Scryfall syntax, e.g.: `legal:commander usd<=3 id<=GU token`
    """
    url = "https://api.scryfall.com/cards/search"
    params = {"q": query}
    out: list[ScryfallCard] = []
    try:
        resp = requests.get(url, params=params, timeout=timeout)
        if resp.status_code != 200:
            return out
        data = resp.json()
        for d in data.get("data", [])[:max_results]:
            out.append(
                {
                    "id": d.get("id"),
                    "name": d.get("name"),
                    "type_line": d.get("type_line"),
                    "oracle_text": d.get("oracle_text"),
                    "uri": d.get("uri"),
                    "prices": d.get("prices"),
                    "cmc": d.get("cmc"),
                    "mana_value": d.get("mana_value"),
                }
            )
    except Exception:
        return out
    return out


def suggest_synergy_tags(
    oracle_text: str | None, type_line: str | None, existing_tags: list[str] | None = None
) -> list[str]:
    text = (oracle_text or "").lower()
    tline = (type_line or "").lower()
    out: list[str] = []

    def add(tag: str):
        if tag not in out:
            out.append(tag)

    # Type-based
    if "artifact" in tline:
        add("Artifacts")
    if "enchantment" in tline:
        add("Enchantments")
    if "land" in tline:
        add("Lands")
    if "creature" in tline:
        add("Creatures")
    if "planeswalker" in tline:
        add("Planeswalkers")

    # Oracle text keywords
    if "token" in text:
        add("Tokens")
    if "food" in text:
        add("Food")
    if "treasure" in text:
        add("Treasure")
    if "blood" in text:
        add("Blood")
    if "landfall" in text:
        add("Landfall")
    if "convoke" in text:
        add("Convoke")
    if "affinity" in text:
        add("Affinity")
    if "energy" in text:
        add("Energy")
    if "crew" in text or "vehicle" in text:
        add("Vehicles")
    if "equip" in text or "equipment" in text:
        add("Equipment")
    if "+1/+1" in text or "counter" in text:
        add("Counters")
    if "graveyard" in text or "return" in text and "graveyard" in text:
        add("Graveyard")
    if "exile" in text:
        add("Exile")
    if "gain" in text and "life" in text:
        add("Life Gain")
    if "draw" in text and "card" in text:
        add("Card Draw")
    if "search your library for a land" in text or "add {" in text:
        add("Ramp")
    if "scry" in text:
        add("Scry")
    if "mill" in text:
        add("Mill")
    if "discard" in text:
        add("Discard")
    if "fight" in text:
        add("Fight")
    if "destroy target artifact" in text or "destroy target enchantment" in text:
        add("Artifact/Enchantment Removal")

    # Existing tags passthrough
    for t in existing_tags or []:
        if t and t not in out:
            out.append(t)
    return out
