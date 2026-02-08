# Morning Kickoff

Update this file only for daily kickoffs (not README). Keep bullets one level deep, short, and actionable.

## Reminders

- Use full Airtable base ID: app8yXnTJbiJJn7So
- Ensure `AIRTABLE_API_KEY` is loaded in the active shell
- Prefer `python -m magic_agent` from workspace root
- For re-ingest, pass `--changed-only` on presets to skip unchanged
- Summarize indexes with `ingest index-summary --index-name <name>`
- Do not run pre-commit/lint today; configs are present but optional
- Keep secrets out of version control; `.env` should not be committed
- Pinecone: set `PINECONE_API_KEY`, `PINECONE_INDEX_HOST`, `PINECONE_INDEX`, `OPENAI_API_KEY`
- Embeddings: canonical spec lives in magic_agent/embeddings_config.py (text-embedding-3-large, 3072)
- Rules: run from workspace root for consistent `.env` loading

## What We Finished

- Unified CLI; default ingest works and help is clean
- Airtable metadata commands and presets added; library ingested
- Delete-records command and ingest index-summary added
- Env hardened; .env.example present; AIRTABLE_BASE_ID confirmed
- Vectorstore paths unified; ingest/store bridged to src config/logging
- Pinecone dense index verified (dim 1536); rules ingested (≈6,376 vectors)
- Rules lookup outputs enriched (rule_id, section, header, part/title)
- Added hybrid retrieval (dense+sparse) support with CLI flags
- New flags: `--hybrid` and `--alpha` on rules commands (lookup/quote/health)

## What’s Left

- Finalize src migration (services vs plumbing under src/magic_agent)
- Document config modes (MAGIC_AGENT_MODE) in troubleshooting
- Expand workflow docs (ingest, rules RAG, Airtable sync)
- Design execution_tree module with caps (depth/nodes/branches/time)
- Optional: add dry-run flags for delete/update; index health report
- Tune hybrid defaults and add a config toggle (e.g., `RAG_HYBRID_ALPHA`)
- Parse in-file headings to propagate `section/header` across chunks
- Add short docs for rules commands + Pinecone setup and health checks
- Finish Airtable environment overhaul (base migration, API key rotation, presets)
- Overhaul Pinecone index/table (recreate/clear as needed, re-ingest rules, verify hybrid/dense config)
- Continue building the rest of the rules experience (citations polish, two-pass refinements)

## Tomorrow Checklist

- Activate venv and confirm `.env` is loaded
- Verify Pinecone health and stats
- Optional: enable sparse (`PINECONE_MODEL=pinecone-sparse-english-v0`) and re-ingest
- Sanity-check rule lookups (exact ID + nearby headers)
- Decide hybrid default `alpha` and add a config toggle
- Finish Airtable overhaul: confirm `AIRTABLE_API_KEY`/Base ID, run a quick sync/ingest
- Pinecone overhaul: point to final host, re-ingest rules, re-run health

## Quick Commands

```powershell
# Activate venv
& "C:/Users/User/Desktop/VS Work/.venv/Scripts/Activate.ps1"

# Health + stats
python -m magic_agent rules pinecone-health --rules-index rules --top-k 5
python -m magic_agent rules pinecone-stats

# Airtable quick checks
python -m magic_agent ingest index-summary --index-name library
# If needed: delete and re-ingest library (confirm before running destructive operations)
# python -m magic_agent ingest delete-records --index-name library --yes
# python -m magic_agent ingest do-ingest --preset library

# Optional: enable sparse + re-ingest for hybrid
$env:PINECONE_MODEL = "pinecone-sparse-english-v0"
python -m magic_agent ingest do-ingest --source "c:\Users\User\Desktop\VS Work\magic_agent\rules-index" --index-name rules

# Hybrid lookup example
python -m magic_agent rules lookup-rule 701.41 --rules-index rules --top-k 3 --hybrid --alpha 0.5
```
