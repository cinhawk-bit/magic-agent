# Next Steps

## NEXT_STEPS (Operational Notes)

These commands reflect the current, working system state.
Speculative or future commands should not be added here.

Quick reminders to resume work on the Magic Library RAG agent.

## Start Here Tomorrow

- Open the wrapper and choose 42 (quick‑start) to enrich → ingest → launch chat‑tools. If you only need enrichment, choose 41.
- Enrich rules index with Commander 903.x entries to tighten legality citations.
- Run a quick `chat-auto` pass for common GU/rules prompts; note gaps to expand intent routing.
- Validate CLI flags: list‑style (`--keyword/--phrase/--avoid/...`) and legacy comma‑separated still behave identically.
- If time permits: add small CLI tests for list‑style flags and tighten lint/import order.

## What’s Done

# Next Steps — Session Record (Jan 2, 2026)

This consolidates our working notes and serves as the single source of truth to resume quickly.

## What We Completed

- Synergy enrichment defaults: `csv_enrich_synergy` now always writes `Synergy` and `SynergyMissing`, with fallback to `Card Name` when Scryfall ID is missing.
- CLI fingerprint aligned to your style:
  - Adopted `Annotated` list‑style flags while preserving legacy comma‑separated inputs for `build_deck`, `deck_fix`, `chat`, and `ask`.
  - Added early validation for extra library paths; kept defaults explicit.
- Wrapper improvements:
  - New menu entries: 41) synergy‑enrich and 42) quick‑start (enrich → ingest → `chat-tools`).
  - Existing entries for rules and chat modes verified.
- Tools and routing:
  - `chat-tools` interactive router; `chat-auto` basic intent routing.
  - Scryfall ask chain; GU presets (+1/+1, proliferate, experience) and budget variants.
- Formatting & config:
  - `.editorconfig` added (spaces=4, max line length 100, LF).
  - `pyproject.toml` Black/Ruff settings confirmed.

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
# Set keys via .env (preferred). Do NOT inline secrets in shell history.
# $env:OPENAI_BASE_URL = "https://your-endpoint/v1"  # optional
$env:LLM_MODEL = "gpt-4o-mini"  # example; set a valid model for your provider

# NOTE: The following ingest commands apply to CARD / SYNERGY libraries,
# not the MTG rules-atoms pipeline (which is handled separately under rules/).
# index-name values below are examples for card/synergy stores; not the rules index
# Re-ingest with Scryfall enrichment (changed files only)
& ".\.venv\Scripts\python.exe" -m magic_agent do-ingest --source .\magic_agent\Library.csv --index-name collection --use-scryfall --changed-only
& ".\.venv\Scripts\python.exe" -m magic_agent do-ingest --source ".\magic_agent\Synergy Library.csv" --index-name synergy --use-scryfall --changed-only

# Sample queries with phrase boost
& ".\.venv\Scripts\python.exe" -m magic_agent ask "GU cards that mention experience counters" --index-name collection --colors GU --keywords "experience counters" --boost-terms "experience counters" --top-k 12
& ".\.venv\Scripts\python.exe" -m magic_agent ask "Top synergy tags for GU experience counters" --index-name synergy --colors GU --keywords "experience counters, proliferate, counter" --boost-terms "experience counters" --top-k 12

# Interactive chat (rules/synergy Q&A)
& ".\.venv\Scripts\python.exe" -m magic_agent chat --once "Commander color identity rules"

# Deck builder wizard
& ".\.venv\Scripts\python.exe" -m magic_agent chat-deck
```

## References & Defaults

- Base: Magic Agent (id `app8yXnTJbiJJn7So`).
- CSVs: `magic_agent/Library.csv`, `magic_agent/Synergy Library.csv`.
- Indices: `collection`, `synergy`, `rules` under `magic_agent/vectorstore`.
- Chunking defaults: size 225, overlap 25 (overridable via env).
- Phrase boost: `MAGIC_PHRASE_BOOST=1`, `MAGIC_PHRASE_BOOST_WEIGHT=0.15` (tunable per query with CLI flags).

## Carry‑Over TODOs (Action Items)

- Inspect wrapper script and confirm routing (2 → `chat`, 16 → `chat-deck`).
- Patch routing if needed; keep other options unchanged.
- Run `python -m magic_agent --help` and a one-shot `chat` to validate.

---
Resume here next session; this file is the single source of truth.

## Notes

- If CLI options are finicky, prefer setting env vars (.env or PowerShell) and run `do-ingest` without flags.
- A `.env.example` is provided; copy to `.env` and fill in values. `.env` is auto-loaded.
- Your vectors persist under `magic_agent/vectorstore`.

## Near-Term Enhancements

-- PDF ingestion and citation formatting
-- Conversation memory and better source attributions
-- Simple eval (precision@k) for retrieval tuning
-- Phrase boost control: `MAGIC_PHRASE_BOOST` and `MAGIC_PHRASE_BOOST_WEIGHT` in `.env`; CLI `--boost-terms`, `--phrase-boost-weight`.

---

## Update — Jan 2, 2026

This addendum reflects the latest structure and quick paths.

- Synergy enrichment defaults: `csv_enrich_synergy` writes `Synergy` and `SynergyMissing`; falls back to `Card Name` when Scryfall ID missing.
- CLI fingerprint: Annotated list‑style flags added alongside legacy comma‑separated options for `build_deck`, `deck_fix`, `chat`, `ask`.
- New wrapper entries:
  - 41) synergy‑enrich — run enrichment against `magic_agent/Library.csv`.
  - 1) quick‑start — enrich → ingest `Library_synergy.csv` → open `chat-tools`.
- Rules tools: `lookup-rule`, `quote-rule`, `check-commander-card`, `preset-rules-sba-combat`, `ask-rules-two-pass`.
- Chat modes: `chat-tools` (slash commands) and `chat-auto` (basic intent routing).

Quick resume (wrapper)

```powershell
C:\Users\User\Desktop\VS Work\Fun Stuff\magic_agent\run_magic_agent.ps1
# Choose: 42  (quick‑start pipeline)

C:\Users\User\Desktop\VS Work\Fun Stuff\magic_agent\run_magic_agent.ps1
# Choose: 41  (synergy enrichment only)
```

Action items next

- Add Commander 903.x rules to the rules index for precise legality citations.
- Expand intent routing coverage for common rules/GU synergy prompts.
- Add small CLI tests to validate list‑style flags + legacy flags.
