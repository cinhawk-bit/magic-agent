import json
import importlib.util
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urlencode, quote
from urllib.request import Request, urlopen

import typer

"""Bridge to src integrations with robust per-module import.

- Ensure package-relative imports (e.g., `..core.config`) resolve by
  importing via the package name after adding `src` to `sys.path`.
"""
_src_airtable = None
_src_schema = None
pkg_root = Path(__file__).resolve().parents[2]

src_pkg_dir = pkg_root / "src"
if src_pkg_dir.exists():
    import sys
    try:
        sys.path.insert(0, str(src_pkg_dir))
    except Exception:
        pass
    try:
        _src_airtable = importlib.import_module("magic_agent.integrations.airtable")
    except Exception:
        _src_airtable = None
    try:
        _src_schema = importlib.import_module("magic_agent.integrations.airtable_schema")
    except Exception:
        _src_schema = None

from ..app_logging import get_logger
from ..config import get_settings
from ..errors import MISSING_BASE_ID_MSG
from ..ingest import ingest as ingest_fn
from ..airtable import write_csv

logger = get_logger("magic_agent.cli.airtable")

airtable = typer.Typer(help="Airtable operations: check access and optional metadata sync")


def _fallback_fetch_sample(api_key: str, base_id: str, table: str, fields: list[str]) -> dict[str, Any]:
    """Minimal HTTP GET to fetch one record when src integrations are unavailable."""
    base_url = "https://api.airtable.com/v0"
    params: dict[str, Any] = {"pageSize": 1}
    if fields:
        params["fields[]"] = fields
    query = f"?{urlencode(params, doseq=True)}"
    table_enc = quote(table, safe="")
    url = f"{base_url}/{base_id}/{table_enc}{query}"
    req = Request(url, headers={
        "Authorization": f"Bearer {api_key}",
        "Accept": "application/json",
    }, method="GET")
    with urlopen(req, timeout=30) as resp:
        data = resp.read()
        try:
            return json.loads(data.decode("utf-8"))
        except Exception:
            return {"raw": data}


def _meta_get(api_key: str, path: str) -> dict[str, Any]:
    base_url = "https://api.airtable.com/v0"
    url = f"{base_url}{path}"
    req = Request(url, headers={
        "Authorization": f"Bearer {api_key}",
        "Accept": "application/json",
    }, method="GET")
    with urlopen(req, timeout=30) as resp:
        data = resp.read()
        try:
            return json.loads(data.decode("utf-8"))
        except Exception:
            return {"raw": data}


def _fallback_list_records(api_key: str, base_id: str, table: str, page_size: int = 100, fields: list[str] | None = None) -> dict[str, Any]:
    """List records via stdlib HTTP with pagination, mirroring v0 responses."""
    base_url = "https://api.airtable.com/v0"
    table_enc = quote(table, safe="")
    url = f"{base_url}/{base_id}/{table_enc}"
    headers = {"Authorization": f"Bearer {api_key}", "Accept": "application/json"}
    all_records: list[dict[str, Any]] = []
    offset: str | None = None
    while True:
        params: dict[str, Any] = {"pageSize": page_size}
        if fields:
            params["fields[]"] = fields
        if offset:
            params["offset"] = offset
        query = f"?{urlencode(params, doseq=True)}"
        req = Request(f"{url}{query}", headers=headers, method="GET")
        with urlopen(req, timeout=30) as resp:
            data = resp.read()
            obj = json.loads(data.decode("utf-8"))
            all_records.extend(obj.get("records", []) or [])
            offset = obj.get("offset")
            if not offset:
                break
    return {"records": all_records}


def _fallback_delete_records(api_key: str, base_id: str, table: str, record_ids: list[str]) -> dict[str, Any]:
    base_url = "https://api.airtable.com/v0"
    table_enc = quote(table, safe="")
    url = f"{base_url}/{base_id}/{table_enc}"
    params = {"records[]": record_ids}
    query = f"?{urlencode(params, doseq=True)}"
    req = Request(f"{url}{query}", headers={
        "Authorization": f"Bearer {api_key}",
        "Accept": "application/json",
    }, method="DELETE")
    with urlopen(req, timeout=30) as resp:
        data = resp.read()
        try:
            return json.loads(data.decode("utf-8"))
        except Exception:
            return {"raw": data}


