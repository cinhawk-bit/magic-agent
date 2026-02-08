import json
from pathlib import Path
from typing import Optional

from ..vs_paths import resolve_index_dir

import typer

from ..ingest import ingest as ingest_fn
from ..utils import search_scryfall

ingest = typer.Typer(help="Ingestion and Scryfall utilities", invoke_without_command=True)


@ingest.callback()
def ingest_default(
    ctx: typer.Context,
    source: Optional[str] = typer.Option(
        None, "--source", help="Folder or single .txt/.md/.csv file"
    ),
    index_name: Optional[str] = typer.Option(
        None, "--index-name", help="Optional sub-index name"
    ),
    csv_column: Optional[str] = typer.Option(
        None, "--csv-column", help="CSV column to ingest as text"
    ),
    changed_only: bool = typer.Option(False, "--changed-only", help="Skip unchanged files"),
    use_scryfall: bool = typer.Option(
        False,
        "--use-scryfall",
        help="Enrich CSV rows using Scryfall by Scryfall ID if present",
    ),
    chunk_size: Optional[int] = typer.Option(None, "--chunk-size", help="Override chunk size"),
    chunk_overlap: Optional[int] = typer.Option(
        None, "--chunk-overlap", help="Override chunk overlap"
    ),
):
    """Default behavior: run ingestion when no subcommand is provided.

    Allows `python -m magic_agent ingest --source ...` without specifying `do-ingest`.
    """
    # If a subcommand was invoked, do nothing here.
    if ctx.invoked_subcommand is not None:
        return
    files, chunks = ingest_fn(
        source=source,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        csv_column=csv_column,
        index_name=index_name,
        changed_only=changed_only,
        use_scryfall=use_scryfall,
    )
    typer.echo(f"Ingested {files} files into {chunks} chunks.")


@ingest.command(name="index-summary")
def index_summary(
    index_name: Optional[str] = typer.Option(None, "--index-name", help="Optional sub-index name"),
):
    """Summarize an index: chunk count and last ingest time."""
    idx_dir = resolve_index_dir(index_name)
    records_path = idx_dir / "records.jsonl"
    manifest_path = idx_dir / "ingest_manifest.json"
    count = 0
    last_ingest_ts = None
    try:
        if records_path.exists():
            with records_path.open("r", encoding="utf-8") as fh:
                for _ in fh:
                    count += 1
        if manifest_path.exists():
            # Use file modified time as last ingest time
            last_ingest_ts = manifest_path.stat().st_mtime
    except Exception:
        pass
    out = {
        "index_dir": idx_dir.as_posix(),
        "chunk_count": count,
        "last_ingest_epoch": last_ingest_ts,
    }
    typer.echo(json.dumps(out, ensure_ascii=False, indent=2))


@ingest.command(name="ingest-synergy")
def ingest_synergy(
    source: str = typer.Option(
        "magic_agent/Synergy Library.csv", "--source", help="Path to synergy CSV"
    ),
    chunk_size: Optional[int] = typer.Option(
        None, "--chunk-size", help="Override chunk size for oracle text"
    ),
    chunk_overlap: Optional[int] = typer.Option(
        None, "--chunk-overlap", help="Override chunk overlap for oracle text"
    ),
):
    files, chunks = ingest_fn(
        source=source,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        csv_column=None,
        index_name="synergy",
        changed_only=False,
        use_scryfall=True,
    )
    typer.echo(f"Ingested {files} files into {chunks} chunks (index: synergy).")


@ingest.command(name="do-ingest")
def do_ingest(
    source: Optional[str] = typer.Option(None, "--source", help="Folder or single .txt/.md/.csv file"),
    index_name: Optional[str] = typer.Option(None, "--index-name", help="Optional sub-index name"),
    csv_column: Optional[str] = typer.Option(
        None, "--csv-column", help="CSV column to ingest as text"
    ),
    changed_only: bool = typer.Option(False, "--changed-only", help="Skip unchanged files"),
    use_scryfall: bool = typer.Option(
        False, "--use-scryfall", help="Enrich CSV rows using Scryfall by Scryfall ID if present"
    ),
    chunk_size: Optional[int] = typer.Option(None, "--chunk-size", help="Override chunk size"),
    chunk_overlap: Optional[int] = typer.Option(
        None, "--chunk-overlap", help="Override chunk overlap"
    ),
):
    """Ingest files into the local vectorstore (Typer wrapper)."""
    files, chunks = ingest_fn(
        source=source,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        csv_column=csv_column,
        index_name=index_name,
        changed_only=changed_only,
        use_scryfall=use_scryfall,
    )
    typer.echo(f"Ingested {files} files into {chunks} chunks.")


