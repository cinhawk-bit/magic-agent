# Magic Agent


**Status — paused, not currently runnable.** This system depends on Airtable (the card library and synergy tables) and Pinecone (the rules-atoms and bundles namespaces). Both services are inactive on my accounts at present, so the retrieval layer has nothing live to connect to. The code and design stand as built. This is a personal project; my capstone was a separate system.
This document describes internal implementation details and development conventions for Magic Agent.


## What It Is

Magic Agent is a reasoning-focused deck support system for Magic: The Gathering.
It centers the player's personal card library and provides explainable mechanical reasoning using structured rule decomposition.

## The Problem

Players often:

- Filter collections manually
- Rely on external recommendations
- Lack confidence in mechanical interactions
- Have limited time before play

## The Approach

Magic Agent combines:

- A local card library (CSV)
- A structured rules reasoning engine
- Derived rule-family bundles
- Namespace-separated vector retrieval

The goal is not just suggestion — but explainable interaction.

## Architecture Overview

Rules -> Atoms

- Converts rules text into atomized JSONL records.
- Preserves parent/child rule structure.
- Validates and fixes rule-family relationships.

Atoms -> Bundles

- Derives contextual rule-family bundles from atoms.

Namespaces

- `mtg-rules-atoms-v1` -> atomic rules
- `bundles` -> derived rule families

Embedding Spec

- Model: text-embedding-3-large
- Dimensions: 3072

## Key Folders

- `rules/atoms/` - Canonical rule atoms (source of truth)
- `rules/atoms_fixed/` - Post-fix outputs by section (generated)
- `rules/atoms_archive/` - Archived duplicates and older copies
- `rules-index/` - Plaintext rules source files
- `rules/ingest_logs/` - Pinecone ingestion logs
- `docs/` - Architecture, setup, workflows, troubleshooting
- `archive/` - Historical artifacts and logs
- `magic_agent/` - Active runtime code

## System Flow

```
       ┌────────────────────────┐
       │   Comprehensive Rules  │
       └─────────────┬──────────┘
             │
             ▼
        ┌────────────────────┐
        │   Atom Ingestion   │
        │  (rules/atoms)     │
        └─────────────┬──────┘
              │
              ▼
        ┌────────────────────┐
        │ Pinecone Namespace │
        │ mtg-rules-atoms-v1 │
        │      (Atoms)       │
        └─────────────┬──────┘
              │
              ▼
       ┌────────────────────────┐
       │   Bundle Generation    │
       │ (Derived from Atoms)   │
       └─────────────┬──────────┘
             │
             ▼
        ┌────────────────────┐
        │ Pinecone Namespace │
        │      bundles       │
        │     (Bundles)      │
        └─────────────┬──────┘
              │
              ▼
         ┌─────────────────┐
         │ Retrieval Layer │
         │ (CLI / Future UI)
         └─────────────────┘
```

## Data Flow

```
RULE TEXT
 │
 ▼
Atom JSON (parent/child)
 │
 ├── Validate → Fixer → Assistant
 │
 ▼
Pinecone (Atoms Namespace)

Atoms (per rule family)
 │
 ▼
Lane 2 Bundle Worker
 │
 ▼
Bundle JSONL
 │
 ▼
Validation (VS Code)
 │
 ▼
Pinecone (Bundles Namespace)

Query Layer
 │
 ├── Atom Search (default)
 └── Bundle Expansion (filtered by anchor_rule_id)
```

## Design Principles

- **Atomic before abstract:** Decompose rules into precise units before building higher-level reasoning.
- **Namespace separation:** Keep atoms and bundles isolated to prevent retrieval drift.
- **Metadata-first precision:** Use structured fields (e.g., `anchor_rule_id`) to enable deterministic filtering.
- **No inferred structure:** Bundles are derived only from existing atoms-no guessed subsections.
- **Reproducible pipelines:** Validation and ingestion steps are rerunnable and auditable.
- **Library-centered design:** The player's collection is the starting point, not external recommendations.

## Current Status

- Atom ingestion verified
- Bundle derivation contract stabilized
- Namespace separation validated
- Metadata filtering confirmed

## Quick Start

1. Create and activate the virtual environment:

```powershell
\.venv\Scripts\Activate.ps1
```

Verify environment configuration:

```powershell
python -m magic_agent.check_env
```

View available CLI commands:

```powershell
python -m magic_agent --help
```

Run a test query:

```powershell
python -m magic_agent chat ask "What is trample?"
```

For a short guided walkthrough of the current system state, see:

- [docs/demo.md](docs/demo.md)

## Roadmap

- Full canonical bundle ingest
- Dedicated bundle query command
- UI layer (rules + deck interaction)
