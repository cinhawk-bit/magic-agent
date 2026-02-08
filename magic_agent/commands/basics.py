from pathlib import Path

from typing import Optional

import typer

basics = typer.Typer(help="Basic setup and model checks")


@basics.command(name="set-api-key")
def set_api_key(
    openai_api_key: Optional[str] = typer.Option(
        None,
        "--openai-api-key",
        prompt=True,
        hide_input=True,
        help="OpenAI API key to store in .env",
    ),
    openai_base_url: Optional[str] = typer.Option(
        None, "--openai-base-url", help="Optional custom OpenAI base URL"
    ),
    llm_model: Optional[str] = typer.Option(
        None, "--llm-model", help="Optional default LLM model (e.g., 'gpt-4o-mini')"
    ),
    airtable_api_key: Optional[str] = typer.Option(
        None, "--airtable-api-key", help="Airtable Personal Access Token (AIRTABLE_API_KEY)"
    ),
    airtable_base_id: Optional[str] = typer.Option(
        None, "--airtable-base-id", help="Default Airtable Base ID (AIRTABLE_BASE_ID)"
    ),
):
    root = Path(__file__).resolve().parent.parent
    env_path = root / ".env"
    lines: list[str] = []
    if env_path.exists():
        try:
            with open(env_path, encoding="utf-8") as fh:
                lines = fh.read().splitlines()
        except Exception:
            lines = []

    def set_line(key: str, value: Optional[str]):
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
    try:
        with open(env_path, "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + ("\n" if lines else ""))
        typer.echo(f"Wrote settings to {env_path}")
    except Exception as e:
        typer.echo(f"Failed to write .env: {e}")
        raise typer.Exit(code=1) from e


@basics.command(name="check-model")
def check_model(
    try_chat: bool = typer.Option(
        True, "--try-chat", help="Test chat completion with configured LLM model"
    ),
    try_embedding: bool = typer.Option(
        True, "--try-embedding", help="Test embedding backend (OpenAI or Sentence-Transformers)"
    ),
):
    from ..config import get_settings
    from ..store import get_backend

    settings = get_settings()

    if try_chat:
        try:
            from openai import OpenAI

            client = OpenAI(base_url=settings.openai_base_url, api_key=settings.openai_api_key)
            messages = [
                {"role": "system", "content": "You are a brief assistant."},
                {"role": "user", "content": "Ping"},
            ]
            completion = client.chat.completions.create(model=settings.llm_model, messages=messages)  # type: ignore[arg-type]
            ok = bool(getattr(completion, "choices", None))
            if ok:
                typer.echo(f"Chat model OK: {settings.llm_model}")
            else:
                typer.echo("Chat returned no choices; model may be unavailable.")
                raise typer.Exit(code=1)
        except Exception as e:
            typer.echo(f"Chat model check failed: {e}")
            raise typer.Exit(code=1) from e

    if try_embedding:
        try:
            backend = get_backend()
            emb = backend.embed_texts(["Ping"])  # type: ignore[attr-defined]
            shape = getattr(emb, "shape", None)
            if not shape or len(shape) != 2 or shape[0] < 1:
                typer.echo(f"Unexpected embedding shape: {shape}")
                raise typer.Exit(code=1)
            typer.echo("Embedding backend OK")
        except Exception as e:
            typer.echo(f"Embedding check failed: {e}")
            raise typer.Exit(code=1) from e

    typer.echo("Model checks passed.")