@airtable.command(name="airtable-check")
def airtable_check(
    base_id: Optional[str] = typer.Option(
        None, "--base-id", help="Airtable Base ID; defaults to AIRTABLE_BASE_ID in environment"
    ),
    table: Optional[str] = typer.Option(
        None,
        "--table",
        help="Optional table name to test by fetching a single record (e.g., 'Rules')",
    ),
    view: Optional[str] = typer.Option(
        None, "--view", help="Optional Airtable view name to use when fetching"
    ),
    fields: Optional[str] = typer.Option(
        None,
        "--fields",
        help="Optional comma-separated list of fields to request (e.g., Title,Text)",
    ),
):
    """Verify Airtable privileges: list bases/tables and optionally fetch 1 record."""
    import os

    api_key = os.environ.get("AIRTABLE_API_KEY")
    if not api_key:
        typer.echo("AIRTABLE_API_KEY missing in environment; set it via set_api_key or .env.")
        raise typer.Exit(code=1)
    try:
        logger.debug("Listing Airtable bases...")
        if _src_airtable and hasattr(_src_airtable, "AirtableClient"):
            client = _src_airtable.AirtableClient()
            # Airtable API doesn't provide a simple list bases endpoint via v0; skip base listing
            typer.echo(json.dumps({"bases": "use the Airtable UI to confirm"}, ensure_ascii=False, indent=2))
        else:
            typer.echo(json.dumps({"bases": "src integrations not available"}, ensure_ascii=False, indent=2))
    except Exception as e:
        typer.echo(f"Failed to initialize Airtable client: {e}")
        raise typer.Exit(code=1) from e
    if not base_id:
        base_id = os.environ.get("AIRTABLE_BASE_ID")
    if not base_id:
        typer.echo(MISSING_BASE_ID_MSG)
        raise typer.Exit(code=1)
    try:
        logger.debug(f"Preparing table check for base {base_id}...")
        # v0 API doesn't list tables; we can attempt a sample fetch when table provided
        if not table:
            typer.echo(json.dumps({"base_id": base_id, "tables": "specify --table to fetch sample"}, ensure_ascii=False, indent=2))
    except Exception as e:
        typer.echo(f"Failed to prepare table check for base {base_id}: {e}")
        raise typer.Exit(code=1) from e
    if table:
        try:
            field_list = [f.strip() for f in (fields.split(",") if fields else []) if f.strip()]
            logger.debug(f"Fetching sample record from table '{table}'...")
            client = _src_airtable.AirtableClient() if _src_airtable else None
            if client:
                resp = client.list_records(
                    base_id=base_id,
                    table_name=table,
                    page_size=1,
                    fields=field_list or None,
                )
            else:
                # Fallback minimal fetch to avoid blocking check
                resp = _fallback_fetch_sample(api_key=api_key, base_id=base_id, table=table, fields=field_list)
            recs = []
            try:
                recs = [r.get("fields", {}) for r in resp.get("records", [])]
            except Exception:
                pass
            typer.echo(
                json.dumps(
                    {"sample_count": len(recs), "sample": (recs[0] if recs else None)},
                    ensure_ascii=False,
                    indent=2,
                )
            )
        except Exception as e:
            typer.echo(f"Failed to fetch sample from table '{table}': {e}")
            raise typer.Exit(code=1) from e


@airtable.command(name="bases")
def list_bases():
    """List bases accessible to the current Airtable API key (Metadata API)."""
    import os
    api_key = os.environ.get("AIRTABLE_API_KEY")
    if not api_key:
        typer.echo("AIRTABLE_API_KEY missing; set it in .env or the environment.")
        raise typer.Exit(code=1)
    try:
        resp = _meta_get(api_key, "/meta/bases")
        typer.echo(json.dumps(resp, ensure_ascii=False, indent=2))
    except Exception as e:
        typer.echo(f"Failed to list bases via metadata API: {e}")
        raise typer.Exit(code=1)


@airtable.command(name="tables")
def list_tables(
    base_id: str = typer.Option(..., "--base-id", help="Airtable Base ID to list tables for"),
):
    """List tables in a base using the Metadata API."""
    import os
    api_key = os.environ.get("AIRTABLE_API_KEY")
    if not api_key:
        typer.echo("AIRTABLE_API_KEY missing; set it in .env or the environment.")
        raise typer.Exit(code=1)
    try:
        resp = _meta_get(api_key, f"/meta/bases/{base_id}/tables")
        typer.echo(json.dumps(resp, ensure_ascii=False, indent=2))
    except Exception as e:
        typer.echo(f"Failed to list tables for base '{base_id}': {e}")
        raise typer.Exit(code=1)


