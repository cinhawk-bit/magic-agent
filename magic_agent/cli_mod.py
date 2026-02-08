import typer

from .commands.airtable import airtable as airtable_app
from .commands.basics import basics as basics_app
from .commands.chat import chat as chat_app
from .commands.ingest import ingest as ingest_app
from .commands.presets import presets as presets_app
from .commands.rules import rules as rules_app
from .commands.agent import agent as agent_app

# Modular CLI entrypoint that wires subcommand apps from magic_agent.commands
mod = typer.Typer(help="Magic Agent CLI (modular)")

mod.add_typer(basics_app, name="basics")
mod.add_typer(chat_app, name="chat")
mod.add_typer(rules_app, name="rules")
mod.add_typer(ingest_app, name="ingest")
mod.add_typer(presets_app, name="presets")
mod.add_typer(airtable_app, name="airtable")
mod.add_typer(agent_app, name="agent")

if __name__ == "__main__":
    mod()
