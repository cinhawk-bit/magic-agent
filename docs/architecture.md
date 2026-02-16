# Magic Agent Architecture

This document describes the structural layout of the Magic Agent system and the responsibilities of each layer.

---

## System Layers

### Core

Configuration, logging, and environment management.

- config / settings
- logging
- environment validation

### CLI Layer

Command-line interface built with Typer.

- Subcommand routing
- Argument parsing
- Entry points for ingestion and querying

### Services Layer

Business logic and orchestration.

- Rules ingestion
- Bundle derivation
- Validation
- Query coordination

### Integrations

External system adapters.

- Pinecone (vector storage)
- Airtable (collection storage)
- OpenAI (embeddings / LLM)

### RAG Utilities

Vector embedding and retrieval utilities.

- Embedding generation
- Namespace routing
- Metadata filtering
- Query handling

### Tools

Operational and maintenance scripts.

- System tree generator
- Fixers and validators
- Ingestion helpers

---

## Vector Store Layout

Magic Agent uses Pinecone with strict namespace separation:

- `mtg-rules-atoms-v1` -> atomic rules
- `bundles` -> derived rule-family bundles

Atoms are retrieved first for precision.  
Bundles are retrieved selectively for context expansion.

This separation prevents derived context records from interfering with atomic rule retrieval.

---

## Design Intent

The architecture is designed to:

- Keep reasoning infrastructure separate from UI concerns.
- Prevent retrieval drift through namespace isolation.
- Support reproducible ingestion and validation.
- Allow extension toward collection-aware deck interaction.
