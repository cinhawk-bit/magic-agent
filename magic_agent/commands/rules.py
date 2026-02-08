from typing import Any, Optional

import typer

from ..errors import NO_NARROWED_CONTEXT_MSG, NO_RULES_CONTEXT_MSG
from ..rag import generate_answer

rules = typer.Typer(help="Rules lookup and Q&A")


@rules.command(name="lookup-rule")
def lookup_rule(
    rule_id: str = typer.Argument(..., help="Rule number to look up (e.g., 903.4)"),
    rules_index: str = typer.Option("rules", "--rules-index", help="Rules index name"),
    top_k: int = typer.Option(3, "--top-k", help="Max chunks to return"),
    hybrid: bool = typer.Option(False, "--hybrid", help="Use hybrid (dense+sparse) retrieval when available"),
    alpha: float = typer.Option(0.5, "--alpha", help="Hybrid weight (0..1); higher favors dense"),
):
    """Lookup a rule by number and print matching chunks with metadata."""
    from ..rag import retrieve

    docs = retrieve(
        query=rule_id,
        top_k=top_k,
        index_name=rules_index,
        keywords=[rule_id],
        alpha=0.2,
        hybrid=hybrid,
        hybrid_alpha=alpha,
        phrase_terms=[rule_id],
    )
    if not docs:
        typer.echo("No matching rule chunks found.")
        raise typer.Exit(code=1)
    # Structured JSON output per match with rich metadata
    out: list[dict[str, Any]] = []
    import re
    rule_pat = re.compile(r"\b(\d{3}\.\d+[a-z]?)\b")
    for d in docs:
        m: dict[str, Any] = d.get("metadata", {}) or {}
        rid = m.get("rule_id") or m.get("Rule ID") or ""
        sec = m.get("section") or m.get("Section") or ""
        hdr = m.get("header") or m.get("Title") or ""
        src = m.get("source") or ""
        part = m.get("part") or ""
        part_title = m.get("part_title") or ""
        chunk_idx = m.get("chunk") if m.get("chunk") is not None else ""
        # Fallback: extract a rule-like token from text if metadata missing
        if not rid:
            txt = d.get("text", "") or ""
            m_rule = rule_pat.search(txt)
            if m_rule:
                rid = m_rule.group(1)
        out.append(
            {
                "id": d.get("id"),
                "score": d.get("score"),
                "rule_id": rid,
                "section": sec,
                "header": hdr,
                "source": src,
                "chunk": chunk_idx,
                "part": part,
                "part_title": part_title,
                "text": d.get("text", ""),
            }
        )
    import json
    typer.echo(json.dumps(out, ensure_ascii=False, indent=2))


