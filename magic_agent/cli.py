import csv
import json
from collections.abc import Mapping
from pathlib import Path
from typing import Annotated, Any, cast

import typer
from typing import Annotated

from .agent import ask_agent, call_chat_tool, list_chat_tools, route_chat_intent
from .airtable import fetch_airtable_records, list_bases, list_tables, write_csv
from .app_logging import get_logger
from .config import get_settings
from .deck_builder import build_suggestions, select_owned_cards, summarize_deck
from .errors import MISSING_BASE_ID_MSG, NO_NARROWED_CONTEXT_MSG, NO_RULES_CONTEXT_MSG
from .ingest import ingest as ingest_fn
from .rag import generate_answer
from .store import get_backend, reset_store
from .synergy import CANONICAL_TAGS, extract_signals, normalize_tags
from .utils import fetch_scryfall_card, search_scryfall, suggest_synergy_tags

logger = get_logger("magic_agent.cli")

app = typer.Typer(help="Magic Library RAG Agent CLI")


@app.command(name="set-api-key")
def set_api_key(
    openai_api_key: Annotated[
        str | None,
        typer.Option(
            None,
            "--openai-api-key",
            prompt=True,
            hide_input=True,
            help="OpenAI API key to store in .env",
        ),
    ] = None,
    openai_base_url: Annotated[
        str | None,
        typer.Option(None, "--openai-base-url", help="Optional custom OpenAI base URL"),
    ] = None,
    llm_model: Annotated[
        str | None,
        typer.Option(None, "--llm-model", help="Optional default LLM model (e.g., 'gpt-4o-mini')"),
    ] = None,
    airtable_api_key: Annotated[
        str | None,
        typer.Option(
            None,
            "--airtable-api-key",
            help="Airtable Personal Access Token (AIRTABLE_API_KEY)",
        ),
    ] = None,
    airtable_base_id: Annotated[
        str | None,
        typer.Option(
            None, "--airtable-base-id", help="Default Airtable Base ID (AIRTABLE_BASE_ID)"
        ),
    ] = None,
):
    """Write API key and optional settings into workspace .env."""
    root = Path(__file__).resolve().parent.parent
    env_path = root / ".env"
    lines: list[str] = []
    if env_path.exists():
        try:
            with open(env_path, encoding="utf-8") as fh:
                lines = fh.read().splitlines()
        except Exception:
            lines = []

    def set_line(key: str, value: str | None):
        nonlocal lines
        if value is None:
            return
        found = False
        for i, ln in enumerate(lines):
            if ln.startswith(f"{key}="):
                lines[i] = f"{key}={value}"
                found = True
                break
        if not found:
            lines.append(f"{key}={value}")

    set_line("OPENAI_API_KEY", openai_api_key)
    set_line("OPENAI_BASE_URL", openai_base_url)
    set_line("LLM_MODEL", llm_model)
    set_line("AIRTABLE_API_KEY", airtable_api_key)
    set_line("AIRTABLE_BASE_ID", airtable_base_id)
    # Write the .env file
    try:
        with open(env_path, "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + ("\n" if lines else ""))
        typer.echo(f"Wrote settings to {env_path}")
    except Exception as e:
        typer.echo(f"Failed to write .env: {e}")
        raise typer.Exit(code=1) from e


@app.command(name="airtable-check")
def airtable_check(
    base_id: Annotated[
        str | None,
        typer.Option(
            None,
            "--base-id",
            help="Airtable Base ID; defaults to AIRTABLE_BASE_ID in environment",
        ),
    ] = None,
    table: Annotated[
        str | None,
        typer.Option(
            None,
            "--table",
            help="Optional table name to test by fetching a single record (e.g., 'Rules')",
        ),
    ] = None,
    view: Annotated[
        str | None,
        typer.Option(None, "--view", help="Optional Airtable view name to use when fetching"),
    ] = None,
    fields: Annotated[
        str | None,
        typer.Option(
            None,
            "--fields",
            help="Optional comma-separated list of fields to request (e.g., Title,Text)",
        ),
    ] = None,
):
    """Verify Airtable privileges: list accessible bases and tables; optionally fetch 1 record.

    - Uses AIRTABLE_API_KEY from environment.
    - If base_id is omitted, uses AIRTABLE_BASE_ID from environment.
    - When a table name is provided, fetches up to one record to confirm read access.
    """
    import os

    api_key = os.environ.get("AIRTABLE_API_KEY")
    if not api_key:
        typer.echo("AIRTABLE_API_KEY missing in environment; set it via set_api_key or .env.")
        raise typer.Exit(code=1)
    # List bases
    try:
        logger.debug("Listing Airtable bases...")
        bases = list_bases()
        typer.echo(json.dumps({"bases": bases}, ensure_ascii=False, indent=2))
    except Exception as e:
        typer.echo(f"Failed to list bases: {e}")
        raise typer.Exit(code=1) from e
    # Resolve base id
    if not base_id:
        base_id = os.environ.get("AIRTABLE_BASE_ID")
    if not base_id:
        typer.echo(MISSING_BASE_ID_MSG)
        raise typer.Exit(code=1)
    # List tables for base
    try:
        logger.debug(f"Listing tables for base {base_id}...")
        tables = list_tables(base_id)
        typer.echo(json.dumps({"base_id": base_id, "tables": tables}, ensure_ascii=False, indent=2))
    except Exception as e:
        typer.echo(f"Failed to list tables for base {base_id}: {e}")
        raise typer.Exit(code=1) from e
    # Optionally fetch a sample record
    if table:
        try:
            field_list = [f.strip() for f in (fields.split(",") if fields else []) if f.strip()]
            logger.debug(f"Fetching sample record from table '{table}'...")
            recs = fetch_airtable_records(
                base_id=base_id,
                table_name=table,
                view=view,
                fields=field_list or None,
                page_size=1,
            )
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


@app.command(name="ingest-airtable-rules")
def ingest_airtable_rules(
    base_id: Annotated[
        str | None,
        typer.Option(None, "--base-id", help="Airtable Base ID; defaults to AIRTABLE_BASE_ID"),
    ] = None,
    table: Annotated[
        str,
        typer.Option(
            "MTG_Rules_Glossary",
            "--table",
            help="Rules table name (default: MTG_Rules_Glossary)",
        ),
    ] = "MTG_Rules_Glossary",
    view: Annotated[
        str | None,
        typer.Option(None, "--view", help="Optional Airtable view name"),
    ] = None,
    fields: Annotated[
        str | None,
        typer.Option(
            None,
            "--fields",
            help="Comma-separated fields to fetch (e.g., Title,Text,Section,Tags)",
        ),
    ] = None,
    text_field: Annotated[
        str,
        typer.Option("Text", "--text-field", help="Field containing the rule text to ingest"),
    ] = "Text",
    index_name: Annotated[
        str,
        typer.Option("rules", "--index-name", help="Vectorstore sub-index name for rules"),
    ] = "rules",
    output: Annotated[
        str | None,
        typer.Option(None, "--output", help="Output CSV path; defaults to data/airtable_rules.csv"),
    ] = None,
    chunk_size: Annotated[
        int | None,
        typer.Option(None, "--chunk-size", help="Override chunk size for rules"),
    ] = None,
    chunk_overlap: Annotated[
        int | None,
        typer.Option(None, "--chunk-overlap", help="Override chunk overlap for rules"),
    ] = None,
):
    """Fetch rules from Airtable and ingest into a dedicated `rules` index.

    - Writes a CSV cache and ingests the selected text field.
    - Include metadata columns in the CSV for later filtering.
    """
    import os

    settings = get_settings()
    if not base_id:
        base_id = os.environ.get("AIRTABLE_BASE_ID")
    if not base_id:
        typer.echo(MISSING_BASE_ID_MSG)
        raise typer.Exit(code=1)
    # Fetch records
    field_list = [f.strip() for f in (fields.split(",") if fields else []) if f.strip()]
    try:
        recs = fetch_airtable_records(
            base_id=base_id,
            table_name=table,
            view=view,
            fields=field_list or None,
            page_size=100,
        )
    except Exception as e:
        typer.echo(f"Failed to fetch Airtable records: {e}")
        raise typer.Exit(code=1) from e
    # Map common glossary fields into standardized columns
    for r in recs:
        try:
            # Promote lower-case to standardized names if present
            if "section" in r and "Section" not in r:
                r["Section"] = r.get("section")
            if "header" in r and "Title" not in r:
                r["Title"] = r.get("header")
            # Convert keywords (array or string) into Tags (comma-separated)
            if "keywords" in r and "Tags" not in r:
                kw: Any = r.get("keywords")
                if isinstance(kw, list):
                    kw_list_any: list[Any] = cast(list[Any], kw)
                    r["Tags"] = ", ".join([str(x).strip() for x in kw_list_any if str(x).strip()])
                elif isinstance(kw, str):
                    # assume comma-separated already
                    r["Tags"] = kw
        except Exception:
            pass
    # Ensure output path
    out_path = output or str(Path(settings.data_dir) / "airtable_rules.csv")
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    # Write CSV cache (preserve all fetched fields)
    count = write_csv(
        recs, out_path, preferred_order=["Title", text_field, "Section", "Tags", "_airtable_id"]
    )
    typer.echo(f"Wrote {count} rows to {out_path} from Airtable table '{table}'.")
    # Ingest the selected text field into the vectorstore
    files, chunks = ingest_fn(
        source=out_path,
        csv_column=text_field,
        index_name=index_name,
        changed_only=False,
        use_scryfall=False,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )
    typer.echo(f"Ingested {files} files into {chunks} chunks (index: {index_name}).")


@app.command(name="rules-ingest")
def rules_ingest(
    path: Annotated[
        str | None,
        typer.Option(
            None, "--path", help="Local plaintext rules path (e.g., comprehensive_rules.txt)"
        ),
    ] = None,
    url: Annotated[
        str | None,
        typer.Option(
            None, "--url", help="Direct plaintext rules URL (.txt) to download and ingest"
        ),
    ] = None,
    index_name: Annotated[
        str,
        typer.Option("rules", "--index-name", help="Vectorstore sub-index name for rules"),
    ] = "rules",
    chunk_size: Annotated[
        int | None,
        typer.Option(None, "--chunk-size", help="Override chunk size for rules"),
    ] = None,
    chunk_overlap: Annotated[
        int | None,
        typer.Option(None, "--chunk-overlap", help="Override chunk overlap for rules"),
    ] = None,
):
    """Ingest comprehensive rules from a local path or direct URL into the `rules` index.

    - If `--url` is provided, downloads to data/comprehensive_rules.txt.
    - If `--path` is provided, ingests that file.
    """
    settings = get_settings()
    target_path: str | None = None
    try:
        if url:
            from pathlib import Path as _Path

            import requests

            dest = _Path(settings.data_dir) / "comprehensive_rules.txt"
            dest.parent.mkdir(parents=True, exist_ok=True)
            resp = requests.get(url, timeout=30)
            if resp.status_code != 200:
                raise typer.Exit(code=1)
            dest.write_text(resp.text, encoding="utf-8")
            target_path = str(dest)
            typer.echo(f"Downloaded rules to {target_path}")
        elif path:
            target_path = path
        else:
            typer.echo("Provide either --url or --path for rules ingestion.")
            raise typer.Exit(code=1)
        files, chunks = ingest_fn(
            source=target_path,
            index_name=index_name,
            changed_only=False,
            use_scryfall=False,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
        )
        typer.echo(f"Ingested {files} files into {chunks} chunks (index: {index_name}).")
    except Exception as e:
        typer.echo(f"Rules ingestion failed: {e}")
        raise typer.Exit(code=1) from e


@app.command(name="rules-convert-pdf")
def rules_convert_pdf(
    pdf_path: Annotated[
        str,
        typer.Argument(..., help="Local path to rules PDF (e.g., comprehensive_rules.pdf)"),
    ],
    index_name: Annotated[
        str,
        typer.Option("rules", "--index-name", help="Vectorstore sub-index name for rules"),
    ] = "rules",
    chunk_size: Annotated[
        int | None,
        typer.Option(None, "--chunk-size", help="Override chunk size for rules"),
    ] = None,
    chunk_overlap: Annotated[
        int | None,
        typer.Option(None, "--chunk-overlap", help="Override chunk overlap for rules"),
    ] = None,
):
    """Convert rules PDF to text and ingest into the `rules` index (requires pdfminer.six)."""
    settings = get_settings()
    try:
        from pathlib import Path as _Path

        from pdfminer.high_level import extract_text  # pdfminer.six

        dest = _Path(settings.data_dir) / "comprehensive_rules.txt"
        dest.parent.mkdir(parents=True, exist_ok=True)
        text = extract_text(pdf_path)
        dest.write_text(text, encoding="utf-8")
        typer.echo(f"Converted PDF to text at {dest}")
        files, chunks = ingest_fn(
            source=str(dest),
            index_name=index_name,
            changed_only=False,
            use_scryfall=False,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
        )
        typer.echo(f"Ingested {files} files into {chunks} chunks (index: {index_name}).")
    except Exception as e:
        typer.echo(f"PDF conversion or ingestion failed: {e}")
        raise typer.Exit(code=1) from e


@app.command(name="check-commander-card")
def check_commander_card(
    commander_name: Annotated[
        str | None,
        typer.Option(None, "--commander-name", help="Commander card name"),
    ] = None,
    commander_id: Annotated[
        str | None,
        typer.Option(None, "--commander-id", help="Commander Scryfall ID (UUID)"),
    ] = None,
    card_name: Annotated[
        str | None,
        typer.Option(None, "--card-name", help="Card name to check"),
    ] = None,
    card_id: Annotated[
        str | None,
        typer.Option(None, "--card-id", help="Card Scryfall ID (UUID) to check"),
    ] = None,
    rules_index: Annotated[
        str,
        typer.Option("rules", "--rules-index", help="Rules index name for context retrieval"),
    ] = "rules",
    max_rules: Annotated[
        int,
        typer.Option(4, "--max-rules", help="How many rule chunks to cite"),
    ] = 4,
):
    """Check Commander legality of a card against a commander by color identity and cite rules.

    Prints a structured response: Verdict, Reason (rule), What to check, Fix options, and rule citations.
    """
    # Fetch commander and card
    if not commander_name and not commander_id:
        typer.echo("Provide --commander-name or --commander-id.")
        raise typer.Exit(code=1)
    if not card_name and not card_id:
        typer.echo("Provide --card-name or --card-id.")
        raise typer.Exit(code=1)
    cmd = fetch_scryfall_card(scryfall_id=commander_id, name=commander_name)
    if not cmd:
        typer.echo("Commander not found on Scryfall.")
        raise typer.Exit(code=1)
    crd = fetch_scryfall_card(scryfall_id=card_id, name=card_name)
    if not crd:
        typer.echo("Card not found on Scryfall.")
        raise typer.Exit(code=1)

    def ci_letters(obj: Any | None) -> str:
        if not obj or not isinstance(obj, dict):
            return ""
        d: dict[str, Any] = cast(dict[str, Any], obj)
        val: Any = d.get("color_identity")
        val_list: list[Any] = cast(list[Any], val) if isinstance(val, list) else []
        arr: list[str] = [str(x) for x in val_list]
        try:
            return "".join([x for x in arr if x in {"W", "U", "B", "R", "G"}])
        except Exception:
            return ""

    cmd_ci = ci_letters(cmd)
    crd_ci = ci_letters(crd)
    # Determine legality by color identity subset
    legal = True
    for c in crd_ci:
        if c not in cmd_ci:
            legal = False
            break
    # Retrieve rules context: focus on commander/color identity/deck construction
    from .rag import retrieve

    query = "commander color identity deck construction mana symbols color indicator characteristic-defining abilities"
    docs = retrieve(
        query,
        top_k=max_rules,
        index_name=rules_index,
        colors=None,
        keywords=["commander", "color identity", "deck construction"],
        alpha=0.5,
        phrase_terms=[
            "color identity",
            "deck construction",
            "mana symbols",
            "color indicator",
            "characteristic-defining abilities",
        ],
        require_any_tags=["commander", "color identity", "deck construction"],
    )
    # Build citations
    citations: list[str] = []
    for d in docs[:max_rules]:
        m: dict[str, Any] = d.get("metadata", {}) or {}
        rid = m.get("rule_id") or m.get("Rule ID") or ""
        sec = m.get("section") or m.get("Section") or ""
        hdr = m.get("header") or m.get("Title") or ""
        title = hdr or sec
        if rid or title:
            citations.append(" - " + ", ".join([x for x in [rid, title] if x]))
    # Structured output
    verdict = "Legal in this Commander deck." if legal else "Not legal in this Commander deck."
    reason = (
        f"Your commander's color identity is {cmd_ci or 'unknown'}, but the card's color identity is {crd_ci or 'unknown'}. "
        "Commander rules require every card's color identity to be contained within the commander's color identity (see citations)."
    )
    checks = "Check the card for: mana symbols in mana cost and rules text; any color indicator; characteristic-defining abilities that set color."
    fixes = "Fix options: choose a commander whose color identity includes the card's colors, or replace the card with one that fits the commander's color identity."
    typer.echo(verdict)
    typer.echo("")
    typer.echo("Reason (rule):")
    typer.echo(reason)
    typer.echo("")
    typer.echo("What to check on the card:")
    typer.echo(checks)
    typer.echo("")
    typer.echo("What to do instead:")
    typer.echo(fixes)
    if citations:
        typer.echo("\nCitations:")
        for c in citations:
            typer.echo(c)
    else:
        # Fallback general citations for Commander color identity rules
        typer.echo("\nCitations:")
        typer.echo(" - 903.4, Commander - Color identity")
        typer.echo(" - 903.5, Commander - Deck construction")


@app.command(name="lookup-rule")
def lookup_rule(
    rule_id: Annotated[str, typer.Argument(..., help="Rule number to look up (e.g., 903.4)")],
    rules_index: Annotated[
        str, typer.Option("rules", "--rules-index", help="Rules index name")
    ] = "rules",
    top_k: Annotated[int, typer.Option(3, "--top-k", help="Max chunks to return")] = 3,
):
    """Lookup a rule by number and print matching chunks with metadata.

    Uses keyword + phrase matching over metadata and text.
    """
    from .rag import retrieve

    docs = retrieve(
        query=rule_id,
        top_k=top_k,
        index_name=rules_index,
        keywords=[rule_id],
        alpha=0.2,
        phrase_terms=[rule_id],
    )
    if not docs:
        typer.echo("No matching rule chunks found.")
        raise typer.Exit(code=1)
    for d in docs:
        m: dict[str, Any] = d.get("metadata", {}) or {}
        rid = m.get("rule_id") or m.get("Rule ID") or ""
        sec = m.get("section") or m.get("Section") or ""
        hdr = m.get("header") or m.get("Title") or ""
        header = " | ".join(
            [
                x
                for x in [
                    f"Rule: {rid}" if rid else "",
                    f"Section: {sec}" if sec else "",
                    f"Header: {hdr}" if hdr else "",
                ]
                if x
            ]
        )
        if header:
            typer.echo(header)
        typer.echo(d.get("text", ""))
        typer.echo("---")


@app.command(name="scryfall-lookup")
def scryfall_lookup(
    scryfall_id: Annotated[
        str | None, typer.Option(None, "--scryfall-id", help="Scryfall UUID (preferred)")
    ] = None,
    name: Annotated[
        str | None, typer.Option(None, "--name", help="Exact card name if ID not available")
    ] = None,
):
    """Fetch card details from Scryfall and print key fields."""
    card = fetch_scryfall_card(scryfall_id=scryfall_id, name=name)
    if not card:
        typer.echo("Card not found.")
        raise typer.Exit(code=1)
    # Prefer human-facing web URL when available; include API URI for reference
    out = {
        "id": card.get("id"),
        "name": card.get("name"),
        "type_line": card.get("type_line"),
        "oracle_text": card.get("oracle_text"),
        "set": card.get("set"),
        "collector_number": card.get("collector_number"),
        "rarity": card.get("rarity"),
        "scryfall_uri": card.get("scryfall_uri"),
        "api_uri": card.get("uri"),
    }
    typer.echo(json.dumps(out, ensure_ascii=False, indent=2))


@app.command(name="check-model")
def check_model(
    try_chat: Annotated[
        bool,
        typer.Option(True, "--try-chat", help="Test chat completion with configured LLM model"),
    ] = True,
    try_embedding: Annotated[
        bool,
        typer.Option(
            True,
            "--try-embedding",
            help="Test embedding backend (OpenAI or Sentence-Transformers)",
        ),
    ] = True,
):
    """Sanity-check provider configuration: verifies chat model and embeddings.

    - Chat check uses the configured `LLM_MODEL` and reports friendly errors.
    - Embedding check initializes the embedding backend and encodes a tiny input.
    """
    settings = get_settings()

    # Chat model check
    if try_chat:
        if not settings.openai_api_key and not settings.openai_base_url:
            typer.echo(
                "No OPENAI_API_KEY or OPENAI_BASE_URL set; skipping chat model check (set .env first)."
            )
        else:
            try:
                from openai import OpenAI

                client = (
                    OpenAI(base_url=settings.openai_base_url, api_key=settings.openai_api_key)
                    if settings.openai_api_key or settings.openai_base_url
                    else OpenAI()
                )
                messages = [
                    {"role": "system", "content": "You are a brief assistant."},
                    {"role": "user", "content": "Ping"},
                ]
                # Some providers/models only support default temperature; omit explicit value
                completion = client.chat.completions.create(
                    model=settings.llm_model, messages=cast(Any, messages)
                )
                ok = bool(getattr(completion, "choices", None))
                if ok:
                    typer.echo(f"Chat model OK: {settings.llm_model}")
                else:
                    typer.echo("Chat returned no choices; model may be unavailable.")
                    raise typer.Exit(code=1)
            except Exception as e:
                typer.echo(f"Chat model check failed: {e}")
                raise typer.Exit(code=1) from e

    # Embedding backend check
    if try_embedding:
        try:
            backend = get_backend()
            emb = backend.embed_texts(["Ping"])
            shape = getattr(emb, "shape", None)
            if not shape or len(shape) != 2 or shape[0] < 1:
                typer.echo(f"Unexpected embedding shape: {shape}")
                raise typer.Exit(code=1)
            typer.echo("Embedding backend OK")
        except Exception as e:
            typer.echo(f"Embedding check failed: {e}")
            raise typer.Exit(code=1) from e

    typer.echo("Model checks passed.")


@app.command(name="chat")
def chat(
    index_name: Annotated[
        str | None,
        typer.Option(None, "--index-name", help="Sub-index to query (e.g., 'rules', 'synergy')"),
    ] = None,
    colors: Annotated[
        str | None,
        typer.Option(None, "--colors", help="Commander color identity filter (e.g., 'GU')"),
    ] = None,
    top_k: Annotated[
        int | None,
        typer.Option(None, "--top-k", help="Chunks to retrieve; defaults to settings TOP_K"),
    ] = None,
    alpha: Annotated[
        float,
        typer.Option(0.8, "--alpha", help="Hybrid weight: 1.0=vector-only, 0.0=keywords-only"),
    ] = 0.8,
    # Back-compat string + new list options
    keywords: Annotated[
        str | None,
        typer.Option(None, "--keywords", help="Comma-separated keyword boosts (hybrid)"),
    ] = None,
    keyword: Annotated[
        list[str] | None,
        typer.Option(None, "--keyword", help="Keyword boosts (repeat flag)"),
    ] = None,
    boost_terms: Annotated[
        str | None,
        typer.Option(
            None,
            "--boost-terms",
            help="Comma-separated phrase boost terms for oracle_text matches",
        ),
    ] = None,
    phrase: Annotated[
        list[str] | None,
        typer.Option(None, "--phrase", help="Phrase boost terms (repeat flag)"),
    ] = None,
    phrase_boost_weight: Annotated[
        float | None,
        typer.Option(None, "--phrase-boost-weight", help="Override additive phrase boost weight"),
    ] = None,
    require_sources: Annotated[
        str | None,
        typer.Option(
            None,
            "--require-sources",
            help="Comma-separated required source signals (e.g., causes_opponent_life_loss,gains_life)",
        ),
    ] = None,
    source: Annotated[
        list[str] | None,
        typer.Option(None, "--source", help="Required source signals (repeat flag)"),
    ] = None,
    require_payoffs: Annotated[
        str | None,
        typer.Option(
            None,
            "--require-payoffs",
            help="Comma-separated required payoff signals (e.g., life_loss_trigger,drain_engine)",
        ),
    ] = None,
    payoff: Annotated[
        list[str] | None,
        typer.Option(None, "--payoff", help="Required payoff signals (repeat flag)"),
    ] = None,
    signals_boost_weight: Annotated[
        float | None,
        typer.Option(
            None,
            "--signals-boost-weight",
            help="Additive boost when records match requested signals (0.0 disables)",
        ),
    ] = None,
    require_tags: Annotated[
        str | None,
        typer.Option(
            None,
            "--require-tags",
            help="Comma-separated required canonical tags (e.g., Drain,+1/+1 Counters)",
        ),
    ] = None,
    tag: Annotated[
        list[str] | None,
        typer.Option(None, "--tag", help="Required canonical tags (repeat flag)"),
    ] = None,
    tags_boost_weight: Annotated[
        float | None,
        typer.Option(
            None,
            "--tags-boost-weight",
            help="Additive boost when records match requested tags (0.0 disables)",
        ),
    ] = None,
    require_any_tags: Annotated[
        str | None,
        typer.Option(
            None,
            "--require-any-tags",
            help="Comma-separated OR tags (at least one required), e.g., Tokens,Card Draw",
        ),
    ] = None,
    any_tag: Annotated[
        list[str] | None,
        typer.Option(None, "--any-tag", help="OR tags (repeat flag)"),
    ] = None,
    any_tags_boost_weight: Annotated[
        float | None,
        typer.Option(
            None,
            "--any-tags-boost-weight",
            help="Additive boost when records match any of the OR tags",
        ),
    ] = None,
    once: Annotated[
        str | None,
        typer.Option(None, "--once", help="Optional single prompt (non-interactive)"),
    ] = None,
):
    """Interactive chat focused on deck-building, rules, and synergy.

    - Enter questions about commanders, color identity constraints, synergy ideas, or rules.
    - Use --once to run a single prompt non-interactively.
    """

    def _parse_csv_list(raw: str | None) -> list[str]:
        out: list[str] = []
        if raw:
            for t in [x.strip() for x in raw.split(",") if x.strip()]:
                out.append(t)
        return out

    kw_list = list(dict.fromkeys(_parse_csv_list(keywords) + (keyword or [])))
    bt_list = list(dict.fromkeys(_parse_csv_list(boost_terms) + (phrase or [])))
    history: list[dict[str, str]] = []

    def ask(q: str) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            ask_agent(
                q,
                top_k=top_k,
                index_name=index_name,
                colors=colors,
                keywords=kw_list,
                alpha=alpha,
                history=history,
                phrase_terms=bt_list,
                phrase_boost_weight=phrase_boost_weight,
                require_signals_sources=list(
                    dict.fromkeys(_parse_csv_list(require_sources) + (source or []))
                ),
                require_signals_payoffs=list(
                    dict.fromkeys(_parse_csv_list(require_payoffs) + (payoff or []))
                ),
                signals_boost_weight=signals_boost_weight,
                require_tags=[
                    t.strip().lower()
                    for t in list(dict.fromkeys(_parse_csv_list(require_tags) + (tag or [])))
                ],
                tags_boost_weight=tags_boost_weight,
                require_any_tags=[
                    t.strip().lower()
                    for t in list(
                        dict.fromkeys(_parse_csv_list(require_any_tags) + (any_tag or []))
                    )
                ],
                any_tags_boost_weight=any_tags_boost_weight,
            ),
        )

    if once:
        res = ask(once)
        typer.echo(res.get("answer", ""))
        return

    typer.echo("Magic Agent - Interactive Deck Chat. Type 'exit' to quit.")
    while True:
        try:
            q = typer.prompt("You")
        except Exception:
            break
        if not q:
            continue
        if q.strip().lower() in {"exit", "quit"}:
            break
        history.append({"role": "user", "content": q})
        res = ask(q)
        ans = res.get("answer", "")
        typer.echo(f"Agent: {ans}")
        history.append({"role": "assistant", "content": ans})


