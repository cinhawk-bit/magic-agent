import json
from typing import Any, Optional

import typer

from ..rag import generate_answer
from ..utils import search_scryfall

presets = typer.Typer(help="Convenience presets for rules and Scryfall searches")


@presets.command(name="preset-gu-experience")
def preset_gu_experience(
    max_results: int = typer.Option(50, "--max-results", help="Max results to return"),
):
    """GU cards whose oracle text mentions experience counters."""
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


@presets.command(name="preset-gu-plus1")
def preset_gu_plus1(
    max_results: int = typer.Option(50, "--max-results", help="Max results to return"),
):
    """GU cards whose oracle text mentions +1/+1 counters."""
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


@presets.command(name="preset-gu-plus1-budget")
def preset_gu_plus1_budget(
    max_results: int = typer.Option(12, "--max-results", help="Max results to return"),
    mv_max: int = typer.Option(4, "--mv-max", help="Max mana value (default: 4)"),
    usd_max: Optional[float] = typer.Option(5.0, "--usd-max", help="Max USD price (default: 5.0)"),
    ci: str = typer.Option("GU", "--ci", help="Color identity filter (default: GU)"),
    legal: str = typer.Option("commander", "--legal", help="Legality format (default: commander)"),
    types: str = typer.Option(
        "creature", "--types", help="Comma-separated types (default: creature)"
    ),
    prompt: str = typer.Option(
        "List budget GU +1/+1 counter creators (low curve) and explain how they start/scale counters.",
        help="Prompt used to synthesize a concise summary",
    ),
):
    """Preset: GU, commander-legal +1/+1 counter creators (low-curve creatures, default MV <=4)."""
    query_parts = [
        '((oracle:"+1/+1 counter" OR oracle:"+1/+1 counters" OR o:"put a +1/+1 counter" OR o:"enters with a +1/+1 counter"))',
        f"id<={ci}" if ci else "",
        f"legal:{legal}" if legal else "",
        f"mv<={mv_max}",
    ]
    if types:
        for t in [x.strip() for x in types.split(",") if x.strip()]:
            query_parts.append(f"t:{t}")
    if usd_max is not None:
        query_parts.append(f"usd<={usd_max}")
    query = " ".join([p for p in query_parts if p])
    cards = search_scryfall(query, max_results=max_results)
    if not cards:
        typer.echo("No cards found for the preset.")
        raise typer.Exit(code=1)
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


@presets.command(name="preset-rules-sba-combat")
def preset_rules_sba_combat(
    prompt: str = typer.Option(
        "Explain state-based actions after combat damage: lethal damage, deathtouch interactions, and when triggers occur.",
        help="Prompt used to synthesize a concise rules summary",
    ),
    rules_index: str = typer.Option("rules", help="Rules index name"),
    top_k: int = typer.Option(8, help="Max chunks to retrieve"),
    alpha: float = typer.Option(0.3, help="Hybrid weight: 1.0=vector-only, 0.0=keywords-only"),
):
    """Summarize rules on state-based actions after combat damage."""
    from ..rag import retrieve

    docs = retrieve(
        query="state-based actions combat damage lethal deathtouch triggers",
        top_k=top_k,
        index_name=rules_index,
        keywords=["state-based actions", "combat damage"],
        alpha=alpha,
        phrase_terms=["state-based actions", "combat damage"],
        require_any_tags=["state-based actions", "combat damage"],
    )
    if not docs:
        typer.echo("No matching rules chunks found for SBAs and combat damage.")
        raise typer.Exit(code=1)
    context_chunks: list[str] = []
    citations: list[str] = []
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


@presets.command(name="preset-gu-proliferate")
def preset_gu_proliferate(
    max_results: int = typer.Option(50, "--max-results", help="Max results to return"),
):
    """GU cards whose oracle text mentions proliferate."""
    query = 'oracle:"proliferate" id<=GU'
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


@presets.command(name="preset-gu-proliferate-budget")
def preset_gu_proliferate_budget(
    max_results: int = typer.Option(12, "--max-results", help="Max results to return"),
    mv_max: int = typer.Option(3, "--mv-max", help="Max mana value (default: 3)"),
    usd_max: Optional[float] = typer.Option(5.0, "--usd-max", help="Max USD price (default: 5.0)"),
    ci: str = typer.Option("GU", "--ci", help="Color identity filter (default: GU)"),
    legal: str = typer.Option("commander", "--legal", help="Legality format (default: commander)"),
    types: str = typer.Option(
        "creature", "--types", help="Comma-separated types (default: creature)"
    ),
    prompt: str = typer.Option(
        "List budget GU proliferate enablers (CMC <=3, <=$5) and explain how they advance +1/+1 counters.",
        help="Prompt used to synthesize a concise summary",
    ),
):
    """Preset: GU, commander-legal proliferate enablers (defaults: MV <=3, USD <=5, creatures)."""
    qparts: list[str] = [
        'oracle:"proliferate"',
        f"id<={ci}" if ci else "",
        f"legal:{legal}" if legal else "",
        f"mv<={mv_max}",
    ]
    if types:
        for t in [x.strip() for x in types.split(",") if x.strip()]:
            qparts.append(f"t:{t}")
    if usd_max is not None:
        qparts.append(f"usd<={usd_max}")
    query = " ".join([p for p in qparts if p])
    cards = search_scryfall(query, max_results=max_results)
    if not cards:
        typer.echo("No cards found for the preset.")
        raise typer.Exit(code=1)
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


@presets.command(name="preset-gu-counters-toolkit")
def preset_gu_counters_toolkit(
    max_per: int = typer.Option(20, "--max-per", help="Max results per category"),
    prompt: str = typer.Option(
        "Summarize GU counters toolkit: group by Experience engines, +1/+1 creators/payoffs, and Proliferate enablers. Recommend 6-8 staples and explain synergy lines.",
        help="Prompt to synthesize the summary",
    ),
):
    """Combined preset: GU Experience, +1/+1 counters, and proliferate."""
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
