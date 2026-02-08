# Setup

This consolidates setup instructions for Magic Agent.

- Preferred install: editable install at repo root

  ```powershell
  pip install -e .
  magic-agent --help
  ```

- Virtualenv (optional):

  ```powershell
  python -m venv .venv
  .\.venv\Scripts\Activate.ps1
  pip install -e .
  ```

- Agent dependencies: use `magic_agent/requirements.txt` if you need a direct `pip -r` install.
- Dev tools: `requirements-dev.txt` includes pytest for running tests.

Environment:

- Copy `.env.example` to `.env` and fill keys as needed.
- Verify with:

  ```powershell
  python -m magic_agent.check_env
  ```

Quick Start

- Basics:

  ```powershell
  python -m magic_agent basics set-api-key
  python -m magic_agent basics check-model
  ```

- Ingest collection CSV:

  ```powershell
  python -m magic_agent ingest do-ingest --source magic_agent/data/Library.csv --index-name collection
  ```

- Ingest synergy CSV:

  ```powershell
  python -m magic_agent ingest ingest-synergy --source magic_agent/data/Synergy\ Library.csv
  ```

- Scryfall search:

  ```powershell
  python -m magic_agent ingest scryfall-search --query "oracle:\"experience counter\" id<=GU"
  ```

- Rules lookup (uses Pinecone when configured):

  ```powershell
  python -m magic_agent rules lookup-rule 903.4
  ```

- Rules quote:

  ```powershell
  python -m magic_agent rules quote-rule 903.4 --section 903
  ```

- Rules two-pass:

  ```powershell
  python -m magic_agent rules ask-rules-two-pass --prompt "Color identity rules for commander deck construction" --rule-ids 903.4,903.5
  ```

- Chat ask:

  ```powershell
  python -m magic_agent chat ask "Best GU budget proliferate enablers" --index-name synergy --top-k 8 --alpha 0.5
  ```

- Preset summary:

  ```powershell
  python -m magic_agent presets preset-gu-counters-toolkit
  ```

- Airtable check:

  ```powershell
  python -m magic_agent airtable airtable-check --table MTG_Rules_Glossary
  ```

- Airtable ingest:

  ```powershell
  python -m magic_agent airtable library-preset
  ```

Pinecone (Rules Index)

- Set environment:

  ```powershell
  Set-Item Env:PINECONE_API_KEY "YOUR_KEY"
  Set-Item Env:PINECONE_INDEX_HOST "your-index-host.svc.region.pinecone.io"
  Set-Item Env:PINECONE_INDEX "mtg-rules-atoms-v1"
  ```

- Embedding spec (rules ingest + queries):

  - Model: text-embedding-3-large
  - Dimensions: 3072
  - Source: magic_agent/embeddings_config.py

- Health check and quick lookup:

  ```powershell
  python -m magic_agent rules pinecone-health --rules-index rules
  python -m magic_agent rules lookup-rule 903.4 --rules-index rules
  ```

Troubleshooting

- Environment keys:
  - Ensure `.env` or `.env.local` contains `OPENAI_API_KEY` if using OpenAI.
  - Verify with:

    ```powershell
    python -m magic_agent.check_env
    ```

- Virtual environment:
  - Activate the venv before running commands:

    ```powershell
    .\.venv\Scripts\Activate.ps1
    ```

- Module resolution:
  - Run `python -m magic_agent --help` from the `magic_agent` package root, or use the wrappers under `scripts/`.

- Vectorstore path:
  - By default uses `magic_agent/vectorstore/`. If you relocate data, reflect it in config and re-ingest.

- Markdown fences:
  - Close all code blocks (triple backticks). Unclosed fences can break renderers and tooling.

- Encoding:
  - Save docs as UTF-8 to avoid mojibake (VS Code: “Save with Encoding…” → UTF-8).