@app.command(name="ask")
def ask(
    prompt: Annotated[
        str,
        typer.Argument(..., help="Your question for the agent"),
    ],
    index_name: Annotated[
        str | None,
        typer.Option(None, "--index-name", help="Sub-index to query (e.g., 'rules', 'synergy')"),
    ] = None,
    colors: Annotated[
        str | None,
        typer.Option(None, "--colors", help="Commander color identity filter (e.g., 'GU')"),
    ] = None,
    top_k: Annotated[
        int | None,
        typer.Option(None, "--top-k", help="Chunks to retrieve (defaults to settings TOP_K)"),
    ] = None,
    alpha: Annotated[
        float,
        typer.Option(0.8, "--alpha", help="Hybrid weight: 1.0=vector-only, 0.0=keywords-only"),
    ] = 0.8,
    # Back-compat string + new list options
    keywords: Annotated[
        str | None,
        typer.Option(None, "--keywords", help="Comma-separated keyword boosts (hybrid)"),
    ] = None,
    keyword: Annotated[
        list[str] | None,
        typer.Option(None, "--keyword", help="Keyword boosts (repeat flag)"),
    ] = None,
    boost_terms: Annotated[
        str | None,
        typer.Option(
            None,
            "--boost-terms",
            help="Comma-separated phrase boost terms for oracle_text matches",
        ),
    ] = None,
    phrase: Annotated[
        list[str] | None,
        typer.Option(None, "--phrase", help="Phrase boost terms (repeat flag)",
    ] = None,
    phrase_boost_weight: Annotated[
        float | None,
        typer.Option(None, "--phrase-boost-weight", help="Override additive phrase boost weight"),
    ] = None,
    require_sources: Annotated[
        str | None,
        typer.Option(
            None,
            "--require-sources",
            help="Comma-separated required source signals (e.g., causes_opponent_life_loss,gains_life)",
        ),
    ] = None,
    source: Annotated[
        list[str] | None,
        typer.Option(None, "--source", help="Required source signals (repeat flag)"),
    ] = None,
    require_payoffs: Annotated[
        str | None,
        typer.Option(
            None,
            "--require-payoffs",
            help="Comma-separated required payoff signals (e.g., life_loss_trigger,drain_engine)",
        ),
    ] = None,
    payoff: Annotated[
        list[str] | None,
        typer.Option(None, "--payoff", help="Required payoff signals (repeat flag)"),
    ] = None,
    signals_boost_weight: Annotated[
        float | None,
        typer.Option(
            None,
            "--signals-boost-weight",
            help="Additive boost when records match requested signals (0.0 disables)",
        ),
    ] = None,
    require_tags: Annotated[
        str | None,
        typer.Option(
            None,
            "--require-tags",
            help="Comma-separated required canonical tags (e.g., Drain,+1/+1 Counters)",
        ),
    ] = None,
    tag: Annotated[
        list[str] | None,
        typer.Option(None, "--tag", help="Required canonical tags (repeat flag)"),
    ] = None,
    tags_boost_weight: Annotated[
        float | None,
        typer.Option(
            None,
            "--tags-boost-weight",
            help="Additive boost when records match requested tags (0.0 disables)",
        ),
    ] = None,
    require_any_tags: Annotated[
        str | None,
        typer.Option(
            None,
            "--require-any-tags",
            help="Comma-separated OR tags (at least one required), e.g., Tokens,Card Draw",
        ),
    ] = None,
    any_tag: Annotated[
        list[str] | None,
        typer.Option(None, "--any-tag", help="OR tags (repeat flag)"),
    ] = None,
    any_tags_boost_weight: Annotated[
        float | None,
        typer.Option(
            None,
            "--any-tags-boost-weight",
            help="Additive boost when records match any of the OR tags",
        ),
    ] = None,
):
    """Non-interactive alias for chat: returns a single answer."""

    def _parse_csv_list(raw: str | None) -> list[str]:
        out: list[str] = []
        if raw:
            for t in [x.strip() for x in raw.split(",") if x.strip()]:
                out.append(t)
        return out

    kw_list = list(dict.fromkeys(_parse_csv_list(keywords) + (keyword or [])))
    bt_list = list(dict.fromkeys(_parse_csv_list(boost_terms) + (phrase or [])))

    res = ask_agent(
        prompt,
        top_k=top_k,
        index_name=index_name,
        colors=colors,
        keywords=kw_list,
        alpha=alpha,
        history=None,
        phrase_terms=bt_list,
        phrase_boost_weight=phrase_boost_weight,
        require_signals_sources=list(
            dict.fromkeys(_parse_csv_list(require_sources) + (source or []))
        ),
        require_signals_payoffs=list(
            dict.fromkeys(_parse_csv_list(require_payoffs) + (payoff or []))
        ),
        signals_boost_weight=signals_boost_weight,
        require_tags=[
            t.strip().lower()
            for t in list(dict.fromkeys(_parse_csv_list(require_tags) + (tag or [])))
        ],
        tags_boost_weight=tags_boost_weight,
        require_any_tags=[
            t.strip().lower()
            for t in list(dict.fromkeys(_parse_csv_list(require_any_tags) + (any_tag or [])))
        ],
        any_tags_boost_weight=any_tags_boost_weight,
    )
    typer.echo(res.get("answer", ""))


@app.command(name="ingest-synergy")
def ingest_synergy(
    source: Annotated[
        str,
        typer.Option("magic_agent/Synergy Library.csv", "--source", help="Path to synergy CSV"),
    ] = "magic_agent/Synergy Library.csv",
    chunk_size: Annotated[
        int | None,
        typer.Option(None, "--chunk-size", help="Override chunk size for oracle text"),
    ] = None,
    chunk_overlap: Annotated[
        int | None,
        typer.Option(None, "--chunk-overlap", help="Override chunk overlap for oracle text"),
    ] = None,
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


@app.command(name="do-ingest")
def do_ingest(
    source: Annotated[
        str | None,
        typer.Option(None, "--source", help="Folder or single .txt/.md/.csv file"),
    ] = None,
    index_name: Annotated[
        str | None,
        typer.Option(None, "--index-name", help="Optional sub-index name"),
    ] = None,
    csv_column: Annotated[
        str | None,
        typer.Option(None, "--csv-column", help="CSV column to ingest as text"),
    ] = None,
    changed_only: Annotated[
        bool,
        typer.Option(False, "--changed-only", help="Skip unchanged files"),
    ] = False,
    use_scryfall: Annotated[
        bool,
        typer.Option(
            False,
            "--use-scryfall",
            help="Enrich CSV rows using Scryfall by Scryfall ID if present",
        ),
    ] = False,
    chunk_size: Annotated[
        int | None,
        typer.Option(None, "--chunk-size", help="Override chunk size"),
    ] = None,
    chunk_overlap: Annotated[
        int | None,
        typer.Option(None, "--chunk-overlap", help="Override chunk overlap"),
    ] = None,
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


@app.command(name="scryfall-search")
def scryfall_search_cmd(
    query: Annotated[
        str,
        typer.Option(
            ...,
            "--query",
            help="Scryfall query string (e.g., 'oracle:\"experience counter\" id<=GU')",
        ),
    ],
    max_results: Annotated[
        int, typer.Option(40, "--max-results", help="Max results to return")
    ] = 40,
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


@app.command(name="preset-gu-experience")
def preset_gu_experience(
    max_results: Annotated[
        int, typer.Option(50, "--max-results", help="Max results to return")
    ] = 50,
):
    """Convenience preset: GU cards whose oracle text mentions experience counters."""
    query = '(oracle:"experience counter" OR oracle:"experience counters") id<=GU'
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


@app.command(name="preset-gu-plus1")
def preset_gu_plus1(
    max_results: Annotated[
        int, typer.Option(50, "--max-results", help="Max results to return")
    ] = 50,
):
    """Convenience preset: GU cards whose oracle text mentions +1/+1 counters."""
    query = 'oracle:"+1/+1 counter" id<=GU'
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


@app.command(name="preset-gu-plus1-budget")
def preset_gu_plus1_budget(
    max_results: Annotated[
        int, typer.Option(12, "--max-results", help="Max results to return")
    ] = 12,
    mv_max: Annotated[int, typer.Option(4, "--mv-max", help="Max mana value (default: 4)")] = 4,
    usd_max: Annotated[
        float | None, typer.Option(5.0, "--usd-max", help="Max USD price (default: 5.0)")
    ] = 5.0,
    ci: Annotated[
        str, typer.Option("GU", "--ci", help="Color identity filter (default: GU)")
    ] = "GU",
    legal: Annotated[
        str, typer.Option("commander", "--legal", help="Legality format (default: commander)")
    ] = "commander",
    types: Annotated[
        str, typer.Option("creature", "--types", help="Comma-separated types (default: creature)")
    ] = "creature",
    prompt: Annotated[
        str,
        typer.Option(
            "List budget GU +1/+1 counter creators (low curve) and explain how they start/scale counters.",
            help="Prompt used to synthesize a concise summary",
        ),
    ] = "List budget GU +1/+1 counter creators (low curve) and explain how they start/scale counters.",
):
    """Preset: GU, commander-legal +1/+1 counter creators (low-curve creatures, default MV <=4)."""
    query_parts = [
        '((oracle:"+1/+1 counter" OR oracle:"+1/+1 counters" OR o:"put a +1/+1 counter" OR o:"enters with a +1/+1 counter"))',
        f"id<={ci}" if ci else "",
        f"legal:{legal}" if legal else "",
        f"mv<={mv_max}",
    ]
    # Types can be comma-separated; add each as t:<type>
    if types:
        for t in [x.strip() for x in types.split(",") if x.strip()]:
            query_parts.append(f"t:{t}")
    if usd_max is not None:
        query_parts.append(f"usd<={usd_max}")
    # filter out empty strings before join
    query = " ".join([p for p in query_parts if p])
    cards = search_scryfall(query, max_results=max_results)
    if not cards:
        typer.echo("No cards found for the preset.")
        raise typer.Exit(code=1)
    # Build context and synthesize summary
    context_chunks: list[str] = []
    for c in cards:
        name = c.get("name") or ""
        tline = c.get("type_line") or ""
        text = c.get("oracle_text") or ""
        uri = c.get("uri") or ""
        header = " | ".join([x for x in [f"Name: {name}", f"Types: {tline}", f"API: {uri}"] if x])
        chunk = f"{header}\nSnippet: {text}" if header else (text or name)
        context_chunks.append(chunk)
    answer = generate_answer(prompt, context_chunks, history=None)
    typer.echo(answer)
    try:
        srcs = [
            {
                "name": c.get("name"),
                "type_line": c.get("type_line"),
                "api_uri": c.get("uri"),
            }
            for c in cards
        ]
        typer.echo("\nSources:")
        typer.echo(json.dumps(srcs, ensure_ascii=False, indent=2))
    except Exception:
        pass


@app.command(name="preset-gu-counters-toolkit")
def preset_gu_counters_toolkit(
    max_per: Annotated[int, typer.Option(20, "--max-per", help="Max results per category")] = 20,
    prompt: Annotated[
        str,
        typer.Option(
            "Summarize GU counters toolkit: group by Experience engines, +1/+1 creators/payoffs, and Proliferate enablers. Recommend 6-8 staples and explain synergy lines.",
            help="Prompt to synthesize the summary",
        ),
    ] = "Summarize GU counters toolkit: group by Experience engines, +1/+1 creators/payoffs, and Proliferate enablers. Recommend 6-8 staples and explain synergy lines.",
):
    """Combined preset: GU Experience, +1/+1 counters, and proliferate - synthesized summary with sources."""
    queries = {
        "Experience": '(oracle:"experience counter" OR oracle:"experience counters") id<=GU',
        "+1/+1": 'oracle:"+1/+1 counter" id<=GU',
        "Proliferate": 'oracle:"proliferate" id<=GU',
    }
    cards_all: list[dict[str, Any]] = []
    context_chunks: list[str] = []
    for cat, q in queries.items():
        cards = search_scryfall(q, max_results=max_per)
        for c in cards:
            name = c.get("name") or ""
            tline = c.get("type_line") or ""
            text = c.get("oracle_text") or ""
            uri = c.get("uri") or ""
            header = " | ".join(
                [
                    x
                    for x in [f"Category: {cat}", f"Name: {name}", f"Types: {tline}", f"API: {uri}"]
                    if x
                ]
            )
            chunk = f"{header}\nSnippet: {text}" if header else (text or name)
            context_chunks.append(chunk)
            cards_all.append({"category": cat, "name": name, "type_line": tline, "api_uri": uri})
    answer = generate_answer(prompt, context_chunks, history=None)
    typer.echo(answer)
    try:
        # Compact sources grouped by category
        from collections import defaultdict

        by_cat: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for c in cards_all:
            by_cat[str(c.get("category"))].append(
                {
                    "name": c.get("name"),
                    "type_line": c.get("type_line"),
                    "api_uri": c.get("api_uri"),
                }
            )
        typer.echo("\nSources:")
        typer.echo(json.dumps(by_cat, ensure_ascii=False, indent=2))
    except Exception:
        pass


@app.command(name="check-synergy")
def check_synergy(
    source: Annotated[
        str,
        typer.Option(
            "./magic_agent/Library.csv", "--source", help="Path to a CSV with library/synergy"
        ),
    ] = "./magic_agent/Library.csv",
    id_column: Annotated[
        str,
        typer.Option("Scryfall ID", "--id-column", help="Column containing Scryfall UUID"),
    ] = "Scryfall ID",
    tags_column: Annotated[
        str,
        typer.Option(
            "Synergy",
            "--tags-column",
            help="Column with freeform tags (e.g., 'Synergy' or 'Tags')",
        ),
    ] = "Synergy",
    limit: Annotated[
        int, typer.Option(1000, "--limit", help="Max rows to scan for a quick summary")
    ] = 1000,
):
    """Summarize normalized synergy tags and extracted signals from a CSV.

    - Normalizes tags to a canonical list.
    - Extracts machine signals from oracle text (best-effort).
    - Reports counts to help tune taxonomy and chunking.
    """
    path = Path(source)
    if not path.exists():
        typer.echo(f"CSV not found: {path}")
        raise typer.Exit(code=1)
    from collections import Counter

    tag_cnt: Counter[str] = Counter()
    sig_src_cnt: Counter[str] = Counter()
    sig_pay_cnt: Counter[str] = Counter()
    scanned = 0
    with open(path, encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            scanned += 1
            if scanned > limit:
                break
            # normalize tags
            raw_tags = []
            if tags_column in (reader.fieldnames or []) and row.get(tags_column):
                raw_tags = [t.strip() for t in str(row.get(tags_column)).split(",") if t.strip()]
            norm = normalize_tags(raw_tags)
            for t in norm:
                tag_cnt[t] += 1
            # extract signals if possible
            sid = (row.get(id_column) or "").strip()
            card = fetch_scryfall_card(scryfall_id=sid) if sid else None
            sig = extract_signals(card.get("oracle_text") if card else None)
            for s in sig.sources:
                sig_src_cnt[s] += 1
            for p in sig.payoffs:
                sig_pay_cnt[p] += 1
    summary: dict[str, Any] = {
        "scanned_rows": scanned,
        "canonical_tags": sorted(list(CANONICAL_TAGS)),
        "tag_counts": dict(sorted(tag_cnt.items(), key=lambda x: (-x[1], x[0]))),
        "signals_sources": dict(sorted(sig_src_cnt.items(), key=lambda x: (-x[1], x[0]))),
        "signals_payoffs": dict(sorted(sig_pay_cnt.items(), key=lambda x: (-x[1], x[0]))),
    }
    typer.echo(json.dumps(summary, ensure_ascii=False, indent=2))


@app.command(name="ask-scryfall")
def ask_scryfall(
    prompt: Annotated[str, typer.Option(..., "--prompt", help="Your question for the agent")],
    query: Annotated[
        str | None,
        typer.Option(None, help='Full Scryfall query (e.g., oracle:"experience counter" id<=GU)'),
    ] = None,
    phrase: Annotated[str | None, typer.Option(None, help="Oracle phrase (single)")] = None,
    phrases: Annotated[
        list[str] | None,
        typer.Option(None, "--phrases", help="Additional oracle phrases (repeat flag)"),
    ] = None,
    mode: Annotated[
        str, typer.Option("any", help="Combine phrases with 'any' (OR) or 'all' (AND)")
    ] = "any",
    ci: Annotated[str | None, typer.Option(None, help="Color identity filter (e.g., GU)")] = None,
    legal: Annotated[
        str | None, typer.Option(None, help="Legality format (e.g., commander, modern)")
    ] = None,
    usd_max: Annotated[float | None, typer.Option(None, help="Max USD price")] = None,
    mv_max: Annotated[float | None, typer.Option(None, help="Max mana value (mv)")] = None,
    types: Annotated[
        str | None, typer.Option(None, help="Comma-separated types (e.g., creature,enchantment)")
    ] = None,
    keywords_opt: Annotated[
        str | None, typer.Option(None, help="Comma-separated keywords (e.g., lifelink,proliferate)")
    ] = None,
    max_results: Annotated[int, typer.Option(20, help="Max cards to include from Scryfall")] = 20,
):
    """Run a Scryfall search, use results as context, and answer with sources.

    Provide either `--query` or `--phrase`+`--ci` to construct a query.
    This bypasses the local vectorstore and uses live Scryfall data for context.
    """
    if not query:
        qparts: list[str] = []
        # phrases builder: allow single or multiple
        terms: list[str] = []
        if phrases:
            terms.extend([p for p in phrases if p])
        elif phrase:
            terms.append(phrase)
        if terms:
            if mode.strip().lower() == "all":
                for t in terms:
                    qparts.append(f'oracle:"{t}"')
            else:
                group = " OR ".join([f'oracle:"{t}"' for t in terms])
                qparts.append(f"({group})")
        if types:
            for t in [x.strip() for x in types.split(",") if x.strip()]:
                qparts.append(f"t:{t}")
        if keywords_opt:
            for k in [x.strip() for x in keywords_opt.split(",") if x.strip()]:
                qparts.append(f'keyword:"{k}"')
        if ci:
            qparts.append(f"id<={ci}")
        if legal:
            qparts.append(f"legal:{legal}")
        if usd_max is not None:
            qparts.append(f"usd<={usd_max}")
        if mv_max is not None:
            qparts.append(f"mv<={mv_max}")
        query = " ".join(qparts)
        if not query:
            typer.echo("Provide either --query or builder flags like --phrase/--phrases/--ci.")
            raise typer.Exit(code=1)
    cards = search_scryfall(query, max_results=max_results)
    if not cards:
        typer.echo("No cards found for the given Scryfall query.")
        raise typer.Exit(code=1)
    # Build simple context strings (Name | Types | Snippet)
    context_chunks: list[str] = []
    for c in cards:
        name = c.get("name") or ""
        tline = c.get("type_line") or ""
        text = c.get("oracle_text") or ""
        uri = c.get("uri") or ""
        header = " | ".join([x for x in [f"Name: {name}", f"Types: {tline}", f"API: {uri}"] if x])
        chunk = f"{header}\nSnippet: {text}" if header else (text or name)
        context_chunks.append(chunk)
    answer = generate_answer(prompt, context_chunks, history=None)
    # Print answer and compact sources
    typer.echo(answer)
    try:
        srcs = [
            {
                "name": c.get("name"),
                "type_line": c.get("type_line"),
                "api_uri": c.get("uri"),
            }
            for c in cards
        ]
        typer.echo("\nSources:")
        typer.echo(json.dumps(srcs, ensure_ascii=False, indent=2))
    except Exception:
        pass


@app.command(name="csv-enrich-synergy")
def csv_enrich_synergy(
    source: Annotated[str, typer.Argument(..., help="Path to a CSV file")],
    id_column: Annotated[
        str, typer.Option("Scryfall ID", help="Column containing Scryfall UUID")
    ] = "Scryfall ID",
    name_column: Annotated[
        str,
        typer.Option(
            "Card Name", help="Fallback column containing card name when Scryfall ID is missing"
        ),
    ] = "Card Name",
    tags_column: Annotated[
        str | None, typer.Option(None, help="Existing tags column to include (e.g., 'Tags')")
    ] = None,
    output: Annotated[
        str | None,
        typer.Option(None, help="Output CSV path; defaults to '<name>_synergy.csv' beside source"),
    ] = None,
    limit: Annotated[
        int | None, typer.Option(None, help="Limit rows processed for a quick run")
    ] = None,
):
    """Create/append a 'Synergy' column using Scryfall oracle text + type_line keywords."""
    in_path = source
    out_path = output or (
        in_path[:-4] + "_synergy.csv"
        if in_path.lower().endswith(".csv")
        else in_path + "_synergy.csv"
    )
    processed = 0
    rows: list[dict[str, Any]] = []

    try:
        with open(in_path, encoding="utf-8", newline="") as fh:
            reader = csv.DictReader(fh)
            fieldnames = list(reader.fieldnames or [])
            # Ensure expected columns exist or add them
            if "Synergy" not in fieldnames:
                fieldnames.append("Synergy")
            if "SynergyMissing" not in fieldnames:
                fieldnames.append("SynergyMissing")
            if id_column not in fieldnames and name_column not in fieldnames:
                available = ", ".join(fieldnames)
                typer.echo(
                    f"Neither '{id_column}' nor fallback '{name_column}' found. Available: {available}"
                )
                raise typer.Exit(code=1)
            for row in reader:
                if limit is not None and processed >= limit:
                    rows.append(cast(dict[str, Any], row))
                    continue
                sid = (row.get(id_column) or "").strip() if id_column in row else ""
                nm = (row.get(name_column) or "").strip() if name_column in row else ""
                card = None
                if sid:
                    card = fetch_scryfall_card(scryfall_id=sid)
                if not card and nm:
                    card = fetch_scryfall_card(name=nm)
                existing = []
                if tags_column and tags_column in row and row.get(tags_column):
                    existing = [
                        t.strip() for t in str(row.get(tags_column)).split(",") if t.strip()
                    ]
                syn = suggest_synergy_tags(
                    card.get("oracle_text") if card else None,
                    card.get("type_line") if card else None,
                    existing,
                )
                row["Synergy"] = ", ".join(syn)
                row["SynergyMissing"] = "false" if card is not None else "true"
                rows.append(cast(dict[str, Any], row))
                processed += 1
    except FileNotFoundError as e:
        typer.echo(f"CSV not found: {in_path}")
        raise typer.Exit(code=1) from e

    with open(out_path, "w", encoding="utf-8", newline="") as fw:
        headers: list[str] = list(rows[0].keys()) if rows else []
        writer = csv.DictWriter(fw, fieldnames=headers)
        writer.writeheader()
        for r in rows:
            writer.writerow(r)
    typer.echo(f"Wrote {len(rows)} rows to {out_path}. Processed {processed} rows for synergy.")


@app.command(name="build-deck")
def build_deck(
    commander_name: Annotated[
        str | None, typer.Option(None, "--commander-name", help="Commander card name")
    ] = None,
    scryfall_id: Annotated[
        str | None, typer.Option(None, "--scryfall-id", help="Commander Scryfall UUID")
    ] = None,
    library_csv: Annotated[
        str,
        typer.Option(
            "./magic_agent/archidekt-collection-export-2025-12-22_synergy.csv",
            "--library-csv",
            help="Path to your library CSV (with Synergy column)",
        ),
    ] = "./magic_agent/archidekt-collection-export-2025-12-22_synergy.csv",
    # Back-compat (comma-separated). New list-style option supported via extra_library.
    extra_library_csv: Annotated[
        str | None,
        typer.Option(
            None,
            "--extra-library-csv",
            help="Comma-separated additional library CSVs to merge (e.g., 'magic_agent/Library.csv, magic_agent/Synergy Library.csv')",
        ),
    ] = None,
    extra_library: Annotated[
        list[str] | None,
        typer.Option(
            None, "--extra-library", help="Additional library CSVs (repeat flag to add multiple)"
        ),
    ] = None,
    budget_per_card: Annotated[
        float,
        typer.Option(4.0, "--budget-per-card", help="Max USD price per suggested external card"),
    ] = 4.0,
    total_budget: Annotated[
        float, typer.Option(150.0, "--total-budget", help="Total external budget (informational)")
    ] = 150.0,
    ci_strict: Annotated[
        bool,
        typer.Option(
            True, "--ci-strict", help="Filter owned/suggested to commander's color identity"
        ),
    ] = True,
    output: Annotated[
        str | None,
        typer.Option(
            None, "--output", help="Optional CSV to write decklist (Name, Source, Category)"
        ),
    ] = None,
    legal_commander_only: Annotated[
        bool,
        typer.Option(
            False, "--legal-commander-only", help="Abort if the chosen commander is not EDH-legal"
        ),
    ] = False,
    lands_gu_only: Annotated[
        bool,
        typer.Option(
            True,
            "--lands-gu-only",
            help="Prefer lands that produce/fetch GU or any color; exclude off-color fetches",
        ),
    ] = True,
    prefer_owned_analogs: Annotated[
        bool,
        typer.Option(
            True,
            "--prefer-owned-analogs",
            help="Try to fill remaining needs using additional owned cards before suggesting externals",
        ),
    ] = True,
    export_moxfield: Annotated[
        str | None,
        typer.Option(
            None, "--export-moxfield", help="Optional path to write a Moxfield-style text list"
        ),
    ] = None,
    export_archidekt: Annotated[
        str | None,
        typer.Option(
            None,
            "--export-archidekt",
            help="Optional path to write a minimal Archidekt CSV (Quantity,Card Name)",
        ),
    ] = None,
    min_green_sources: Annotated[
        int, typer.Option(15, "--min-green-sources", help="Minimum green sources among lands")
    ] = 15,
    min_blue_sources: Annotated[
        int, typer.Option(15, "--min-blue-sources", help="Minimum blue sources among lands")
    ] = 15,
    max_tapped_lands: Annotated[
        int, typer.Option(18, "--max-tapped-lands", help="Maximum ETB tapped lands")
    ] = 18,
    max_colorless_lands: Annotated[
        int, typer.Option(7, "--max-colorless-lands", help="Maximum colorless-only lands")
    ] = 7,
    # Back-compat string + new list option
    avoid_tags: Annotated[
        str | None,
        typer.Option(
            None,
            "--avoid-tags",
            help="Comma-separated tags/keywords to avoid in owned picks and suggestions (e.g., 'auras,tribal')",
        ),
    ] = None,
    avoid: Annotated[
        list[str] | None, typer.Option(None, "--avoid", help="Tags/keywords to avoid (repeat flag)")
    ] = None,
    target_curve: Annotated[
        str | None,
        typer.Option(
            None,
            "--target-curve",
            help="Target CMC curve as buckets (e.g., '1:8,2:10,3:15,4:10,5+:8')",
        ),
    ] = None,
    curve_default_ezuri: Annotated[
        bool,
        typer.Option(
            False,
            "--curve-default-ezuri",
            help="Use Ezuri default curve if --target-curve not provided",
        ),
    ] = False,
    curve_preset: Annotated[
        str | None,
        typer.Option(
            None, "--curve-preset", help="Curve preset name: ezuri, aggro, midrange, control"
        ),
    ] = None,
    curve_preset_file: Annotated[
        str | None,
        typer.Option(
            None,
            "--curve-preset-file",
            help="Path to JSON file with curve presets (keys can be preset names or 'commander:<name>')",
        ),
    ] = None,
    # Back-compat string + new list option
    extra_terms: Annotated[
        str | None,
        typer.Option(
            None,
            "--extra-terms",
            help="Comma-separated keywords to bias synergy suggestions (e.g., 'tokens, auras')",
        ),
    ] = None,
    terms: Annotated[
        list[str] | None,
        typer.Option(None, "--terms", help="Keywords to bias synergy (repeat flag)"),
    ] = None,
    # Back-compat string + new list option
    include_names: Annotated[
        str | None,
        typer.Option(
            None,
            "--include-names",
            help="Comma-separated card names to force-include even if not in library",
        ),
    ] = None,
    include: Annotated[
        list[str] | None,
        typer.Option(None, "--include", help="Force-include card names (repeat flag)"),
    ] = None,
):
    """Propose a 100-card Commander deck built around your chosen commander."""
    commander = fetch_scryfall_card(scryfall_id=scryfall_id, name=commander_name)
    if not commander:
        typer.echo("Commander not found.")
        raise typer.Exit(code=1)
    ci_list_raw = commander.get("color_identity") or []
    ci_list: list[str] = [str(x) for x in ci_list_raw]
    ci_str = "".join(ci_list)
    # Commander tags not directly used in this flow; omit assignment

    # Legal commander check
    tline = commander.get("type_line") or ""
    oracle = commander.get("oracle_text") or ""
    legal_commander = ("Legendary Creature" in tline) or ("can be your commander" in oracle)
    if not legal_commander:
        if legal_commander_only:
            typer.echo(
                "Selected commander is not EDH-legal (must be Legendary Creature or say 'can be your commander')."
            )
            raise typer.Exit(code=1)
        typer.echo(
            "Warning: Selected 'commander' is not a legal Commander (not a legendary creature). Proceeding with color identity only."
        )

    # Budget guardrails
    if budget_per_card <= 0:
        typer.echo("Budget per card must be > 0. Clamping to $1.00.")
        budget_per_card = 1.0
    if total_budget <= 0:
        typer.echo("Total budget must be > 0. Clamping to $50.00.")
        total_budget = 50.0

    targets = {
        "lands": 36,
        "ramp": 10,
        "draw": 10,
        "removal": 8,
        "synergy": 25,
    }
    total_non_commander = sum(targets.values())

    # (Legacy helper block removed; owned selection handled in deck_builder.select_owned_cards)

    """Propose a 100-card Commander deck built around your chosen commander."""
    commander = fetch_scryfall_card(scryfall_id=scryfall_id, name=commander_name)
    if not commander:
        typer.echo("Commander not found.")
        raise typer.Exit(code=1)
    ci_list_raw = commander.get("color_identity") or []
    ci_list: list[str] = [str(x) for x in ci_list_raw]
    ci_str = "".join(ci_list)

    # Legal commander check
    tline = commander.get("type_line") or ""
    oracle = commander.get("oracle_text") or ""
    legal_commander = ("Legendary Creature" in tline) or ("can be your commander" in oracle)
    if not legal_commander:
        if legal_commander_only:
            typer.echo(
                "Selected commander is not EDH-legal (must be Legendary Creature or say 'can be your commander')."
            )
            raise typer.Exit(code=1)
        typer.echo(
            "Warning: Selected 'commander' is not a legal Commander (not a legendary creature). Proceeding with color identity only."
        )

    # Budget guardrails
    if budget_per_card <= 0:
        typer.echo("Budget per card must be > 0. Clamping to $1.00.")
        budget_per_card = 1.0
    if total_budget <= 0:
        typer.echo("Total budget must be > 0. Clamping to $50.00.")
        total_budget = 50.0

    targets = {
        "lands": 36,
        "ramp": 10,
        "draw": 10,
        "removal": 8,
        "synergy": 25,
    }
    total_non_commander = sum(targets.values())

    # Helpers: list parsing with early validation (preserve back-compat)
    def _parse_csv_list(raw: str | None) -> list[str]:
        out: list[str] = []
        if raw:
            for t in [x.strip() for x in raw.split(",") if x.strip()]:
                out.append(t)
        return out

    # Merge lists: explicit repeat flags + comma-separated back-compat
    lib_extra_all = list(
        dict.fromkeys((_parse_csv_list(extra_library_csv) or []) + (extra_library or []))
    )
    avoid_all = list(dict.fromkeys((_parse_csv_list(avoid_tags) or []) + (avoid or [])))
    terms_all = list(dict.fromkeys((_parse_csv_list(extra_terms) or []) + (terms or [])))
    include_all = list(dict.fromkeys((_parse_csv_list(include_names) or []) + (include or [])))

    # Early validation: warn for missing extra library files
    for p in lib_extra_all:
        try:
            import os

            if not os.path.exists(p):
                typer.echo(f"Warning: Extra library CSV not found: {p}")
        except Exception:
            pass

    # Owned selection
    sel = select_owned_cards(
        commander=dict(commander),
        library_csv=library_csv,
        extra_library_csv=(",".join(lib_extra_all) if lib_extra_all else None),
        ci=ci_list,
        ci_str=ci_str,
        targets=targets,
        lands_gu_only=lands_gu_only,
        avoid_tags=(",".join(avoid_all) if avoid_all else None),
        extra_terms=(",".join(terms_all) if terms_all else None),
        prefer_owned_analogs=prefer_owned_analogs,
    )
    deck_owned = list(sel["owned_list"])  # names
    owned = sel["owned"]
    owned_reasons = sel["owned_reasons"]
    owned_buckets = sel["owned_buckets"]
    syn_terms_flat = sel["syn_terms_flat"]
    avoid_list = sel["avoid_list"]

    # Force-include user-specified cards (validate CI)
    if include_all:
        for nm in include_all:
            card = fetch_scryfall_card(name=nm)
            if not card:
                continue
            row_ci = set(card.get("color_identity") or [])
            if not ci_strict or row_ci.issubset(set(ci_list)):
                if nm not in deck_owned:
                    deck_owned.append(nm)
    deck_owned = sorted(set(deck_owned))

    # Suggest pipeline
    deck_suggest = build_suggestions(
        ci_str=ci_str,
        budget_per_card=budget_per_card,
        lands_gu_only=lands_gu_only,
        avoid_list=avoid_list,
        targets=targets,
        owned_buckets=owned_buckets,
        deck_owned=deck_owned,
        syn_terms_flat=syn_terms_flat,
    )

    # Budget filter
    # price helper
    def _price_of(card: Mapping[str, Any]) -> float | None:
        try:
            prices: dict[str, Any] = cast(dict[str, Any], card.get("prices") or {})
            usd = prices.get("usd")
            usd_foil = prices.get("usd_foil")
            val: float | None = None
            for v in (usd, usd_foil):
                if v is None:
                    continue
                try:
                    val = float(v)
                    break
                except Exception:
                    continue
            return val
        except Exception:
            return None

    budget_spent = 0.0
    filtered_suggest: list[Any] = []
    for c in deck_suggest:
        price = _price_of(c)
        if price is None:
            filtered_suggest.append(c)
            continue
        if budget_spent + price > total_budget:
            continue
        filtered_suggest.append(c)
        budget_spent += price
    deck_suggest = filtered_suggest

    # Summary + exports
    summarize_deck(
        commander_name_out=commander.get("name") or "",
        ci_str=ci_str,
        total_non_commander=total_non_commander,
        deck_owned=deck_owned,
        deck_suggest=cast(Any, deck_suggest),
        owned=owned,
        owned_reasons=owned_reasons,
        syn_terms_flat=syn_terms_flat,
        output=output,
        export_moxfield=export_moxfield,
        export_archidekt=export_archidekt,
    )

    return


@app.command(name="deck-fix")
def deck_fix(
    commander_name: Annotated[
        str | None, typer.Option(None, "--commander-name", help="Commander card name")
    ] = None,
    scryfall_id: Annotated[
        str | None, typer.Option(None, "--scryfall-id", help="Commander Scryfall UUID")
    ] = None,
    deck_csv: Annotated[
        str | None, typer.Option(None, "--deck-csv", help="Path to deck CSV (Quantity, Card Name)")
    ] = None,
    deck_text: Annotated[
        str | None,
        typer.Option(None, "--deck-text", help="Path to a text list (one card per line)"),
    ] = None,
    budget_per_card: Annotated[
        float,
        typer.Option(4.0, "--budget-per-card", help="Max USD price per suggested external card"),
    ] = 4.0,
    total_budget: Annotated[
        float, typer.Option(200.0, "--total-budget", help="Total external budget (informational)")
    ] = 200.0,
    ci_strict: Annotated[
        bool, typer.Option(True, "--ci-strict", help="Filter to commander color identity")
    ] = True,
    lands_gu_only: Annotated[
        bool, typer.Option(True, "--lands-gu-only", help="Prefer GU or any-color lands")
    ] = True,
    # Back-compat string + new list option
    avoid_tags: Annotated[
        str | None,
        typer.Option(
            None,
            "--avoid-tags",
            help="Comma-separated tags/keywords to avoid (e.g., 'auras,tribal')",
        ),
    ] = None,
    avoid: Annotated[
        list[str] | None, typer.Option(None, "--avoid", help="Tags/keywords to avoid (repeat flag)")
    ] = None,
    min_green_sources: Annotated[
        int, typer.Option(15, "--min-green-sources", help="Minimum green sources among lands")
    ] = 15,
    min_blue_sources: Annotated[
        int, typer.Option(15, "--min-blue-sources", help="Minimum blue sources among lands")
    ] = 15,
    max_tapped_lands: Annotated[
        int, typer.Option(18, "--max-tapped-lands", help="Maximum ETB tapped lands")
    ] = 18,
    max_colorless_lands: Annotated[
        int, typer.Option(7, "--max-colorless-lands", help="Maximum colorless-only lands")
    ] = 7,
    target_curve: Annotated[
        str | None,
        typer.Option(
            None,
            "--target-curve",
            help="Target CMC curve buckets (e.g., '1:8,2:10,3:15,4:10,5+:8')",
        ),
    ] = None,
    export_moxfield: Annotated[
        str | None,
        typer.Option(
            None, "--export-moxfield", help="Optional path to write a Moxfield-style text list"
        ),
    ] = None,
    export_archidekt: Annotated[
        str | None,
        typer.Option(
            None,
            "--export-archidekt",
            help="Optional path to write a minimal Archidekt CSV (Quantity,Card Name)",
        ),
    ] = None,
    output: Annotated[
        str | None,
        typer.Option(None, "--output", help="Optional CSV to write decklist (Name, Source)"),
    ] = None,
    curve_default_ezuri: Annotated[
        bool,
        typer.Option(
            False,
            "--curve-default-ezuri",
            help="Use Ezuri default curve if --target-curve not provided",
        ),
    ] = False,
    curve_preset: Annotated[
        str | None,
        typer.Option(
            None,
            "--curve-preset",
            help="Curve preset name: ezuri, aggro, midrange, control, custom",
        ),
    ] = None,
    curve_preset_file: Annotated[
        str | None,
        typer.Option(
            None,
            "--curve-preset-file",
            help="Path to JSON file with curve presets (keys can be preset names or 'commander:<name>')",
        ),
    ] = None,
):
    commander = fetch_scryfall_card(scryfall_id=scryfall_id, name=commander_name)
    if not commander:
        typer.echo("Commander not found.")
        raise typer.Exit(code=1)
    ci_list_raw = commander.get("color_identity") or []
    ci_list: list[str] = [str(x) for x in ci_list_raw]
    ci_str = "".join(ci_list)
    commander_name_out = commander.get("name")
    commander_tags = suggest_synergy_tags(commander.get("oracle_text"), commander.get("type_line"))
    presets = {
        "ezuri": "1:8,2:10,3:15,4:10,5+:8",
        "aggro": "1:12,2:12,3:10,4:8,5+:6",
        "midrange": "1:8,2:10,3:12,4:12,5+:8",
        "control": "1:6,2:8,3:10,4:12,5+:12",
    }
    if curve_default_ezuri and not target_curve:
        target_curve = presets["ezuri"]
    if curve_preset and not target_curve:
        key = curve_preset.strip().lower()
        if key in presets:
            target_curve = presets[key]
    # Load from external JSON if provided and still not set
    if not target_curve and curve_preset_file:
        try:
            import json as _json

            with open(curve_preset_file, encoding="utf-8") as fh:
                data_any = _json.load(fh)
            data: dict[str, Any] = (
                cast(dict[str, Any], data_any) if isinstance(data_any, dict) else {}
            )
            # Prefer explicit preset name, else commander-specific
            cmd_key = f"commander:{(commander.get('name') or '').lower()}"
            if curve_preset and curve_preset.lower() in data:
                val = data.get(curve_preset.lower())
                target_curve = str(val) if val is not None else None
            elif cmd_key in data:
                val2 = data.get(cmd_key)
                target_curve = str(val2) if val2 is not None else None
        except Exception:
            pass
    if curve_default_ezuri and not target_curve:
        target_curve = "1:8,2:10,3:15,4:10,5+:8"

    if budget_per_card <= 0:
        budget_per_card = 1.0
    if total_budget <= 0:
        total_budget = 50.0

    names: list[str] = []
    if deck_csv:
        try:
            with open(deck_csv, encoding="utf-8", newline="") as fh:
                reader = csv.DictReader(fh)
                qty_col = None
                name_col = None
                flds = [x or "" for x in (reader.fieldnames or [])]
                for cand in ("Card Name", "Name"):
                    if cand in flds:
                        name_col = cand
                        break
                for cand in ("Quantity", "Qty", "Count"):
                    if cand in flds:
                        qty_col = cand
                        break
                for row in reader:
                    nm = (
                        row.get(name_col) or row.get("Name") or row.get("Card Name") or ""
                    ).strip()
                    if not nm:
                        continue
                    qty = 1
                    if qty_col and row.get(qty_col):
                        try:
                            qty = int(str(row.get(qty_col)).strip())
                        except Exception:
                            qty = 1
                    names.extend([nm] * max(1, qty))
        except Exception as e:
            typer.echo(f"Failed to read deck CSV: {e}")
            raise typer.Exit(code=1) from e
    elif deck_text:
        try:
            with open(deck_text, encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if not line:
                        continue
                    parts = line.split(" ", 1)
                    if len(parts) == 2 and parts[0].isdigit():
                        names.append(parts[1].strip())
                    else:
                        names.append(line)
        except Exception as e:
            typer.echo(f"Failed to read deck text: {e}")
            raise typer.Exit(code=1) from e
    else:
        typer.echo("Provide either --deck-csv or --deck-text")
        raise typer.Exit(code=1)

    from collections import Counter

    cnt = Counter(names)
    unique_owned: list[str] = []
    for nm in cnt:
        unique_owned.append(nm)

    def ci_subset_ok(name: str) -> bool:
        if not ci_strict:
            return True
        card = fetch_scryfall_card(name=name)
        if not card:
            return False
        row_ci = set(card.get("color_identity") or [])
        return row_ci.issubset(set(ci_list))

    deck_owned = [n for n in unique_owned if ci_subset_ok(n)]
    # cmd_name not used; remove

    def terms_for_tag(tag: str) -> list[str]:
        t = tag.lower()
        if "counter" in t:
            return ['o:"+1/+1 counter"']
        if "token" in t:
            return ['o:"create a token"']
        if "enchant" in t:
            return ["t:enchantment"]
        if "artifact" in t:
            return ["t:artifact"]
        if "draw" in t:
            return ['o:"draw a card"']
        if "ramp" in t or "mana" in t:
            return ['o:"add {"']
        return [t]

    syn_terms_flat: list[str] = []
    for tag in commander_tags:
        syn_terms_flat.extend(terms_for_tag(tag))
    syn_terms_flat = list(dict.fromkeys(syn_terms_flat))

    # Merge avoid terms from legacy comma-separated flag and repeatable list option
    def _parse_csv_list(raw: str | None) -> list[str]:
        out: list[str] = []
        if raw:
            for t in [x.strip() for x in raw.split(",") if x.strip()]:
                out.append(t)
        return out

    avoid_list = [t.lower() for t in (_parse_csv_list(avoid_tags) + (avoid or []))]

    def suggest(
        query_terms: list[str], needed: int, category: str | None = None
    ) -> list[dict[str, Any]]:
        if needed <= 0:
            return []
        q = "legal:commander"
        if ci_str:
            q += f" id<={ci_str}"
        group = f"({' OR '.join(query_terms)})" if query_terms else ""
        q += f" usd<={budget_per_card} {group}"
        res = search_scryfall(q, max_results=needed * 3)
        out: list[dict[str, Any]] = []
        seen: set[str] = set()
        for c in res:
            nm = c.get("name")
            if not nm or nm in seen or nm in deck_owned:
                continue
            if category == "lands" and lands_gu_only:
                tline = (c.get("type_line") or "").lower()
                oracle = (c.get("oracle_text") or "").lower()
                nml = nm.lower()
                if not (
                    "forest" in tline
                    or "island" in tline
                    or "add {g}" in oracle
                    or "add {u}" in oracle
                    or "any color" in oracle
                    or nml
                    in {
                        "command tower",
                        "path of ancestry",
                        "evolving wilds",
                        "terramorphic expanse",
                        "fabled passage",
                        "prismatic vista",
                    }
                ):
                    if (
                        "search your library for" in oracle
                        and ("plains" in oracle or "mountain" in oracle or "swamp" in oracle)
                        and ("forest" not in oracle and "island" not in oracle)
                    ):
                        continue
            if avoid_list:
                blob = ((c.get("type_line") or "") + " " + (c.get("oracle_text") or "")).lower()
                if any(a in blob for a in avoid_list):
                    continue
            seen.add(nm)
            out.append(dict(c))
            if len(out) >= needed:
                break
        return out

    def land_stats(names: list[str]) -> tuple[int, int, int, int]:
        g_sources = 0
        u_sources = 0
        tapped = 0
        colorless = 0
        for nm in names:
            card = fetch_scryfall_card(name=nm)
            if not card:
                continue
            tl = (card.get("type_line") or "").lower()
            if "land" not in tl:
                continue
            text = (card.get("oracle_text") or "").lower()
            if "add {g}" in text:
                g_sources += 1
            if "add {u}" in text:
                u_sources += 1
            if "enters the battlefield tapped" in text:
                tapped += 1
            if (
                ("add {c}" in text)
                and ("add {g}" not in text)
                and ("add {u}" not in text)
                and ("any color" not in text)
            ):
                colorless += 1
        return g_sources, u_sources, tapped, colorless

    deck_suggest: list[dict[str, Any]] = []
    slots_target = 99
    slots_remaining = max(0, slots_target - len(deck_owned))

    g, u, tap, cl = land_stats(deck_owned)
    need_g = max(0, min_green_sources - g)
    need_u = max(0, min_blue_sources - u)

    def add_suggestions(items: list[dict[str, Any]]):
        nonlocal deck_suggest, slots_remaining
        for c in items:
            if slots_remaining <= 0:
                break
            deck_suggest.append(c)
            slots_remaining -= 1

    if need_g and slots_remaining > 0:
        add_suggestions(
            suggest(["t:land", 'o:"add {g}"'], min(need_g, slots_remaining), category="lands")
        )
    if need_u and slots_remaining > 0:
        add_suggestions(
            suggest(["t:land", 'o:"add {u}"'], min(need_u, slots_remaining), category="lands")
        )
    if (tap > max_tapped_lands or cl > max_colorless_lands) and slots_remaining > 0:
        add_suggestions(
            suggest(["t:land", 'o:"any color"'], min(4, slots_remaining), category="lands")
        )

    removal_need = min(8, slots_remaining)
    add_suggestions(
        suggest(
            [
                'o:"destroy target artifact"',
                'o:"destroy target enchantment"',
                'o:"return target"',
                'o:"counter target"',
                'o:"fight"',
            ],
            removal_need,
        )
    )

    def parse_curve(spec: str | None) -> dict[str, int]:
        targets: dict[str, int] = {}
        if not spec:
            return targets
        parts = [p.strip() for p in spec.split(",") if p.strip()]
        for p in parts:
            if ":" not in p:
                continue
            k, v = p.split(":", 1)
            k = k.strip()
            try:
                targets[k] = int(v.strip())
            except Exception:
                continue
        return targets

    def cmc_bucket_label(cmc_val: float | None) -> str | None:
        if cmc_val is None:
            return None
        try:
            n = int(cmc_val)
        except Exception:
            return None
        if n >= 5:
            return "5+"
        return str(n)

    def count_buckets(names: list[str]) -> dict[str, int]:
        out: dict[str, int] = {}
        for nm in names:
            card = fetch_scryfall_card(name=nm)
            if not card:
                continue
            lbl = cmc_bucket_label(card.get("cmc"))
            if not lbl:
                continue
            out[lbl] = out.get(lbl, 0) + 1
        return out

    def suggest_cmc(bucket: str, needed: int) -> list[dict[str, Any]]:
        if needed <= 0:
            return []
        q = "legal:commander"
        if ci_str:
            q += f" id<={ci_str}"
        if bucket == "5+":
            q += " cmc>=5"
        else:
            q += f" cmc={bucket}"
        group = f"({' OR '.join(syn_terms_flat)})" if syn_terms_flat else ""
        q += f" usd<={budget_per_card} {group}"
        res = search_scryfall(q, max_results=needed * 3)
        out: list[dict[str, Any]] = []
        seen: set[str] = set()
        for c in res:
            nm = c.get("name")
            if not nm or nm in seen or nm in deck_owned:
                continue
            if avoid_list:
                blob = ((c.get("type_line") or "") + " " + (c.get("oracle_text") or "")).lower()
                if any(a in blob for a in avoid_list):
                    continue
            seen.add(nm)
            out.append(dict(c))
            if len(out) >= needed:
                break
        return out

    curve_targets = parse_curve(target_curve)
    if curve_targets and slots_remaining > 0:
        current = count_buckets(deck_owned)
        order = ["1", "2", "3", "4", "5+"]
        for bucket in order:
            need = max(0, curve_targets.get(bucket, 0) - current.get(bucket, 0))
            if need <= 0:
                continue
            add_suggestions(suggest_cmc(bucket, min(need, slots_remaining)))
            current[bucket] = current.get(bucket, 0) + min(need, slots_remaining)
    else:
        synergy_need = max(0, min(25, slots_remaining))
        add_suggestions(
            suggest(syn_terms_flat or ['o:"+1/+1 counter"', 'o:"create a token"'], synergy_need)
        )

    seen_names = set(deck_owned)
    uniq_suggest: list[dict[str, Any]] = []
    for c in deck_suggest:
        nm = c.get("name")
        if not nm or nm in seen_names:
            continue
        seen_names.add(nm)
        uniq_suggest.append(c)
    deck_suggest = uniq_suggest

    total_count = 1 + len(deck_owned) + len(deck_suggest)
    if total_count < 100 and slots_remaining > 0:
        need_more = min(slots_remaining, 100 - total_count)
        extra = suggest(syn_terms_flat or ['o:"create a token"', 'o:"+1/+1 counter"'], need_more)
        for c in extra:
            nm = c.get("name")
            if not nm or nm in seen_names or slots_remaining <= 0:
                continue
            seen_names.add(nm)
            deck_suggest.append(dict(c))
            slots_remaining -= 1
        total_count = 1 + len(deck_owned) + len(deck_suggest)

    def _price_of2(card: Mapping[str, Any]) -> float | None:
        try:
            prices: dict[str, Any] = cast(dict[str, Any], card.get("prices") or {})
            usd = prices.get("usd")
            usd_foil = prices.get("usd_foil")
            val: float | None = None
            for v in (usd, usd_foil):
                if v is None:
                    continue
                try:
                    val = float(v)
                    break
                except Exception:
                    continue
            return val
        except Exception:
            return None

    spent = 0.0
    capped_suggest: list[dict[str, Any]] = []
    for c in deck_suggest:
        price = _price_of2(c)
        if price is None:
            capped_suggest.append(c)
            continue
        if spent + price > total_budget:
            continue
        capped_suggest.append(c)
        spent += price
    deck_suggest = capped_suggest

    if export_moxfield:
        try:
            with open(export_moxfield, "w", encoding="utf-8") as fw:
                fw.write(f"1 {commander_name_out} (Commander)\n")
                for n in deck_owned:
                    fw.write(f"1 {n}\n")
                for s in deck_suggest:
                    fw.write(f"1 {s.get('name')}\n")
            typer.echo(f"Wrote Moxfield text to {export_moxfield}")
        except Exception as e:
            typer.echo(f"Failed to write Moxfield export: {e}")
    if export_archidekt:
        try:
            with open(export_archidekt, "w", encoding="utf-8", newline="") as fw:
                writer = csv.writer(fw)
                writer.writerow(["Quantity", "Card Name"])
                writer.writerow([1, commander_name_out])
                for n in deck_owned:
                    writer.writerow([1, n])
                for s in deck_suggest:
                    writer.writerow([1, s.get("name")])
            typer.echo(f"Wrote Archidekt CSV to {export_archidekt}")
        except Exception as e:
            typer.echo(f"Failed to write Archidekt export: {e}")

    if output:
        try:
            with open(output, "w", encoding="utf-8", newline="") as fw:
                writer = csv.writer(fw)
                writer.writerow(["Name", "Source"])
                writer.writerow([commander_name_out, "Commander"])
                for n in deck_owned:
                    writer.writerow([n, "Owned"])
                for s in deck_suggest:
                    writer.writerow([s.get("name"), "Suggested"])
            typer.echo(f"Wrote decklist to {output}")
        except Exception as e:
            typer.echo(f"Failed to write decklist CSV: {e}")

    typer.echo(
        f"Commander: {commander_name_out} [{ci_str}] - Owned: {len(deck_owned)} | Suggested: {len(deck_suggest)} | Total: {1 + len(deck_owned) + len(deck_suggest)}"
    )


@app.command(name="reset-vectorstore")
def reset_vectorstore(
    index_name: Annotated[
        str | None, typer.Option(None, help="Optional sub-index name to reset")
    ] = None,
):
    reset_store(index_name=index_name)
    typer.echo("Vectorstore reset.")


@app.command(name="chat-deck")
def chat_deck() -> None:
    """Interactive deck builder wizard that gathers inputs and runs build-deck."""
    typer.echo("Interactive Deck Builder - let's gather a few inputs.")
    # Commander
    commander_name = typer.prompt("Commander name", default="Ezuri, Claw of Progress")
    scryfall_id = typer.prompt("Commander Scryfall ID (optional)", default="") or None
    # Libraries
    library_csv = typer.prompt(
        "Primary library CSV (with Synergy column)",
        default="./magic_agent/archidekt-collection-export-2025-12-22_synergy.csv",
    )
    extra_library_csv = (
        typer.prompt("Extra library CSVs (comma-separated, optional)", default="") or None
    )
    # Preferences
    include_names = (
        typer.prompt("Must-include card names (comma-separated, optional)", default="") or None
    )
    avoid_tags = typer.prompt("Avoid tags/keywords (comma-separated, optional)", default="") or None
    extra_terms = (
        typer.prompt("Extra synergy terms (comma-separated, optional)", default="") or None
    )
    # Budget
    try:
        budget_per_card = float(typer.prompt("Max USD per suggested card", default="4.0"))
    except Exception:
        budget_per_card = 4.0
    try:
        total_budget = float(typer.prompt("Total external budget", default="150.0"))
    except Exception:
        total_budget = 150.0
    # Exports
    export_moxfield = typer.prompt("Write Moxfield list to path (optional)", default="") or None
    export_archidekt = typer.prompt("Write Archidekt CSV to path (optional)", default="") or None
    output = (
        typer.prompt(
            "Write deck CSV (Name, Source, Category, Reason) to path (optional)", default=""
        )
        or None
    )
    # Run build-deck using gathered inputs
    build_deck(
        commander_name=commander_name,
        scryfall_id=scryfall_id,
        library_csv=library_csv,
        extra_library_csv=extra_library_csv,
        budget_per_card=budget_per_card,
        total_budget=total_budget,
        ci_strict=True,
        output=output,
        legal_commander_only=False,
        lands_gu_only=True,
        prefer_owned_analogs=True,
        export_moxfield=export_moxfield,
        export_archidekt=export_archidekt,
        min_green_sources=15,
        min_blue_sources=15,
        max_tapped_lands=18,
        max_colorless_lands=7,
        avoid_tags=avoid_tags,
        target_curve=None,
        curve_default_ezuri=False,
        curve_preset=None,
        curve_preset_file=None,
        extra_terms=extra_terms,
        include_names=include_names,
    )


if __name__ == "__main__":
    app()