@rules.command(name="ask-rules-two-pass")
def ask_rules_two_pass(
    prompt: str = typer.Option(..., "--prompt", help="Your rules question for the agent"),
    tags: Optional[str] = typer.Option(
        None,
        "--tags",
        help="Comma-separated tags to focus first pass (e.g., 'commander,color identity,deck construction')",
    ),
    terms: Optional[str] = typer.Option(
        None,
        "--terms",
        help="Comma-separated phrases/keywords to bias retrieval (e.g., 'color identity,mana symbols')",
    ),
    rule_ids: Optional[str] = typer.Option(
        None, "--rule-ids", help="Comma-separated rule numbers to prefer (e.g., '903.4,903.5')"
    ),
    rules_index: str = typer.Option("rules", "--rules-index", help="Rules index name"),
    top_k_first: int = typer.Option(8, "--top-k-first", help="Max chunks for first pass"),
    top_k_second: int = typer.Option(6, "--top-k-second", help="Max chunks for second pass"),
    alpha_first: float = typer.Option(0.5, "--alpha-first", help="Hybrid weight for first pass"),
    alpha_second: float = typer.Option(0.2, "--alpha-second", help="Hybrid weight for second pass"),
    hybrid: bool = typer.Option(False, "--hybrid", help="Use hybrid (dense+sparse) retrieval when available"),
):
    """Two-pass rules query: filter by tags, then narrow by rule numbers/phrases for tighter citations."""
    from ..rag import retrieve

    # Parse inputs
    tag_list = [t.strip().lower() for t in (tags.split(",") if tags else []) if t.strip()]
    term_list = [p.strip() for p in (terms.split(",") if terms else []) if p.strip()]
    rid_list = [r.strip() for r in (rule_ids.split(",") if rule_ids else []) if r.strip()]

    # First pass: focus on tags and phrases
    q1 = " ".join(term_list) if term_list else prompt
    docs1 = retrieve(
        query=q1,
        top_k=top_k_first,
        index_name=rules_index,
        keywords=(term_list if term_list else None),
        alpha=alpha_first,
        hybrid=hybrid,
        hybrid_alpha=alpha_first,
        phrase_terms=(term_list if term_list else None),
        require_any_tags=(tag_list if tag_list else None),
    )
    if not docs1:
        # Fallback: try prompt without tag filter
        docs1 = retrieve(
            query=prompt,
            top_k=top_k_first,
            index_name=rules_index,
            keywords=(term_list if term_list else None),
            alpha=alpha_first,
            hybrid=hybrid,
            hybrid_alpha=alpha_first,
            phrase_terms=(term_list if term_list else None),
        )
    if not docs1:
        typer.echo(NO_RULES_CONTEXT_MSG)
        raise typer.Exit(code=1)

    # Collect candidate rule_ids from metadata
    candidate_rids: list[str] = list(rid_list)
    for d in docs1:
        m = d.get("metadata", {}) or {}
        rid = m.get("rule_id") or m.get("Rule ID") or ""
        if rid and rid not in candidate_rids:
            candidate_rids.append(rid)
    # Second pass: narrow by candidate rule IDs or phrases
    if candidate_rids:
        q2 = " ".join(candidate_rids)
        docs2 = retrieve(
            query=q2,
            top_k=top_k_second,
            index_name=rules_index,
            keywords=candidate_rids,
            alpha=alpha_second,
            hybrid=hybrid,
            hybrid_alpha=alpha_second,
            phrase_terms=candidate_rids,
        )
    else:
        q2 = " ".join(term_list) if term_list else prompt
        docs2 = retrieve(
            query=q2,
            top_k=top_k_second,
            index_name=rules_index,
            keywords=(term_list if term_list else None),
            alpha=alpha_second,
            hybrid=hybrid,
            hybrid_alpha=alpha_second,
            phrase_terms=(term_list if term_list else None),
        )
    if not docs2:
        typer.echo(NO_NARROWED_CONTEXT_MSG)
        raise typer.Exit(code=1)

    # Build context and synthesize answer
    context_chunks: list[str] = []
    citations: list[str] = []
    for d in docs2:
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
        text = d.get("text", "")
        chunk = f"{header}\n{text}" if header else text
        context_chunks.append(chunk)
        title = hdr or sec
        if rid or title:
            citations.append(" - " + ", ".join([x for x in [rid, title] if x]))

    answer = generate_answer(prompt, context_chunks, history=None)
    typer.echo(answer)
    if citations:
        typer.echo("\nCitations:")
        for c in citations:
            typer.echo(c)