@airtable.command(name="ingest-airtable-rules")
def ingest_airtable_rules(
    base_id: Optional[str] = typer.Option(
        None, "--base-id", help="Airtable Base ID; defaults to AIRTABLE_BASE_ID"
    ),
    table: str = typer.Option(
        "MTG_Rules_Glossary", "--table", help="Rules table name (default: MTG_Rules_Glossary)"
    ),
    view: Optional[str] = typer.Option(None, "--view", help="Optional Airtable view name"),
    fields: Optional[str] = typer.Option(
        None, "--fields", help="Comma-separated fields to fetch (e.g., Title,Text,Section,Tags)"
    ),
    text_field: str = typer.Option(
        "Text", "--text-field", help="Field containing the rule text to ingest"
    ),
    index_name: str = typer.Option(
        "rules", "--index-name", help="Vectorstore sub-index name for rules"
    ),
    output: Optional[str] = typer.Option(
        None, "--output", help="Output CSV path; defaults to data/airtable_rules.csv"
    ),
    chunk_size: Optional[int] = typer.Option(
        None, "--chunk-size", help="Override chunk size for rules"
    ),
    chunk_overlap: Optional[int] = typer.Option(
        None, "--chunk-overlap", help="Override chunk overlap for rules"
    ),
    changed_only: bool = typer.Option(False, "--changed-only", help="Skip unchanged files on re-ingest"),
):
    """Fetch rules from Airtable and ingest into a dedicated `rules` index."""
    import os

    settings = get_settings()
    if not base_id:
        base_id = os.environ.get("AIRTABLE_BASE_ID")
    if not base_id:
        typer.echo(MISSING_BASE_ID_MSG)
        raise typer.Exit(code=1)
    field_list = [f.strip() for f in (fields.split(",") if fields else []) if f.strip()]
    try:
        client = _src_airtable.AirtableClient() if _src_airtable else None
        if client:
            resp = client.list_records(
                base_id=base_id,
                table_name=table,
                page_size=100,
                fields=field_list or None,
            )
        else:
            resp = _fallback_list_records(api_key=os.environ.get("AIRTABLE_API_KEY", ""), base_id=base_id, table=table, page_size=100, fields=field_list or None)
        recs = [r.get("fields", {}) for r in resp.get("records", [])]
    except Exception as e:
        typer.echo(f"Failed to fetch Airtable records: {e}")
        raise typer.Exit(code=1) from e
    for r in recs:
        try:
            if "section" in r and "Section" not in r:
                r["Section"] = r.get("section")
            if "header" in r and "Title" not in r:
                r["Title"] = r.get("header")
            if "keywords" in r and "Tags" not in r:
                kw: Any = r.get("keywords")
                if isinstance(kw, list):
                    kw_list_any: list[Any] = kw  # type: ignore[assignment]
                    r["Tags"] = ", ".join([str(x).strip() for x in kw_list_any if str(x).strip()])
                elif isinstance(kw, str):
                    r["Tags"] = kw
        except Exception:
            pass
    out_path = output or str(Path(settings.data_dir) / "airtable_rules.csv")
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    count = write_csv(
        recs, out_path, preferred_order=["Title", text_field, "Section", "Tags", "_airtable_id"]
    )
    typer.echo(f"Wrote {count} rows to {out_path} from Airtable table '{table}'.")
    files, chunks = ingest_fn(
        source=out_path,
        csv_column=text_field,
        index_name=index_name,
        changed_only=changed_only,
        use_scryfall=False,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )
    typer.echo(f"Ingested {files} files into {chunks} chunks (index: {index_name}).")


