from __future__ import annotations

from collections.abc import Callable
from typing import Any

# Reuse internal building blocks rather than CLI wrappers
from .rag import generate_answer, retrieve
from .utils import fetch_scryfall_card, search_scryfall


def tool_ask_rules_two_pass(
    prompt: str,
    tags: list[str] | None = None,
    terms: list[str] | None = None,
    rule_ids: list[str] | None = None,
    rules_index: str = "rules",
    top_k_first: int = 8,
    top_k_second: int = 6,
    alpha_first: float = 0.5,
    alpha_second: float = 0.2,
) -> dict[str, Any]:
    """Two-pass rules query: filter by tags, then narrow by rule numbers/phrases.

    Returns: { answer, citations: [str], context: [str] }
    """
    tag_list = [t.strip().lower() for t in (tags or []) if t and t.strip()]
    term_list = [p.strip() for p in (terms or []) if p and p.strip()]
    rid_list = [r.strip() for r in (rule_ids or []) if r and r.strip()]

    q1 = " ".join(term_list) if term_list else prompt
    docs1 = retrieve(
        query=q1,
        top_k=top_k_first,
        index_name=rules_index,
        keywords=(term_list if term_list else None),
        alpha=alpha_first,
        phrase_terms=(term_list if term_list else None),
        require_any_tags=(tag_list if tag_list else None),
    )
    if not docs1:
        docs1 = retrieve(
            query=prompt,
            top_k=top_k_first,
            index_name=rules_index,
            keywords=(term_list if term_list else None),
            alpha=alpha_first,
            phrase_terms=(term_list if term_list else None),
        )
    if not docs1:
        return {"answer": "", "citations": [], "context": []}

    candidate_rids: list[str] = list(rid_list)
    for d in docs1:
        m = d.get("metadata", {}) or {}
        rid = m.get("rule_id") or m.get("Rule ID") or ""
        if rid and rid not in candidate_rids:
            candidate_rids.append(rid)

    if candidate_rids:
        q2 = " ".join(candidate_rids)
        docs2 = retrieve(
            query=q2,
            top_k=top_k_second,
            index_name=rules_index,
            keywords=candidate_rids,
            alpha=alpha_second,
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
            phrase_terms=(term_list if term_list else None),
        )
    if not docs2:
        return {"answer": "", "citations": [], "context": []}

    context_chunks: list[str] = []
    citations: list[str] = []
    for d in docs2:
        m = d.get("metadata", {}) or {}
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
    return {"answer": answer, "citations": citations, "context": context_chunks}


def tool_quote_rule(
    rule_id: str,
    section: str | None = None,
    rules_index: str = "rules",
    top_k: int = 3,
) -> dict[str, Any]:
    """Return the most precise chunk for a given rule."""
    kws = [rule_id]
    if section:
        kws.append(section)
    docs = retrieve(
        query=rule_id,
        top_k=top_k,
        index_name=rules_index,
        keywords=kws,
        alpha=0.2,
        phrase_terms=[rule_id],
    )
    if not docs:
        return {"header": "", "text": ""}
    best = None
    for d in docs:
        m = d.get("metadata", {}) or {}
        rid = (m.get("rule_id") or m.get("Rule ID") or "").strip()
        if rid == rule_id:
            best = d
            break
    if best is None:
        best = docs[0]
    m = best.get("metadata", {}) or {}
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
    return {"header": header, "text": best.get("text", "")}


def tool_preset_rules_sba_combat(
    prompt: str = (
        "Explain state-based actions after combat damage: lethal damage, deathtouch interactions, and when triggers occur."
    ),
    rules_index: str = "rules",
    top_k: int = 8,
    alpha: float = 0.3,
) -> dict[str, Any]:
    """Preset: SBAs after combat damage summary with citations."""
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
        return {"answer": "", "citations": [], "context": []}
    context_chunks: list[str] = []
    citations: list[str] = []
    for d in docs:
        m = d.get("metadata", {}) or {}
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
    return {"answer": answer, "citations": citations, "context": context_chunks}