@rules.command(name="quote-rule")
def quote_rule(
    rule_id: str = typer.Argument(..., help="Rule number to quote (e.g., 903.4)"),
    section: Optional[str] = typer.Option(
        None, "--section", help="Optional section to refine (e.g., 903)"
    ),
    rules_index: str = typer.Option("rules", "--rules-index", help="Rules index name"),
    top_k: int = typer.Option(3, "--top-k", help="Max chunks to search"),
    hybrid: bool = typer.Option(False, "--hybrid", help="Use hybrid (dense+sparse) retrieval when available"),
    alpha: float = typer.Option(0.5, "--alpha", help="Hybrid weight (0..1); higher favors dense"),
):
    """Print the most precise chunk for a given rule number with metadata header."""
    from ..rag import retrieve

    kws = [rule_id]
    if section:
        kws.append(section)
    docs = retrieve(
        query=rule_id,
        top_k=top_k,
        index_name=rules_index,
        keywords=kws,
        alpha=0.2,
        hybrid=hybrid,
        hybrid_alpha=alpha,
        phrase_terms=[rule_id],
    )
    if not docs:
        typer.echo("No matching rule chunks found.")
        raise typer.Exit(code=1)
    # Prefer exact metadata match on rule_id
    best = None
    for d in docs:
        m: dict[str, Any] = d.get("metadata", {}) or {}
        rid = (m.get("rule_id") or m.get("Rule ID") or "").strip()
        if rid == rule_id:
            best = d
            break
    if best is None:
        best = docs[0]
    m: dict[str, Any] = best.get("metadata", {}) or {}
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
    typer.echo(best.get("text", ""))


@rules.command(name="pinecone-health")
def pinecone_health(
    rules_index: str = typer.Option("rules", "--rules-index", help="Rules namespace (Pinecone)"),
    probe: Optional[str] = typer.Option(None, "--probe", help="Probe text (default: 'rules')"),
    top_k: int = typer.Option(3, "--top-k", help="Max items to fetch for health check"),
    hybrid: bool = typer.Option(False, "--hybrid", help="Use hybrid (dense+sparse) retrieval when available"),
    alpha: float = typer.Option(0.5, "--alpha", help="Hybrid weight (0..1); higher favors dense"),
):
    """Check Pinecone configuration and run a simple query against the rules namespace.

    Prints match count and top items' basic metadata.
    """
    import os
    api_key = os.environ.get("PINECONE_API_KEY")
    host = os.environ.get("PINECONE_INDEX_HOST")
    if not api_key or not host:
        typer.echo("Pinecone not configured: set PINECONE_API_KEY and PINECONE_INDEX_HOST.")
        raise typer.Exit(code=1)
    q = probe or "rules"
    from ..rag import retrieve
    docs = retrieve(
        query=q,
        top_k=top_k,
        index_name=rules_index,
        keywords=[q],
        alpha=0.2,
        hybrid=hybrid,
        hybrid_alpha=alpha,
        phrase_terms=[q],
    )
    def _meta(d: dict[str, Any]) -> dict[str, Any]:
        m = d.get("metadata", {}) or {}
        return {
            "rule_id": m.get("rule_id") or m.get("Rule ID"),
            "section": m.get("section") or m.get("Section"),
            "header": m.get("header") or m.get("Title"),
            "source": m.get("source"),
            "chunk": m.get("chunk"),
        }
    out = {
        "configured": True,
        "host": host,
        "namespace": rules_index,
        "match_count": len(docs),
        "top": [
            {
                "id": d.get("id"),
                "score": d.get("score"),
                "meta": _meta(d),
                "text_preview": (d.get("text") or "")[:200],
            }
            for d in docs
        ],
    }
    import json
    typer.echo(json.dumps(out, ensure_ascii=False, indent=2))


@rules.command(name="pinecone-stats")
def pinecone_stats():
    """Describe Pinecone index stats: namespace counts and dimensions."""
    import os, json
    api_key = os.environ.get("PINECONE_API_KEY")
    host = os.environ.get("PINECONE_INDEX_HOST")
    if not api_key or not host:
        typer.echo("Pinecone not configured: set PINECONE_API_KEY and PINECONE_INDEX_HOST.")
        raise typer.Exit(code=1)
    url = f"https://{host}/describe_index_stats"
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Api-Key": api_key,
    }
    from urllib.request import Request, urlopen
    req = Request(url, data=json.dumps({}).encode("utf-8"), headers=headers, method="POST")
    try:
        with urlopen(req, timeout=30) as resp:
            data = resp.read().decode("utf-8")
            obj = json.loads(data)
    except Exception as e:
        typer.echo(f"Failed to describe index stats: {e}")
        raise typer.Exit(code=1)
    typer.echo(json.dumps(obj, ensure_ascii=False, indent=2))
