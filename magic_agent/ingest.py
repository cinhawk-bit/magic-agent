from __future__ import annotations

import csv
import json
from pathlib import Path
import re

import importlib.util
from .vs_paths import resolve_index_dir
from .store import get_backend, get_store
from .utils import chunk_text, fetch_scryfall_card, iter_text_files, read_file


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

def _cfg_get(key: str, default: str | None = None) -> str | None:
    try:
        if _cfg_mod is not None and hasattr(_cfg_mod, "get"):
            return getattr(_cfg_mod, "get")(key, default)
    except Exception:
        return default
    return default


def ingest(
    source: str | None = None,
    chunk_size: int | None = None,
    chunk_overlap: int | None = None,
    csv_column: str | None = None,
    index_name: str | None = None,
    changed_only: bool = False,
    use_scryfall: bool = False,
) -> tuple[int, int]:
    """Ingest `.txt`/`.md` files into the local vector store.

    - `source` may be a folder or a single file; if omitted, uses MAGIC_DATA_DIR.
    Returns (files_count, chunks_count)
    """
    try:
        chosen_chunk_size = int(_cfg_get("MAGIC_CHUNK_SIZE", "225") or "225")
    except Exception:
        chosen_chunk_size = 225
    if chunk_size is not None:
        chosen_chunk_size = chunk_size
    try:
        chosen_chunk_overlap = int(_cfg_get("MAGIC_CHUNK_OVERLAP", "25") or "25")
    except Exception:
        chosen_chunk_overlap = 25
    if chunk_overlap is not None:
        chosen_chunk_overlap = chunk_overlap

    store = get_store(index_name=index_name)
    backend = get_backend()

    # Determine index directory for dedup + manifest
    index_dir = resolve_index_dir(index_name)
    records_path = index_dir / "records.jsonl"
    manifest_path = index_dir / "ingest_manifest.json"

    # Track existing IDs for de-duplication
    existing_ids: set[str] = set()
    if records_path.exists():
        try:
            with records_path.open("r", encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        obj = json.loads(line)
                        _id = obj.get("id")
                        if _id:
                            existing_ids.add(str(_id))
                    except Exception:
                        continue
        except Exception:
            pass

    manifest: dict[str, float] = {}
    if manifest_path.exists():
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except Exception:
            manifest = {}

    files: list[Path] = []
    skipped_unchanged_files = 0
    processed_files = 0
    added_chunks = 0
    skipped_duplicate_chunks = 0
    if source:
        src_path = Path(source)
        if src_path.is_file():
            files = [src_path]
        else:
            src_path.mkdir(parents=True, exist_ok=True)
            files = list(iter_text_files(src_path))
    else:
        data_root = Path(_cfg_get("MAGIC_DATA_DIR", "./magic_agent/data") or "./magic_agent/data")
        data_root.mkdir(parents=True, exist_ok=True)
        files = list(iter_text_files(data_root))
        if not files:
            demo = data_root / "README_demo.md"
            demo.write_text(
                """# Magic Library Demo\n\nThis is a tiny demo document for your RAG agent.\nAdd your own .txt or .md files in this folder to index them.\n""",
                encoding="utf-8",
            )
            files = [demo]

    all_texts: list[str] = []
    all_ids: list[str] = []
    all_metadatas: list[dict] = []

    def _extract_meta_from_text(text: str) -> dict[str, str]:
        meta: dict[str, str] = {}
        # Rule id like 903.4 or 903.4a
        m_rule = re.search(r"\b(\d{3}\.\d+[a-z]?)\b", text, flags=re.IGNORECASE)
        if m_rule:
            meta["rule_id"] = m_rule.group(1)
        # Section heading like "903. Commander" or line starting with "903."
        m_sec = re.search(r"(?m)^\s*(\d{3})\.\s+", text)
        if m_sec:
            meta["section"] = m_sec.group(1)
        # Header: if chunk begins with a rule line (e.g., "903.4. Commander Tax"), capture trailing title
        m_hdr = re.search(r"(?m)^\s*(?:\d{3}\.\d+[a-z]?)\.\s*(.+)$", text)
        if m_hdr:
            meta["header"] = m_hdr.group(1).strip()
        else:
            # Fallback: if chunk begins with a section line, capture its title
            m_hdr2 = re.search(r"(?m)^\s*(?:\d{3})\.\s*(.+)$", text)
            if m_hdr2:
                meta["header"] = m_hdr2.group(1).strip()
        return meta

    def _extract_file_meta(path: Path) -> dict[str, str]:
        """Parse filenames like '7. Additional Rules.txt' to derive part number and title.
        Also handle non-numbered docs like 'Glossary.txt'.
        """
        stem = path.stem.strip()
        out: dict[str, str] = {"doc_title": stem}
        m = re.match(r"^(\d+)\s*\.\s*(.+)$", stem)
        if m:
            out["part"] = m.group(1)
            out["part_title"] = m.group(2).strip()
        else:
            # If it's a known document like Glossary, set title
            if stem.lower() == "glossary":
                out["part_title"] = "Glossary"
        return out

    for f in files:
        # Skip unchanged files if requested
        try:
            mtime = f.stat().st_mtime
        except Exception:
            mtime = None
        if changed_only and mtime is not None:
            prev = manifest.get(f.as_posix())
            if prev is not None and mtime <= prev:
                skipped_unchanged_files += 1
                continue
        processed_files += 1
        # Special handling for CSV files: treat each row (or selected column) as a document
        if f.suffix.lower() == ".csv":
            with f.open("r", encoding="utf-8", newline="") as fh:
                reader = csv.DictReader(fh)
                # If no header, fall back to reading as plain text
                if reader.fieldnames:
                    for row_idx, row in enumerate(reader):
                        if csv_column and csv_column in row:
                            text_item = row.get(csv_column, "").strip()
                        else:
                            # Concatenate all non-empty stringy values
                            values = [
                                str(v).strip()
                                for v in row.values()
                                if isinstance(v, str) and v.strip()
                            ]
                            text_item = "\n".join(values)
                        if not text_item:
                            continue
                        # Optional: look up Scryfall to enrich metadata if present
                        card_meta: dict = {}
                        if use_scryfall:
                            try:
                                sid_val = None
                                for key in ("Scryfall ID", "ScryfallID"):
                                    if key in row and row.get(key):
                                        sid_val = str(row.get(key)).strip()
                                        break
                                if sid_val:
                                    c = fetch_scryfall_card(scryfall_id=sid_val)
                                    if c:
                                        card_meta = {
                                            "name": c.get("name"),
                                            "type_line": c.get("type_line"),
                                            "oracle_text": c.get("oracle_text"),
                                            "scryfall_id": c.get("id") or sid_val,
                                            "oracle_id": c.get("oracle_id"),
                                        }
                                        ci_list = c.get("color_identity") or []
                                        if ci_list:
                                            card_meta["color_identity"] = "".join(ci_list)
                            except Exception:
                                card_meta = {}

                        chunks = chunk_text(
                            text_item,
                            chunk_size=chosen_chunk_size,
                            chunk_overlap=chosen_chunk_overlap,
                        )
                        for idx, chunk in enumerate(chunks):
                            _id = f"{f.as_posix()}::row-{row_idx}::chunk-{idx}"
                            if _id in existing_ids:
                                skipped_duplicate_chunks += 1
                                continue
                            all_texts.append(chunk)
                            all_ids.append(_id)
                            added_chunks += 1
                            meta = {"source": f.as_posix(), "row": row_idx, "chunk": idx}
                            # Merge in card_meta first so row fields can override
                            for k, v in card_meta.items():
                                if v is not None and k not in meta:
                                    meta[k] = v
                            # Include common CSV fields if present for downstream tooling
                            for key in ("Card Name", "Name"):
                                if key in row and row.get(key):
                                    meta["name"] = str(row.get(key)).strip()
                                    break
                            for key in ("Card types", "Types"):
                                if key in row and row.get(key):
                                    meta["types"] = str(row.get(key)).strip()
                                    break
                            # Include rules glossary fields when present
                            for key in ("rule_id", "Rule ID"):
                                if key in row and row.get(key):
                                    meta["rule_id"] = str(row.get(key)).strip()
                                    break
                            for key in ("section", "Section"):
                                if key in row and row.get(key):
                                    meta["section"] = str(row.get(key)).strip()
                                    break
                            for key in ("header", "Title"):
                                if key in row and row.get(key):
                                    meta["header"] = str(row.get(key)).strip()
                                    break
                            # Normalize synergy/tags to canonical set if present
                            for key in ("Synergy", "Tags"):
                                if key in row and row.get(key):
                                    try:
                                        from .synergy import normalize_tags

                                        raw = [
                                            t.strip()
                                            for t in str(row.get(key)).split(",")
                                            if t.strip()
                                        ]
                                        norm = normalize_tags(raw)
                                        if norm:
                                            meta["tags"] = ", ".join(norm)
                                    except Exception:
                                        meta["tags"] = str(row.get(key)).strip()
                                    break
                            # Always derive signals from oracle_text when available
                            try:
                                from .synergy import extract_signals

                                sig = extract_signals(
                                    card_meta.get("oracle_text") if card_meta else None
                                )
                                if sig.sources:
                                    meta["signals_sources"] = sorted(list(sig.sources))
                                if sig.payoffs:
                                    meta["signals_payoffs"] = sorted(list(sig.payoffs))
                            except Exception:
                                pass
                            for key in ("Scryfall ID", "ScryfallID"):
                                if key in row and row.get(key):
                                    meta["scryfall_id"] = str(row.get(key)).strip()
                                    break
                            for key in (
                                "Color identities",
                                "Color Identity",
                                "ColorIdentity",
                                "Colors",
                            ):
                                if key in row and row.get(key):
                                    # Normalize to compact letters e.g., "GU"
                                    val = str(row.get(key)).upper()
                                    letters = "".join(
                                        [c for c in val if c in {"W", "U", "B", "R", "G"}]
                                    )
                                    if letters:
                                        meta["color_identity"] = letters
                                    break
                            all_metadatas.append(meta)
                else:
                    # No headers: read whole file as text
                    text = read_file(f)
                    chunks = chunk_text(
                        text, chunk_size=chosen_chunk_size, chunk_overlap=chosen_chunk_overlap
                    )
                    for idx, chunk in enumerate(chunks):
                        _id = f"{f.as_posix()}::chunk-{idx}"
                        if _id in existing_ids:
                            skipped_duplicate_chunks += 1
                            continue
                        all_texts.append(chunk)
                        all_ids.append(_id)
                        added_chunks += 1
                        all_metadatas.append({"source": f.as_posix(), "chunk": idx})
        else:
            text = read_file(f)
            chunks = chunk_text(
                text, chunk_size=chosen_chunk_size, chunk_overlap=chosen_chunk_overlap
            )
            file_meta = _extract_file_meta(f)
            for idx, chunk in enumerate(chunks):
                _id = f"{f.as_posix()}::chunk-{idx}"
                if _id in existing_ids:
                    skipped_duplicate_chunks += 1
                    continue
                all_texts.append(chunk)
                all_ids.append(_id)
                added_chunks += 1
                meta = {"source": f.as_posix(), "chunk": idx}
                # Merge file-level metadata first
                for k, v in file_meta.items():
                    if v and k not in meta:
                        meta[k] = v
                # Enrich metadata from chunk text
                try:
                    em = _extract_meta_from_text(chunk)
                    for k, v in em.items():
                        if v and k not in meta:
                            meta[k] = v
                except Exception:
                    pass
                all_metadatas.append(meta)

        # Update manifest for processed file
        if mtime is not None:
            manifest[f.as_posix()] = mtime

    if all_texts:
        store.add(texts=all_texts, metadatas=all_metadatas, ids=all_ids, backend=backend)
        store.save()

    # Persist manifest
    try:
        index_dir.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    except Exception:
        pass

    # Concise progress summary
    try:
        print(f"Processed files: {processed_files}/{len(files)}")
        if changed_only:
            print(f"Skipped unchanged files: {skipped_unchanged_files}")
        print(f"Added chunks: {added_chunks}")
        if skipped_duplicate_chunks:
            print(f"Duplicate chunks skipped: {skipped_duplicate_chunks}")
        print("Manifest updated.")
    except Exception:
        pass

    return (len(files), len(all_texts))


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Ingest text/Markdown/CSV files into the local vector store."
    )
    parser.add_argument(
        "--source", type=str, default=None, help="Folder or single file with .txt/.md/.csv"
    )
    parser.add_argument(
        "--chunk-size", type=int, default=None, help="Chunk size in characters (overrides settings)"
    )
    parser.add_argument(
        "--chunk-overlap",
        type=int,
        default=None,
        help="Chunk overlap in characters (overrides settings)",
    )
    parser.add_argument(
        "--csv-column",
        type=str,
        default=None,
        help="For CSV files, use this column as the text content",
    )
    parser.add_argument(
        "--index-name", type=str, default=None, help="Optional sub-index name (e.g., 'deck_ezuri')"
    )
    parser.add_argument(
        "--changed-only", action="store_true", help="Skip unchanged files and de-duplicate IDs"
    )
    args = parser.parse_args()

    files, chunks = ingest(
        source=args.source,
        chunk_size=args.chunk_size,
        chunk_overlap=args.chunk_overlap,
        csv_column=args.csv_column,
        index_name=args.index_name,
        changed_only=args.changed_only,
    )
    print(f"Ingested {files} files into {chunks} chunks.")