@ingest.command(name="scryfall-search")
def scryfall_search_cmd(
    query: str = typer.Option(
        ..., "--query", help="Scryfall query string (e.g., 'oracle:\"experience counter\" id<=GU')"
    ),
    max_results: int = typer.Option(40, "--max-results", help="Max results to return"),
):
    """Run a Scryfall search and print lightweight card info as JSON."""
    cards = search_scryfall(query, max_results=max_results)
    out = [
        {
            "id": c.get("id"),
            "name": c.get("name"),
            "type_line": c.get("type_line"),
            "oracle_text": c.get("oracle_text"),
            "api_uri": c.get("uri"),
        }
        for c in cards
    ]
    typer.echo(json.dumps(out, ensure_ascii=False, indent=2))


@ingest.command(name="export-json")
def export_json(
    source: Optional[str] = typer.Option(None, "--source", help="Folder or single .txt/.md/.csv file"),
    index_name: Optional[str] = typer.Option(None, "--index-name", help="Optional sub-index name"),
    csv_column: Optional[str] = typer.Option(None, "--csv-column", help="CSV column to ingest as text"),
    chunk_size: Optional[int] = typer.Option(None, "--chunk-size", help="Override chunk size"),
    chunk_overlap: Optional[int] = typer.Option(None, "--chunk-overlap", help="Override chunk overlap"),
    use_scryfall: bool = typer.Option(False, "--use-scryfall", help="Enrich CSV rows using Scryfall by Scryfall ID if present"),
    output: Optional[str] = typer.Option(None, "--output", help="Output JSONL path (defaults to index dir)"),
):
    """Export chunks as JSONL with embeddings for external upsert pipelines (e.g., Pinecone)."""
    from ..ingest import _cfg_get, chunk_text, fetch_scryfall_card, iter_text_files, read_file
    from ..store import get_backend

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

    # Build file list
    files: list[Path] = []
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
            typer.echo("No source files found.")
            raise typer.Exit(code=1)

    texts: list[str] = []
    ids: list[str] = []
    metas: list[dict] = []
    for f in files:
        if f.suffix.lower() == ".csv":
            with f.open("r", encoding="utf-8", newline="") as fh:
                reader = csv.DictReader(fh)
                if not reader.fieldnames:
                    blob = read_file(f)
                    parts = chunk_text(blob, chunk_size=chosen_chunk_size, chunk_overlap=chosen_chunk_overlap)
                    for idx, ch in enumerate(parts):
                        texts.append(ch); ids.append(f"{f.as_posix()}::chunk-{idx}"); metas.append({"source": f.as_posix(), "chunk": idx})
                else:
                    for row_idx, row in enumerate(reader):
                        text_item = row.get(csv_column, "").strip() if (csv_column and csv_column in row) else "\n".join([str(v).strip() for v in row.values() if isinstance(v, str) and v.strip()])
                        if not text_item:
                            continue
                        card_meta: dict = {}
                        if use_scryfall:
                            try:
                                sid_val = None
                                for key in ("Scryfall ID", "ScryfallID"):
                                    if key in row and row.get(key):
                                        sid_val = str(row.get(key)).strip(); break
                                if sid_val:
                                    c = fetch_scryfall_card(scryfall_id=sid_val)
                                    if c:
                                        card_meta = {"name": c.get("name"), "type_line": c.get("type_line"), "oracle_text": c.get("oracle_text"), "scryfall_id": c.get("id") or sid_val, "oracle_id": c.get("oracle_id")}
                                        ci_list = c.get("color_identity") or []
                                        if ci_list:
                                            card_meta["color_identity"] = "".join(ci_list)
                            except Exception:
                                card_meta = {}
                        parts = chunk_text(text_item, chunk_size=chosen_chunk_size, chunk_overlap=chosen_chunk_overlap)
                        for idx, ch in enumerate(parts):
                            _id = f"{f.as_posix()}::row-{row_idx}::chunk-{idx}"
                            meta = {"source": f.as_posix(), "row": row_idx, "chunk": idx}
                            for k, v in card_meta.items():
                                if v is not None and k not in meta:
                                    meta[k] = v
                            for key in ("Card Name", "Name"):
                                if key in row and row.get(key): meta["name"] = str(row.get(key)).strip(); break
                            for key in ("Card types", "Types"):
                                if key in row and row.get(key): meta["types"] = str(row.get(key)).strip(); break
                            for key in ("rule_id", "Rule ID"):
                                if key in row and row.get(key): meta["rule_id"] = str(row.get(key)).strip(); break
                            for key in ("section", "Section"):
                                if key in row and row.get(key): meta["section"] = str(row.get(key)).strip(); break
                            for key in ("header", "Title"):
                                if key in row and row.get(key): meta["header"] = str(row.get(key)).strip(); break
                            texts.append(ch); ids.append(_id); metas.append(meta)
        else:
            blob = read_file(f)
            parts = chunk_text(blob, chunk_size=chosen_chunk_size, chunk_overlap=chosen_chunk_overlap)
            for idx, ch in enumerate(parts):
                texts.append(ch); ids.append(f"{f.as_posix()}::chunk-{idx}"); metas.append({"source": f.as_posix(), "chunk": idx})

    backend = get_backend()
    import json as _json
    # Detect Pinecone sparse model for export
    from ..ingest import _cfg_get
    pinecone_model = str(_cfg_get("PINECONE_MODEL", None) or "").strip().lower()
    pinecone_embed_url = str(_cfg_get("PINECONE_EMBED_URL", None) or "https://api.pinecone.io/v1/embeddings")
    pinecone_api_key = str(_cfg_get("PINECONE_API_KEY", None) or "")
    use_sparse = bool(pinecone_model and ("sparse" in pinecone_model))
    # Sparse encoder via Pinecone inference
    def _encode_sparse(text_list: list[str]) -> list[dict]:
        if not text_list:
            return []
        import json
        from urllib.request import Request, urlopen
        body = {"model": pinecone_model or "pinecone-sparse-english-v0", "input": text_list}
        headers = {"Content-Type": "application/json", "Accept": "application/json", "Api-Key": pinecone_api_key}
        req = Request(pinecone_embed_url, data=json.dumps(body).encode("utf-8"), headers=headers, method="POST")
        try:
            with urlopen(req, timeout=60) as resp:
                data = resp.read().decode("utf-8")
                obj = json.loads(data)
        except Exception:
            return []
        out = []
        items = obj.get("data") or obj.get("results") or []
        for it in items:
            sp = it.get("sparse") or {}
            out.append({"indices": sp.get("indices") or [], "values": sp.get("values") or []})
        return out
    if texts:
        # Determine output path
        if output:
            out_path = Path(output)
        else:
            idx_dir = resolve_index_dir(index_name)
            out_path = idx_dir / "vectors_export.jsonl"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with out_path.open("w", encoding="utf-8") as fh:
            if use_sparse:
                encs = _encode_sparse(texts)
                for i, vid in enumerate(ids):
                    md = dict(metas[i] or {})
                    if "text" not in md:
                        md["text"] = texts[i]
                    sp = encs[i] if i < len(encs) else {"indices": [], "values": []}
                    obj = {"id": str(vid), "sparseValues": sp, "metadata": md}
                    fh.write(_json.dumps(obj, ensure_ascii=False) + "\n")
                typer.echo(f"Wrote {len(texts)} sparse vectors to {out_path}.")
            else:
                try:
                    vecs = backend.embed_texts(texts)
                except Exception as e:
                    typer.echo(f"Failed to embed texts: {e}"); raise typer.Exit(code=1)
                for i, vid in enumerate(ids):
                    try:
                        values = [float(x) for x in vecs[i].tolist()]
                    except Exception:
                        values = []
                    md = dict(metas[i] or {})
                    if "text" not in md:
                        md["text"] = texts[i]
                    obj = {"id": str(vid), "values": values, "metadata": md}
                    fh.write(_json.dumps(obj, ensure_ascii=False) + "\n")
                typer.echo(f"Wrote {len(texts)} vectors to {out_path}.")
    else:
        typer.echo("No chunks generated.")
