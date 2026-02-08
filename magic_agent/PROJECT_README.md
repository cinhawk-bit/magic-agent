# Magic Library RAG Agent

![Python](https://img.shields.io/badge/python-3.12-blue)
![CI](https://github.com/cinhawk-bit/Fun-Stuff/actions/workflows/ci.yml/badge.svg)

## Status

- CI: <https://github.com/cinhawk-bit/Fun-Stuff/actions/workflows/ci.yml>
- Installs via `pip install -e .`; console scripts available: `magic-agent`, `magic-agent-mod`.

## Release

- Tag a release to build artifacts and publish a GitHub Release:
  - `git tag v0.1.0 && git push origin v0.1.0`
  - Workflow: <https://github.com/cinhawk-bit/Fun-Stuff/actions/workflows/release.yml>
- Artifacts: `.tar.gz` and `.whl` appear under the Release.
- PyPI publish (optional): add a separate workflow with `TWINE_USERNAME` and `TWINE_PASSWORD`/`PYPI_TOKEN` secrets.

A minimal, extensible Retrieval-Augmented Generation (RAG) agent to query your own library of notes and documents.

## Features

- Ingest `.txt`/`.md` files into a lightweight local vector store (NumPy + JSONL)
- Pluggable embeddings: OpenAI (if `OPENAI_API_KEY` set) or SentenceTransformers (`all-MiniLM-L6-v2`)
- Simple agent that retrieves context and answers questions
- Typer CLI (`ingest`, `ask`, `chat`)
  - Retrieval tuning: hybrid scoring via `--keywords` and additive phrase boost via `--boost-terms`

## Setup (Windows)

### Quick Install (editable)

Prefer installing via `pyproject.toml` so console scripts are available:

```powershell
pip install -e .
magic-agent --help
```

If you need a local venv first:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .
```

1. (Recommended) Create a virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

1. Install dependencies (prefer subfolder requirements):

```powershell
pip install -r magic_agent\requirements.txt
```

Why this change?

- The `magic_agent/requirements.txt` is the authoritative list for the agent.
- The root `requirements.txt` is legacy/dev-only and may have conflicting pins. Use the subfolder file for a clean setup.

Optional: if you need extra tools from root, install them after the agent deps:

```powershell
pip install -r requirements.txt
```

1. (Optional) Set your OpenAI key for better answers:

```powershell
$env:OPENAI_API_KEY = "<OPENAI_API_KEY>"  # pragma: allowlist secret (example)
# If using a custom endpoint:
# $env:OPENAI_BASE_URL = "https://your-endpoint/v1"
 # Configure chunking (example for short cards):
 $env:MAGIC_CHUNK_SIZE = 100
 $env:MAGIC_CHUNK_OVERLAP = 15
```

## Usage

### Console scripts

After installing with `pip install -e .`, you can call:

```powershell
magic-agent --help
magic-agent do-ingest --changed-only
magic-agent ask "What is in my magic library?"
magic-agent rules-ingest --path ".\magic_agent\data\comprehensive_rules.txt"
magic-agent chat
```

### Quick Start

- Minimal wrapper entry to get going fast:

```powershell
.\n+magic_agent
un_magic_agent.ps1
# Choose: 42) quick-start (enrich → ingest → chat-tools)
```

- Just enrich your library with Synergy tags:

```powershell
.
magic_agent
un_magic_agent.ps1
# Choose: 41) synergy-enrich (Library.csv → Synergy column)
```

This adds `Synergy` (and `SynergyMissing`) to `magic_agent/Library.csv`, writes `Library_synergy.csv`, ingests to the `collection` index, and opens chat-tools.

- Put your documents in `magic_agent/data` (or pass a different folder to `ingest`).
- Ingest your library:

```powershell
# Recommended: use the wrapper (prefers the root .venv and routes ingest reliably)
.\magic_agent\run_magic_agent.ps1 do-ingest --chunk-size 100 --chunk-overlap 15

# Or call the ingest module directly (argparse flags)
.\.venv\Scripts\python.exe -m magic_agent.ingest --chunk-size 100 --chunk-overlap 15
```

- Ask a question:

```powershell
.\magic_agent\run_magic_agent.ps1 ask -- "What is in my magic library?"
```

- Chat interactively:

```powershell
.\magic_agent\run_magic_agent.ps1 chat
```

Or use the interactive tool router:

```powershell
.
magic_agent\run_magic_agent.ps1
# Choose: 39) chat-tools
```

## Environment Check & Configuration

Quickly verify environment variables and config resolution:

```powershell
python -m magic_agent.check_env
```

`.env` keys (create at repo root):

- `OPENAI_API_KEY`: enables OpenAI embeddings and LLM answers
- `OPENAI_BASE_URL`: optional custom endpoint
- `EMBEDDING_PROVIDER`: `auto` (default), `openai`, or `sentence-transformers`
- `ST_MODEL`: Sentence-Transformers model (default `all-MiniLM-L6-v2`)
- `OPENAI_EMBED_MODEL`: default `text-embedding-3-small` (non-rules use)
- `LLM_MODEL`: default `gpt-4o-mini`
- `TOP_K`: default 8
- `MAGIC_CHUNK_SIZE`: default 225
- `MAGIC_CHUNK_OVERLAP`: default 25
- `MAGIC_PHRASE_BOOST`: `1|0` enable exact phrase boost in retrieval (default on)
- `MAGIC_PHRASE_BOOST_WEIGHT`: additive weight (default `0.2`) applied to exact oracle_text matches

## API Key Setup

Use either a temporary PowerShell env var or a persistent `.env` file.

Temporary (current session only):

```powershell
$env:OPENAI_API_KEY = "<OPENAI_API_KEY>"  # pragma: allowlist secret (example)
# Optional custom endpoint
# $env:OPENAI_BASE_URL = "https://api.openai.com/v1"
```

Persistent (`.env` in workspace root):

```
OPENAI_API_KEY=<OPENAI_API_KEY>  # pragma: allowlist secret (example)
OPENAI_BASE_URL=https://api.openai.com/v1
# Keep Sentence-Transformers unless you plan to re-ingest with OpenAI embeddings
EMBEDDING_PROVIDER=sentence-transformers
```

Verify configuration:

```powershell
.\.venv\Scripts\python.exe -m magic_agent.check_env
```

If you switch from Sentence-Transformers to OpenAI embeddings, reset and re-ingest to avoid dimension mismatches:

```powershell
.\.venv\Scripts\python.exe -m magic_agent.cli reset-vectorstore deck_ezuri rules
$env:EMBEDDING_PROVIDER = "openai"
.\.venv\Scripts\python.exe -m magic_agent.cli do-ingest
```

Rules embeddings are fixed to a canonical spec in magic_agent/embeddings_config.py:

- Model: text-embedding-3-large
- Dimensions: 3072

## Smoke Tests

Root venv:

```powershell
.\.venv\Scripts\python.exe -m magic_agent.check_env
.\.venv\Scripts\python.exe -m magic_agent.cli do-ingest --changed-only
.\.venv\Scripts\python.exe -m magic_agent.cli ask "Recommend GU cards that trigger Ezuri’s experience counters" --index-name deck_ezuri --colors GU --keywords "counter,proliferate" --alpha 0.6 --top-k 8
.\.venv\Scripts\python.exe -m magic_agent.cli ask "How do experience counters work in Commander?" --index-name rules --top-k 6

# Phrase boost example (additive exact-match boost on oracle_text)
.\.venv\Scripts\python.exe -m magic_agent.cli ask "GU cards that mention experience counters" --index-name collection --colors GU --keywords "experience counters" --boost-terms "experience counters" --top-k 12
```

Agent venv:

```powershell
magic_agent\.venv\Scripts\python.exe -m magic_agent.cli ask "Recommend GU cards that trigger Ezuri’s experience counters" --index-name deck_ezuri --colors GU --keywords "counter,proliferate" --alpha 0.6 --top-k 8
```

## Customize

## Development

- Pre-commit hooks:
  - Install once: `pip install pre-commit`
  - Enable: `pre-commit install`
  - Run on demand: `pre-commit run --all-files`
- Formatting/Lint:
  - Black (`line-length=100`) and Ruff (`E,F,I,B,UP`); see `pyproject.toml`.

- Change default model via env var `LLM_MODEL` (e.g., `gpt-4o-mini`).
- Force embeddings provider with `EMBEDDING_PROVIDER=openai` or `sentence-transformers`.
- Change paths:
  - `MAGIC_DATA_DIR` (default: `./magic_agent/data`)
  - `MAGIC_VECTOR_DIR` (default: `./magic_agent/vectorstore`)
- Chunking:
  - `MAGIC_CHUNK_SIZE` (default: `225`)
  - `MAGIC_CHUNK_OVERLAP` (default: `25`)
  - Or pass `--chunk-size` / `--chunk-overlap` to the `do-ingest` command.

## Notes

- Without `OPENAI_API_KEY`, the agent returns the most relevant snippets instead of a generated answer.
- First-time SentenceTransformers use will download a small model (~100MB).
- The vector store persists under `magic_agent/vectorstore` as `records.jsonl` and `embeddings.npy`.

## Rules Workflow

- Convert a Rules PDF to text and ingest:

```powershell
# From repo root
.\.venv\Scripts\python.exe -m magic_agent.cli rules-convert-pdf ".\magic_agent\data\comprehensive_rules.pdf" --index-name rules
.\.venv\Scripts\python.exe -m magic_agent.cli rules-ingest --path ".\magic_agent\data\comprehensive_rules.txt" --index-name rules
```

- Batch helpers:
  - `MagicAgent-RulesFromPDF.bat` — accepts a URL or local path; prefers root .venv; saves to `magic_agent/data/comprehensive_rules.txt`.
  - `MagicAgent-RulesIngest.bat` — ingests the plaintext rules file into the `rules` sub-index.

## Performance Notes

- Embeddings provider:
  - `sentence-transformers` avoids API latency; first run downloads the model.
  - Switching providers requires `reset-vectorstore` then re-ingest.
- Chunking:
  - Smaller chunks (e.g., `MAGIC_CHUNK_SIZE=150`) can increase recall but raise storage and retrieval time.
  - Overlap (`MAGIC_CHUNK_OVERLAP=15..40`) helps capture boundary text; higher values increase chunk counts.
- Retrieval:
  - Increase `top_k` for broad queries; lower for focused ones.
  - Use `--keywords` with domain terms to boost hybrid scoring.
  - Use `--boost-terms` to explicitly upweight exact matches in `oracle_text`.

## Simple Eval (precision@K)

Run a quick precision@K over one or more queries. Relevance is a simple heuristic: any base term appears in
`oracle_text`, `tags`, `type_line`, or the chunk text.

```powershell
# Single weight (default from .env)
& ".\.venv\Scripts\python.exe" -m magic_agent.cli eval-precision "experience counters|proliferate" --index-name collection --top-k 10 --boost-terms "experience counters, proliferate"

# Sweep weights
& ".\.venv\Scripts\python.exe" -m magic_agent.cli eval-precision "experience counters" --index-name collection --top-k 10 --boost-terms "experience counters" --sweep "0,0.1,0.2,0.3"

# From a JSON file and save CSV
& ".\.venv\Scripts\python.exe" -m magic_agent.cli eval-precision --queries-file ".\magic_agent\data\eval_queries.json" --sweep "0,0.2,0.3" --out-csv ".\magic_agent\eval_report.csv"
```

- Batching:
  - Ingest processes files in simple loops; for large corpora, consider running `do-ingest` with fewer changes (`--changed-only`) to speed up iterations.
