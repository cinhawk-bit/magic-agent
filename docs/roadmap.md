# Roadmap / Next Steps

This file consolidates working notes to resume quickly.

See original notes in `magic_agent/NEXT_STEPS.md` (kept temporarily). This copy will become canonical.

## Start Here

- Open the wrapper and choose 42 (quick‑start) to enrich → ingest → launch chat‑tools. If you only need enrichment, choose 41.
- Enrich rules index with Commander 903.x entries to tighten legality citations.
- Run a quick `chat-auto` pass for common GU/rules prompts; note gaps to expand intent routing.
- Validate CLI flags: list‑style (`--keyword/--phrase/--avoid/...`) and legacy comma‑separated still behave identically.
- If time permits: add small CLI tests for list‑style flags and tighten lint/import order.

## What’s Left (Carry‑Over TODOs)

- Ensure `.env` has valid `OPENAI_API_KEY` and `LLM_MODEL`; fix model_not_found errors for `chat` runs.
- Wrapper script review: confirm option 2 → `chat` and option 16 → `chat-deck` routing in `magic_agent/run_magic_agent.ps1`.
- Optional typing polish: convert remaining annotations to built‑in types where applicable.
- Future enhancements: curve presets; interactive swap flow; expanded eval presets.
- Enrich rules index with Commander 903.x entries for precise legality citations.
- Expand intent routing coverage for common rules and GU synergy prompts.
- Add small CLI tests to validate list‑style flags and legacy flags across `chat`/`ask`/`deck_*`.

## Quick Resume (Windows PowerShell)

```powershell
# Activate venv
& ".\.venv\Scripts\Activate.ps1"

# Verify environment
& ".\.venv\Scripts\python.exe" -m magic_agent.check_env

# Optional: set/confirm model keys (prefer .env)
$env:OPENAI_API_KEY = "<OPENAI_API_KEY>"  # pragma: allowlist secret (example)
# $env:OPENAI_BASE_URL = "https://your-endpoint/v1"  # optional
$env:LLM_MODEL = "gpt-4o-mini"  # example; set a valid model for your provider
```

## References & Defaults

- CSVs: `magic_agent/Library.csv`, `magic_agent/Synergy Library.csv`.
- Indices: `collection`, `synergy`, `rules` under `magic_agent/vectorstore`.
- Chunking defaults: size 225, overlap 25 (overridable via env).
- Phrase boost: `MAGIC_PHRASE_BOOST=1`, `MAGIC_PHRASE_BOOST_WEIGHT=0.15`.
