# Magic Agent

Tools and workflows for building and ingesting Magic: The Gathering rules atoms and related data.

This repo includes a modular CLI plus a rules pipeline used to convert, validate, and ingest the MTG Comprehensive Rules.

## What This Project Does

- Converts rules text into atomized JSONL records.
- Fixes parent/child structure for rules.
- Validates and ingests atoms into Pinecone.
- Stores canonical rules atoms in a single source-of-truth folder.

## Key Folders (What to Show in Class)

- rules/atoms/ - Canonical rule atoms (source of truth).
- rules/atoms_fixed/ - Post-fix outputs by section (generated).
- rules/atoms_archive/ - Archived duplicates and older copies.
- rules-index/ - Plaintext rules source files.
- rules/ingest_logs/ - Pinecone ingestion logs (archived; see archive/).
- docs/ - Architecture, setup, and workflows.
- archive/ - Dated archives (logs, vectorstore cache, staging artifacts).
- src/ - Legacy migration area (not the active runtime layout).

## Rules Atom Workflow (Current)

1. Convert rules text into JSONL files under rules/atoms/.
2. Run the fixer to normalize parent/child metadata.
3. Validate the atoms.
4. Ingest to Pinecone.

## Commands

From the magic_agent folder:

```powershell
# Fix a section range
python rules/fix_atoms.py 900 905

# Validate a range (run from workspace root if using validate_atoms.py)
python ..\validate_atoms.py --start 900 --end 905

# Ingest a section
python rules/ingest.py cr_903_atoms.jsonl
```

## Environment

Set these environment variables before ingestion:

- OPENAI_API_KEY
- PINECONE_API_KEY
- PINECONE_INDEX_HOST
- PINECONE_INDEX

Canonical namespace is mtg-rules-atoms-v1. default is deprecated and may be deleted later.

Canonical embedding spec lives in magic_agent/embeddings_config.py:

- Model: text-embedding-3-large
- Dimensions: 3072

## CLI Entry

The modular CLI entrypoint is:

```powershell
python -m magic_agent --help
```

Agent demo (developer path):

```powershell
python -m magic_agent agent demo --prompt "Summarize the project"
```

## Notes

- rules/atoms/ is the canonical source for ingestion.
- rules/atoms_fixed/ is generated output. Do not edit manually.
- Any stray atoms should be moved to rules/atoms_archive/.
- Large or local-only artifacts should be archived under archive/ with a short note.