@airtable.command(name="rules-preset")
def rules_preset(
    base_id: Optional[str] = typer.Option(None, "--base-id", help="Airtable Base ID; defaults to AIRTABLE_BASE_ID"),
    index_name: str = typer.Option("rules", "--index-name", help="Vectorstore sub-index name for rules"),
    output: Optional[str] = typer.Option(None, "--output", help="Output CSV path; defaults to data/airtable_rules.csv"),
    chunk_size: Optional[int] = typer.Option(None, "--chunk-size", help="Override chunk size for rules"),
    chunk_overlap: Optional[int] = typer.Option(None, "--chunk-overlap", help="Override chunk overlap for rules"),
    changed_only: bool = typer.Option(False, "--changed-only", help="Skip unchanged files on re-ingest"),
):
    """Ingest MTG_Rules_Glossary using preset fields and text column."""
    import os
    settings = get_settings()
    if not base_id:
        base_id = os.environ.get("AIRTABLE_BASE_ID")
    if not base_id:
        typer.echo(MISSING_BASE_ID_MSG)
        raise typer.Exit(code=1)
    table = "MTG_Rules_Glossary"
    field_list = ["rule_id", "section", "header", "rule_text"]
    try:
        client = _src_airtable.AirtableClient() if _src_airtable else None
        if client:
            resp = client.list_records(
                base_id=base_id,
                table_name=table,
                page_size=100,
                fields=field_list,
            )
        else:
            resp = _fallback_list_records(api_key=os.environ.get("AIRTABLE_API_KEY", ""), base_id=base_id, table=table, page_size=100, fields=field_list)
        recs = [r.get("fields", {}) for r in resp.get("records", [])]
    except Exception as e:
        typer.echo(f"Failed to fetch Airtable records: {e}")
        raise typer.Exit(code=1) from e
    # Map glossary fields to CSV layout used by ingest
    normalized: list[dict[str, Any]] = []
    for r in recs:
        out = {
            "Title": r.get("header"),
            "Section": r.get("section"),
            "Tags": ", ".join(r.get("keywords", [])) if isinstance(r.get("keywords"), list) else r.get("keywords"),
            "_airtable_id": r.get("_airtable_id"),
            "rule_text": r.get("rule_text"),
        }
        normalized.append(out)
    out_path = output or str(Path(settings.data_dir) / "airtable_rules.csv")
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    count = write_csv(normalized, out_path, preferred_order=["Title", "rule_text", "Section", "Tags", "_airtable_id"])
    typer.echo(f"Wrote {count} rows to {out_path} from Airtable table '{table}'.")
    files, chunks = ingest_fn(
        source=out_path,
        csv_column="rule_text",
        index_name=index_name,
        changed_only=changed_only,
        use_scryfall=False,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )
    typer.echo(f"Ingested {files} files into {chunks} chunks (index: {index_name}).")


@airtable.command(name="rule-books-preset")
def rule_books_preset(
    base_id: Optional[str] = typer.Option(None, "--base-id", help="Airtable Base ID; defaults to AIRTABLE_BASE_ID"),
    index_name: str = typer.Option("rule_books", "--index-name", help="Vectorstore sub-index name"),
    output: Optional[str] = typer.Option(None, "--output", help="Output CSV path; defaults to data/airtable_rule_books.csv"),
    chunk_size: Optional[int] = typer.Option(None, "--chunk-size", help="Override chunk size"),
    chunk_overlap: Optional[int] = typer.Option(None, "--chunk-overlap", help="Override chunk overlap"),
    changed_only: bool = typer.Option(False, "--changed-only", help="Skip unchanged files on re-ingest"),
):
    """Ingest Rule Books using AI-extracted `Rule Description` as text."""
    import os
    settings = get_settings()
    if not base_id:
        base_id = os.environ.get("AIRTABLE_BASE_ID")
    if not base_id:
        typer.echo(MISSING_BASE_ID_MSG)
        raise typer.Exit(code=1)
    table = "Rule Books"
    field_list = ["Title", "Rule Description", "Definitions"]
    try:
        client = _src_airtable.AirtableClient() if _src_airtable else None
        if client:
            resp = client.list_records(
                base_id=base_id,
                table_name=table,
                page_size=100,
                fields=field_list,
            )
        else:
            resp = _fallback_list_records(api_key=os.environ.get("AIRTABLE_API_KEY", ""), base_id=base_id, table=table, page_size=100, fields=field_list)
        recs = [r.get("fields", {}) for r in resp.get("records", [])]
    except Exception as e:
        typer.echo(f"Failed to fetch Airtable records: {e}")
        raise typer.Exit(code=1) from e
    normalized: list[dict[str, Any]] = []
    for r in recs:
        defs = r.get("Definitions")
        if isinstance(defs, list):
            defs_val = ", ".join([str(x).strip() for x in defs if str(x).strip()])
        else:
            defs_val = defs
        out = {
            "Title": r.get("Title"),
            "rule_text": r.get("Rule Description"),
            "Section": None,
            "Tags": defs_val,
            "_airtable_id": r.get("_airtable_id"),
        }
        normalized.append(out)
    out_path = output or str(Path(settings.data_dir) / "airtable_rule_books.csv")
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    count = write_csv(normalized, out_path, preferred_order=["Title", "rule_text", "Section", "Tags", "_airtable_id"])
    typer.echo(f"Wrote {count} rows to {out_path} from Airtable table '{table}'.")
    files, chunks = ingest_fn(
        source=out_path,
        csv_column="rule_text",
        index_name=index_name,
        changed_only=changed_only,
        use_scryfall=False,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )
    typer.echo(f"Ingested {files} files into {chunks} chunks (index: {index_name}).")