def tool_check_commander_legality(
    commander_name: str | None = None,
    commander_id: str | None = None,
    card_name: str | None = None,
    card_id: str | None = None,
    rules_index: str = "rules",
    max_rules: int = 4,
) -> dict[str, Any]:
    """Structured legality by color identity with citations."""
    if not commander_name and not commander_id:
        return {"error": "Provide commander_name or commander_id"}
    if not card_name and not card_id:
        return {"error": "Provide card_name or card_id"}
    cmd = fetch_scryfall_card(scryfall_id=commander_id, name=commander_name)
    crd = fetch_scryfall_card(scryfall_id=card_id, name=card_name)
    if not cmd or not crd:
        return {"error": "Commander or card not found"}

    def ci_letters(obj: dict[str, Any] | None) -> str:
        if not obj:
            return ""
        arr = obj.get("color_identity") or []
        try:
            return "".join([x for x in arr if x in {"W", "U", "B", "R", "G"}])
        except Exception:
            return ""

    cmd_ci = ci_letters(cmd)
    crd_ci = ci_letters(crd)
    legal = all(c in cmd_ci for c in crd_ci)

    docs = retrieve(
        query="commander color identity deck construction mana symbols color indicator characteristic-defining abilities",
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
    citations: list[str] = []
    for d in docs[:max_rules]:
        m = d.get("metadata", {}) or {}
        rid = m.get("rule_id") or m.get("Rule ID") or ""
        sec = m.get("section") or m.get("Section") or ""
        hdr = m.get("header") or m.get("Title") or ""
        title = hdr or sec
        if rid or title:
            citations.append(" - " + ", ".join([x for x in [rid, title] if x]))
    if not citations:
        citations = [
            " - 903.4, Commander — Color identity",
            " - 903.5, Commander — Deck construction",
        ]

    verdict = "Legal in this Commander deck." if legal else "Not legal in this Commander deck."
    reason = (
        f"Your commander’s color identity is {cmd_ci or 'unknown'}, but the card’s color identity is {crd_ci or 'unknown'}. "
        "Commander rules require every card’s color identity to be contained within the commander’s color identity (see citations)."
    )
    checks = "Check the card for: mana symbols in mana cost and rules text; any color indicator; characteristic-defining abilities that set color."
    fixes = "Fix options: choose a commander whose color identity includes the card’s colors, or replace the card with one that fits the commander’s color identity."
    return {
        "verdict": verdict,
        "reason": reason,
        "checks": checks,
        "fixes": fixes,
        "citations": citations,
        "commander": {"name": cmd.get("name"), "ci": cmd_ci},
        "card": {"name": crd.get("name"), "ci": crd_ci},
    }


def tool_scryfall_search(query: str, max_results: int = 40) -> list[dict[str, Any]]:
    """Lightweight Scryfall search tool."""
    cards = search_scryfall(query, max_results=max_results)
    return [
        {
            "id": c.get("id"),
            "name": c.get("name"),
            "type_line": c.get("type_line"),
            "oracle_text": c.get("oracle_text"),
            "api_uri": c.get("uri"),
        }
        for c in cards
    ]


def tool_ask_scryfall(
    prompt: str,
    query: str | None = None,
    phrases: list[str] | None = None,
    mode: str = "any",
    ci: str | None = None,
    legal: str | None = None,
    usd_max: float | None = None,
    mv_max: float | None = None,
    types: list[str] | None = None,
    keywords: list[str] | None = None,
    max_results: int = 20,
) -> dict[str, Any]:
    """Search Scryfall, synthesize an answer, and return compact sources."""
    if not query:
        qparts: list[str] = []
        terms: list[str] = [p for p in (phrases or []) if p]
        if terms:
            if (mode or "any").strip().lower() == "all":
                for t in terms:
                    qparts.append(f'oracle:"{t}"')
            else:
                group = " OR ".join([f'oracle:"{t}"' for t in terms])
                qparts.append(f"({group})")
        if types:
            for t in types:
                if t:
                    qparts.append(f"t:{t}")
        if keywords:
            for k in keywords:
                if k:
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
            return {"answer": "", "sources": []}
    cards = search_scryfall(query, max_results=max_results)
    if not cards:
        return {"answer": "No cards found for the given Scryfall query.", "sources": []}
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
    sources = [
        {"name": c.get("name"), "type_line": c.get("type_line"), "api_uri": c.get("uri")}
        for c in cards
    ]
    return {"answer": answer, "sources": sources}


def tool_preset_gu_experience(max_results: int = 50) -> list[dict[str, Any]]:
    cards = search_scryfall(
        '(oracle:"experience counter" OR oracle:"experience counters") id<=GU',
        max_results=max_results,
    )
    return [
        {
            "id": c.get("id"),
            "name": c.get("name"),
            "type_line": c.get("type_line"),
            "oracle_text": c.get("oracle_text"),
            "api_uri": c.get("uri"),
        }
        for c in cards
    ]


def tool_preset_gu_plus1(max_results: int = 50) -> list[dict[str, Any]]:
    cards = search_scryfall('oracle:"+1/+1 counter" id<=GU', max_results=max_results)
    return [
        {
            "id": c.get("id"),
            "name": c.get("name"),
            "type_line": c.get("type_line"),
            "oracle_text": c.get("oracle_text"),
            "api_uri": c.get("uri"),
        }
        for c in cards
    ]


def tool_preset_gu_proliferate(max_results: int = 50) -> list[dict[str, Any]]:
    cards = search_scryfall('oracle:"proliferate" id<=GU', max_results=max_results)
    return [
        {
            "id": c.get("id"),
            "name": c.get("name"),
            "type_line": c.get("type_line"),
            "oracle_text": c.get("oracle_text"),
            "api_uri": c.get("uri"),
        }
        for c in cards
    ]


# Minimal registry for chat agent use
TOOL_REGISTRY: dict[str, dict[str, Any]] = {
    "ask_rules_two_pass": {
        "func": tool_ask_rules_two_pass,
        "description": "Two-pass rules query: tags first, then rule_id narrowing.",
    },
    "quote_rule": {
        "func": tool_quote_rule,
        "description": "Return the most precise chunk for a given rule_id.",
    },
    "preset_rules_sba_combat": {
        "func": tool_preset_rules_sba_combat,
        "description": "Summarize SBAs after combat damage with citations.",
    },
    "check_commander_legality": {
        "func": tool_check_commander_legality,
        "description": "Commander legality by color identity with citations.",
    },
    "scryfall_search": {
        "func": tool_scryfall_search,
        "description": "Lightweight Scryfall search returning compact card info.",
    },
    "ask_scryfall": {
        "func": tool_ask_scryfall,
        "description": "Search Scryfall, synthesize answer, return compact sources.",
    },
    "preset_gu_experience": {
        "func": tool_preset_gu_experience,
        "description": "GU cards mentioning experience counters.",
    },
    "preset_gu_plus1": {
        "func": tool_preset_gu_plus1,
        "description": "GU cards mentioning +1/+1 counters.",
    },
    "preset_gu_proliferate": {
        "func": tool_preset_gu_proliferate,
        "description": "GU cards mentioning proliferate.",
    },
}


def list_tools() -> dict[str, dict[str, Any]]:
    """Return registry for discovery."""
    return {k: {"description": v.get("description", "")} for k, v in TOOL_REGISTRY.items()}


def call_tool(name: str, **kwargs) -> Any:
    """Call a registered tool by name with kwargs."""
    entry = TOOL_REGISTRY.get(name)
    if not entry:
        raise KeyError(f"Unknown tool: {name}")
    func: Callable[..., Any] = entry["func"]
    return func(**kwargs)
