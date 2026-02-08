from __future__ import annotations

from typing import Any, TypedDict

from .config import get_settings
from .store import get_backend, get_store
from .utils import build_prompt


class RetrievedItem(TypedDict):
    id: str
    text: str
    metadata: dict[str, Any]
    score: float
    rank: int


class ChatMessage(TypedDict):
    role: str
    content: str


class Answer(TypedDict):
    answer: str
    sources: list[RetrievedItem]


def retrieve(
    query: str,
    top_k: int | None = None,
    index_name: str | None = None,
    colors: str | None = None,
    keywords: list[str] | None = None,
    alpha: float = 0.8,
    hybrid: bool = False,
    hybrid_alpha: float | None = None,
    phrase_terms: list[str] | None = None,
    phrase_boost_weight: float | None = None,
    require_signals_sources: list[str] | None = None,
    require_signals_payoffs: list[str] | None = None,
    signals_boost_weight: float | None = None,
    require_tags: list[str] | None = None,
    tags_boost_weight: float | None = None,
    require_any_tags: list[str] | None = None,
    any_tags_boost_weight: float | None = None,
) -> list[RetrievedItem]:
    settings = get_settings()
    store = get_store(index_name=index_name)
    backend = get_backend()
    n_results = top_k or settings.top_k
    filters = {"colors": colors} if colors else None
    return store.query(
        query,
        backend=backend,
        top_k=n_results,
        filters=filters,
        keywords=keywords,
        alpha=alpha,
        hybrid=hybrid,
        hybrid_alpha=hybrid_alpha,
        phrase_terms=phrase_terms,
        phrase_boost_weight_override=phrase_boost_weight,
        require_signals_sources=require_signals_sources,
        require_signals_payoffs=require_signals_payoffs,
        signals_boost_weight_override=signals_boost_weight,
        require_tags=require_tags,
        tags_boost_weight_override=tags_boost_weight,
        require_any_tags=require_any_tags,
        any_tags_boost_weight_override=any_tags_boost_weight,
    )


def generate_answer(
    query: str, context_texts: list[str], history: list[ChatMessage] | None = None
) -> str:
    settings = get_settings()
    prompt = build_prompt(context_texts, query)

    if settings.openai_api_key:
        try:
            from openai import OpenAI

            client = (
                OpenAI(base_url=settings.openai_base_url, api_key=settings.openai_api_key)
                if settings.openai_base_url or settings.openai_api_key
                else OpenAI()
            )
            # Build messages with optional chat history
            messages: list[ChatMessage] = [
                {
                    "role": "system",
                    "content": "You are a helpful assistant for RAG. Prioritize provided context and be concise.",
                }
            ]
            if history:
                # Expect history as a list of {role: 'user'|'assistant', content: str}
                for m in history[-8:]:  # include last up to 8 turns for brevity
                    r = m.get("role")
                    c = m.get("content")
                    if r in {"user", "assistant"} and c:
                        messages.append({"role": r, "content": c})
            messages.append({"role": "user", "content": prompt})
            # Some models/providers accept only default parameters; omit explicit temperature
            completion = client.chat.completions.create(
                model=settings.llm_model,
                messages=messages,
            )
            return completion.choices[0].message.content or ""
        except Exception as e:
            return (
                f"LLM call failed: {e}\n\nHere are the most relevant snippets:\n\n"
                + "\n---\n".join(context_texts)
            )
    else:
        return (
            "No LLM configured (missing OPENAI_API_KEY). Here are the most relevant snippets from your library:\n\n"
            + "\n---\n".join(context_texts)
        )


def answer_question(
    query: str,
    top_k: int | None = None,
    index_name: str | None = None,
    colors: str | None = None,
    keywords: list[str] | None = None,
    alpha: float = 0.8,
    history: list[dict[str, str]] | None = None,
    phrase_terms: list[str] | None = None,
    phrase_boost_weight: float | None = None,
    require_signals_sources: list[str] | None = None,
    require_signals_payoffs: list[str] | None = None,
    signals_boost_weight: float | None = None,
    require_tags: list[str] | None = None,
    tags_boost_weight: float | None = None,
    require_any_tags: list[str] | None = None,
    any_tags_boost_weight: float | None = None,
) -> Answer:
    docs = retrieve(
        query,
        top_k=top_k,
        index_name=index_name,
        colors=colors,
        keywords=keywords,
        alpha=alpha,
        phrase_terms=phrase_terms,
        phrase_boost_weight=phrase_boost_weight,
        require_signals_sources=require_signals_sources,
        require_signals_payoffs=require_signals_payoffs,
        signals_boost_weight=signals_boost_weight,
        require_tags=require_tags,
        tags_boost_weight=tags_boost_weight,
        require_any_tags=require_any_tags,
        any_tags_boost_weight=any_tags_boost_weight,
    )
    # Build richer context by including common metadata if available (e.g., name/types/tags)
    context_texts: list[str] = []
    for d in docs:
        meta = d.get("metadata", {}) or {}
        name = meta.get("name") or meta.get("Name") or ""
        types = meta.get("types") or meta.get("Types") or ""
        tags = meta.get("tags") or meta.get("Tags") or ""
        rule_id = meta.get("rule_id") or meta.get("Rule ID") or ""
        section = meta.get("section") or meta.get("Section") or ""
        title = meta.get("Title") or meta.get("header") or ""
        scry_id = meta.get("scryfall_id") or meta.get("Scryfall ID") or ""
        color_id = meta.get("color_identity") or meta.get("Color identities") or ""
        pieces = []
        if name:
            pieces.append(f"Name: {name}")
        if types:
            pieces.append(f"Types: {types}")
        if tags:
            pieces.append(f"Tags: {tags}")
        if rule_id:
            pieces.append(f"Rule: {rule_id}")
        if section:
            pieces.append(f"Section: {section}")
        if title:
            pieces.append(f"Header: {title}")
        if scry_id:
            pieces.append(f"Scryfall ID: {scry_id}")
        if color_id:
            pieces.append(f"CI: {color_id}")
        header = " | ".join(pieces)
        if header:
            context_texts.append(f"{header}\nSnippet: {d['text']}")
        else:
            context_texts.append(d["text"])
    answer = generate_answer(query, context_texts, history=history)
    return {"answer": answer, "sources": docs}