@airtable.command(name="library-preset")
def library_preset(
    base_id: Optional[str] = typer.Option(None, "--base-id", help="Airtable Base ID; defaults to AIRTABLE_BASE_ID"),
    index_name: str = typer.Option("library", "--index-name", help="Vectorstore sub-index name"),
    output: Optional[str] = typer.Option(None, "--output", help="Output CSV path; defaults to data/airtable_library.csv"),
    chunk_size: Optional[int] = typer.Option(None, "--chunk-size", help="Override chunk size"),
    chunk_overlap: Optional[int] = typer.Option(None, "--chunk-overlap", help="Override chunk overlap"),
    changed_only: bool = typer.Option(False, "--changed-only", help="Skip unchanged files on re-ingest"),
):
    """Ingest Library using canonical fields and optional Scryfall enrichment."""
    import os
    settings = get_settings()
    if not base_id:
        base_id = os.environ.get("AIRTABLE_BASE_ID")
    if not base_id:
        typer.echo(MISSING_BASE_ID_MSG)
        raise typer.Exit(code=1)
    table = "Library"
    field_list = ["Name", "Types", "Scryfall ID"]
    try:
        client = _src_airtable.AirtableClient() if _src_airtable else None
        if client:
            resp = client.list_records(
                base_id=base_id,
                table_name=table,
                page_size=100,
                fields=field_list,
            )
        else:
            resp = _fallback_list_records(api_key=os.environ.get("AIRTABLE_API_KEY", ""), base_id=base_id, table=table, page_size=100, fields=field_list)
        recs = [r.get("fields", {}) for r in resp.get("records", [])]
    except Exception as e:
        typer.echo(f"Failed to fetch Airtable records: {e}")
        raise typer.Exit(code=1) from e
    normalized: list[dict[str, Any]] = []
    for r in recs:
        types = r.get("Types") or ""
        tags = ", ".join([t.strip() for t in str(types).split(",") if t.strip()]) if types else None
        text = str(types).strip()
        out = {
            "Title": r.get("Name"),
            "Text": text,
            "Tags": tags,
            "Scryfall ID": r.get("Scryfall ID"),
            "_airtable_id": r.get("_airtable_id"),
        }
        normalized.append(out)
    out_path = output or str(Path(settings.data_dir) / "airtable_library.csv")
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    count = write_csv(normalized, out_path, preferred_order=["Title", "Text", "Tags", "Scryfall ID", "_airtable_id"])
    typer.echo(f"Wrote {count} rows to {out_path} from Airtable table '{table}'.")
    files, chunks = ingest_fn(
        source=out_path,
        csv_column="Text",
        index_name=index_name,
        changed_only=changed_only,
        use_scryfall=True,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )
    typer.echo(f"Ingested {files} files into {chunks} chunks (index: {index_name}).")


# ---- New generic helpers using src schema ----

@airtable.command(name="validate-records")
def validate_records(
    table: str = typer.Option(..., "--table", help="Table name to validate against"),
    input_json: str = typer.Option(..., "--input-json", help="Path to JSON list of records"),
    strict: bool = typer.Option(True, "--strict", help="Flag extra fields as errors"),
):
    """Validate records' fields against table schema, printing missing/extra keys."""
    if not _src_schema:
        typer.echo("Schema integrations unavailable.")
        raise typer.Exit(code=1)
    data = json.loads(Path(input_json).read_text(encoding="utf-8"))
    allowed = _src_schema.allowed_fields_for(table)
    required = _src_schema.required_fields_for(table)
    errs = []
    for idx, rec in enumerate(data):
        ok_req = required.issubset(set(rec.keys()))
        extras = set(rec.keys()) - allowed if strict else set()
        if (not ok_req) or (extras):
            errs.append({
                "index": idx,
                "missing_required": sorted(list(required - set(rec.keys()))),
                "extra": sorted(list(extras)),
            })
    typer.echo(json.dumps({"count": len(data), "errors": errs}, ensure_ascii=False, indent=2))


