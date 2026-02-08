# Troubleshooting

- Virtualenv: activate before running (`.venv` on Windows PowerShell)
- Module execution: run from workspace root `python -m magic_agent`
- Env keys: create `.env` (see `.env.example` once added)
- Vectorstore: ensure path exists and is gitignored
- Encoding: prefer UTF-8; avoid BOM issues
- Caps: keep system-tree and runtime views bounded to avoid huge outputs

## Config Modes (MAGIC_AGENT_MODE)

- dev: Verbose logging, helpful diagnostics, relaxed timeouts.
- test: Moderate logging, deterministic settings for testing.
- prod: Warnings and errors only, stricter timeouts.

Notes

- Set via `MAGIC_AGENT_MODE` in environment or `.env`.
- Logging levels follow: dev=DEBUG, test=INFO, prod=WARNING.

## Environment Loading

- The CLI imports `magic_agent/config` at startup to load `.env` via python-dotenv.
- `.env` values are made available in `os.environ` for commands to read.
- Keys: `AIRTABLE_API_KEY`, `AIRTABLE_BASE_ID`, `OPENAI_API_KEY`, and others used by integrations.

Quick checks

- Verify the env is loaded:
 	- `python -c "import os; import magic_agent.config; print(bool(os.environ.get('AIRTABLE_API_KEY')))"`
- Run CLI help:
 	- `python -m magic_agent --help`
