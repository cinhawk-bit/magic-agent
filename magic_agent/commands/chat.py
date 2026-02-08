from typing import Optional, List

import typer

from ..agent import ask_agent

chat = typer.Typer(help="Chat and Q&A commands")


@chat.command(name="ask")
def ask(
    prompt: str = typer.Argument(..., help="Your question for the agent"),
    index_name: Optional[str] = typer.Option(
        None, "--index-name", help="Sub-index to query (e.g., 'rules', 'synergy')"
    ),
    colors: Optional[str] = typer.Option(
        None, "--colors", help="Commander color identity filter (e.g., 'GU')"
    ),
    top_k: Optional[int] = typer.Option(
        None, "--top-k", help="Chunks to retrieve (defaults to settings TOP_K)"
    ),
    alpha: float = typer.Option(0.8, "--alpha", help="Hybrid weight: 1.0=vector-only, 0.0=keywords-only"),
    # Back-compat string + new list options
    keywords: Optional[str] = typer.Option(
        None, "--keywords", help="Comma-separated keyword boosts (hybrid)"
    ),
    keyword: Optional[List[str]] = typer.Option(None, "--keyword", help="Keyword boosts (repeat flag)"),
    boost_terms: Optional[str] = typer.Option(
        None, "--boost-terms", help="Comma-separated phrase boost terms for oracle_text matches"
    ),
    phrase: Optional[List[str]] = typer.Option(None, "--phrase", help="Phrase boost terms (repeat flag)"),
    phrase_boost_weight: Optional[float] = typer.Option(
        None, "--phrase-boost-weight", help="Override additive phrase boost weight"
    ),
    require_sources: Optional[str] = typer.Option(
        None,
        "--require-sources",
        help="Comma-separated required source signals (e.g., causes_opponent_life_loss,gains_life)",
    ),
    source: Optional[List[str]] = typer.Option(None, "--source", help="Required source signals (repeat flag)"),
    require_payoffs: Optional[str] = typer.Option(
        None,
        "--require-payoffs",
        help="Comma-separated required payoff signals (e.g., life_loss_trigger,drain_engine)",
    ),
    payoff: Optional[List[str]] = typer.Option(None, "--payoff", help="Required payoff signals (repeat flag)"),
    signals_boost_weight: Optional[float] = typer.Option(
        None,
        "--signals-boost-weight",
        help="Additive boost when records match requested signals (0.0 disables)",
    ),
    require_tags: Optional[str] = typer.Option(
        None,
        "--require-tags",
        help="Comma-separated required canonical tags (e.g., Drain,+1/+1 Counters)",
    ),
    tag: Optional[List[str]] = typer.Option(None, "--tag", help="Required canonical tags (repeat flag)"),
    tags_boost_weight: Optional[float] = typer.Option(
        None,
        "--tags-boost-weight",
        help="Additive boost when records match requested tags (0.0 disables)",
    ),
    require_any_tags: Optional[str] = typer.Option(
        None,
        "--require-any-tags",
        help="Comma-separated OR tags (at least one required), e.g., Tokens,Card Draw",
    ),
    any_tag: Optional[List[str]] = typer.Option(None, "--any-tag", help="OR tags (repeat flag)"),
    any_tags_boost_weight: Optional[float] = typer.Option(
        None,
        "--any-tags-boost-weight",
        help="Additive boost when records match any of the OR tags",
    ),
):
    """Non-interactive alias for chat: returns a single answer."""

    def _parse_csv_list(raw: Optional[str]) -> list[str]:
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