@airtable.command(name="create-records")
def create_records_cmd(
    base_id: str = typer.Option(..., "--base-id", help="Airtable Base ID"),
    table: str = typer.Option(..., "--table", help="Table name"),
    input_json: str = typer.Option(..., "--input-json", help="Path to JSON list of records"),
    typecast: bool = typer.Option(False, "--typecast", help="Enable Airtable typecasting"),
):
    """Create records safely with sanitization and validation."""
    if not (_src_airtable and _src_schema):
        typer.echo("Airtable integrations unavailable.")
        raise typer.Exit(code=1)
    client = _src_airtable.AirtableClient()
    rows = json.loads(Path(input_json).read_text(encoding="utf-8"))
    allowed = _src_schema.allowed_fields_for(table)
    normalized = [_src_schema.normalize_record(table, r) for r in rows]
    # Filter keys to allowed set
    filtered = [{k: v for k, v in r.items() if k in allowed} for r in normalized]
    resp = client.create_records(base_id=base_id, table_name=table, records=filtered, typecast=typecast)
    typer.echo(json.dumps(resp, ensure_ascii=False, indent=2))


@airtable.command(name="update-records")
def update_records_cmd(
    base_id: str = typer.Option(..., "--base-id", help="Airtable Base ID"),
    table: str = typer.Option(..., "--table", help="Table name"),
    input_json: str = typer.Option(..., "--input-json", help="Path to JSON list of {id, fields}"),
    typecast: bool = typer.Option(False, "--typecast", help="Enable Airtable typecasting"),
):
    """Update records safely with sanitization and validation."""
    if not (_src_airtable and _src_schema):
        typer.echo("Airtable integrations unavailable.")
        raise typer.Exit(code=1)
    client = _src_airtable.AirtableClient()
    items = json.loads(Path(input_json).read_text(encoding="utf-8"))
    allowed = _src_schema.allowed_fields_for(table)
    updates = []
    for item in items:
        rec_id = str(item.get("id"))
        fields = dict(item.get("fields") or {})
        norm = _src_schema.normalize_record(table, fields)
        filt = {k: v for k, v in norm.items() if k in allowed}
        updates.append((rec_id, filt))
    resp = client.update_records(base_id=base_id, table_name=table, updates=updates, typecast=typecast)
    typer.echo(json.dumps(resp, ensure_ascii=False, indent=2))


@airtable.command(name="delete-records")
def delete_records_cmd(
    base_id: str = typer.Option(..., "--base-id", help="Airtable Base ID"),
    table: str = typer.Option(..., "--table", help="Table name"),
    input_json: str = typer.Option(..., "--input-json", help="Path to JSON list of record ids"),
):
    """Delete records safely using Airtable API, with backoff and proper URL encoding."""
    ids = json.loads(Path(input_json).read_text(encoding="utf-8"))
    if not isinstance(ids, list) or not all(isinstance(x, str) for x in ids):
        typer.echo("Input must be a JSON array of record id strings.")
        raise typer.Exit(code=1)
    api_key = None
    try:
        import os
        api_key = os.environ.get("AIRTABLE_API_KEY")
    except Exception:
        api_key = None
    if _src_airtable and hasattr(_src_airtable, "AirtableClient"):
        client = _src_airtable.AirtableClient()
        resp = client.delete_records(base_id=base_id, table_name=table, record_ids=ids)
        typer.echo(json.dumps(resp, ensure_ascii=False, indent=2))
    else:
        if not api_key:
            typer.echo("AIRTABLE_API_KEY missing; set it in .env or the environment.")
            raise typer.Exit(code=1)
        resp = _fallback_delete_records(api_key=api_key, base_id=base_id, table=table, record_ids=ids)
        typer.echo(json.dumps(resp, ensure_ascii=False, indent=2))
