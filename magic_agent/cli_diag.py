import typer
from typing import Annotated

from . import cli as _cli

# Diagnostic Typer app that registers command groups incrementally
# to isolate any failing option declaration causing Click's isidentifier crash.

diag = typer.Typer(help="Magic Agent Diagnostic CLI (modular registration)")

# Import original command functions from cli.py without invoking its app

# Group 1: Basics
basics = typer.Typer(help="Basic setup and model checks")


@basics.command(name="set-api-key")
def set_api_key(
    openai_api_key: str = typer.Option(
        None,
        "--openai-api-key",
        prompt=True,
        hide_input=True,
        help="OpenAI API key to store in .env",
    ),
    openai_base_url: str = typer.Option(
        None, "--openai-base-url", help="Optional custom OpenAI base URL"
    ),
    llm_model: str = typer.Option(
        None, "--llm-model", help="Optional default LLM model (e.g., 'gpt-4o-mini')"
    ),
    airtable_api_key: str = typer.Option(
        None, "--airtable-api-key", help="Airtable Personal Access Token (AIRTABLE_API_KEY)"
    ),
    airtable_base_id: str = typer.Option(
        None, "--airtable-base-id", help="Default Airtable Base ID (AIRTABLE_BASE_ID)"
    ),
):
    # Call through to existing implementation
    return _cli.set_api_key(
        openai_api_key=openai_api_key,
        openai_base_url=openai_base_url,
        llm_model=llm_model,
        airtable_api_key=airtable_api_key,
        airtable_base_id=airtable_base_id,
    )


@basics.command(name="check-model")
def check_model(
    try_chat: bool = typer.Option(
        True, "--try-chat", help="Test chat completion with configured LLM model"
    ),
    try_embedding: bool = typer.Option(
        True, "--try-embedding", help="Test embedding backend (OpenAI or Sentence-Transformers)"
    ),
):
    return _cli.check_model(try_chat=try_chat, try_embedding=try_embedding)


# Register basics first
diag.add_typer(basics, name="basics")

# Note: Additional groups will be added incrementally to isolate failures.
# Uncomment the following blocks progressively and run `python -m magic_agent.cli_diag --help`
# to determine which group triggers the Click isidentifier error.

# Group 2: Chat
chat_grp = typer.Typer(help="Chat and ask commands")
chat_grp.command(name="ask")(_cli.ask)
diag.add_typer(chat_grp, name="chat")

# Group 3: Rules (start minimal)
rules = typer.Typer(help="Rules and commander legality")
rules.command(name="lookup-rule")(_cli.lookup_rule)
if hasattr(_cli, "quote_rule"):
    rules.command(name="quote-rule")(getattr(_cli, "quote_rule"))
if hasattr(_cli, "ask_rules_two_pass"):
    rules.command(name="ask-rules-two-pass")(getattr(_cli, "ask_rules_two_pass"))
diag.add_typer(rules, name="rules")

# Group 4: Ingest & Scryfall (start minimal)
ingest = typer.Typer(help="Ingest and Scryfall search")
if hasattr(_cli, "scryfall_search_cmd"):
    ingest.command(name="scryfall-search")(getattr(_cli, "scryfall_search_cmd"))
diag.add_typer(ingest, name="ingest")

# Group 5: Presets (start with a safe few)
presets = typer.Typer(help="Preset queries and summaries")
if hasattr(_cli, "preset_gu_experience"):
    presets.command(name="preset-gu-experience")(getattr(_cli, "preset_gu_experience"))
if hasattr(_cli, "preset_gu_plus1"):
    presets.command(name="preset-gu-plus1")(getattr(_cli, "preset_gu_plus1"))
if hasattr(_cli, "preset_rules_sba_combat"):
    presets.command(name="preset-rules-sba-combat")(getattr(_cli, "preset_rules_sba_combat"))
diag.add_typer(presets, name="presets")

# Group 6: Deck & Vectorstore
# deck = typer.Typer(help="Deck building, fixing, and vectorstore ops")
# deck.command(name="build-deck")(_cli.build_deck)
# deck.command(name="deck-fix")(_cli.deck_fix)
# deck.command(name="check-synergy")(_cli.check_synergy)
# deck.command(name="chat-deck")(_cli.chat_deck)
# deck.command(name="reset-vectorstore")(_cli.reset_vectorstore)
# diag.add_typer(deck, name="deck")

@diag.command("preset-rules-sba-combat")
def preset_rules_sba_combat(
    rules_index: Annotated[str | None, typer.Option("--rules-index", help="Rules index path")] = None,
    top_k: Annotated[int | None, typer.Option("--top-k", help="Top-K results")] = None,
    alpha: Annotated[float | None, typer.Option("--alpha", help="Blend alpha 0..1")] = None,
):
    # Safely call implementation if present; otherwise echo arguments to avoid unused-parameter warnings.
    if hasattr(_cli, "preset_rules_sba_combat"):
        return getattr(_cli, "preset_rules_sba_combat")(rules_index=rules_index, top_k=top_k, alpha=alpha)
    typer.echo(f"preset_rules_sba_combat not available; rules_index={rules_index}, top_k={top_k}, alpha={alpha}")

def main() -> None:
    diag()

if __name__ == "__main__":
    main()
