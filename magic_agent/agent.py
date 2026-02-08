from __future__ import annotations

from typing import Any, Protocol, TypedDict, cast

from .rag import answer_question as _answer_question
from .tools_api import call_tool as _call_tool
from .tools_api import list_tools as _list_tools


# Structured result from RAG
class SourceMeta(TypedDict):
    source: str
    chunk: int


class Source(TypedDict):
    metadata: SourceMeta


class AnswerResult(TypedDict, total=False):
    answer: str
    sources: list[Source]


# Protocol for the imported function (optional but helps Pyright)
class AnswerQuestionFn(Protocol):
    def __call__(
        self,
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
    ) -> AnswerResult: ...


def ask_agent(
    question: str,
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
) -> AnswerResult:
    """Agent wrapper around the RAG pipeline with optional hybrid retrieval options and chat history."""
    res = cast(
        AnswerResult,
        cast(AnswerQuestionFn, _answer_question)(
            question,
            top_k=top_k,
            index_name=index_name,
            colors=colors,
            keywords=keywords,
            alpha=alpha,
            history=history,
            phrase_terms=phrase_terms,
            phrase_boost_weight=phrase_boost_weight,
            require_signals_sources=require_signals_sources,
            require_signals_payoffs=require_signals_payoffs,
            signals_boost_weight=signals_boost_weight,
            require_tags=require_tags,
            tags_boost_weight=tags_boost_weight,
            require_any_tags=require_any_tags,
            any_tags_boost_weight=any_tags_boost_weight,
        ),
    )
    return res


def list_chat_tools() -> dict[str, str]:
    """Return a lightweight map of available tool names to descriptions for chat UIs."""
    return cast(dict[str, str], _list_tools())


def call_chat_tool(name: str, **kwargs: Any) -> dict[str, Any]:
    """Invoke a registered tool by name. Returns tool-specific JSON-like dicts."""
    return cast(dict[str, Any], _call_tool(name, **kwargs))


def route_chat_intent(question: str) -> dict[str, Any] | None:
    """Basic NL → tool routing based on keywords. Returns tool result or None."""
    import re

    qlow = (question or "").lower()
    m = re.search(r"\b(\d{3,4}\.\d+)(?!\S)", qlow)
    if m:
        rid = m.group(1)
        return call_chat_tool("quote_rule", rule_id=rid)

    if ("state-based actions" in qlow) or ("combat damage" in qlow):
        return call_chat_tool("preset_rules_sba_combat")

    if ("proliferate" in qlow) and ("gu" in qlow or "simic" in qlow):
        return call_chat_tool(
            "ask_scryfall",
            prompt=question,
            phrases=["proliferate"],
            ci="GU",
            max_results=12,
        )

    if ("+1/+1" in qlow or "+1/+1 counter" in qlow or "plus 1" in qlow) and (
        "gu" in qlow or "simic" in qlow
    ):
        return call_chat_tool(
            "ask_scryfall",
            prompt=question,
            phrases=["+1/+1 counter"],
            ci="GU",
            max_results=12,
        )

    return None


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Ask the Magic Agent (argparse entry point)")
    parser.add_argument("--q", type=str, required=True, help="Your question")
    parser.add_argument(
        "--top-k",
        type=int,
        default=None,
        help="How many chunks to retrieve (defaults to settings TOP_K)",
    )
    parser.add_argument(
        "--colors", type=str, default=None, help="Filter by commander color identity, e.g., 'GU'"
    )
    parser.add_argument(
        "--keywords",
        type=str,
        default=None,
        help="Comma-separated keywords to boost (hybrid search)",
    )
    parser.add_argument(
        "--index-name", type=str, default=None, help="Search within a specific sub-index name"
    )
    parser.add_argument(
        "--alpha", type=float, default=0.8, help="Hybrid weight: 1.0=vector-only, 0.0=keywords-only"
    )
    parser.add_argument(
        "--boost-terms",
        type=str,
        default=None,
        help="Comma-separated phrases to boost via oracle_text matches",
    )
    parser.add_argument(
        "--phrase-boost-weight",
        type=float,
        default=None,
        help="Override additive phrase boost weight",
    )
    args = parser.parse_args()

    kw_list: list[str] = [
        k.strip() for k in (args.keywords.split(",") if args.keywords else []) if k.strip()
    ]
    bt_list: list[str] = [
        b.strip() for b in (args.boost_terms.split(",") if args.boost_terms else []) if b.strip()
    ]

    res: AnswerResult = ask_agent(
        args.q,
        top_k=args.top_k,
        index_name=args.index_name,
        colors=args.colors,
        keywords=kw_list,
        alpha=args.alpha,
        phrase_terms=bt_list,
        phrase_boost_weight=args.phrase_boost_weight,
    )

    print("\n=== Answer ===\n")
    print(cast(str, res.get("answer", "")))

    print("\n=== Sources ===\n")
    sources: list[Source] = cast(list[Source], res.get("sources", []))
    for i, s in enumerate(sources, 1):
        src = s["metadata"]["source"]
        chunk = s["metadata"]["chunk"]
        print(f"[{i}] {src}#chunk={chunk}")
