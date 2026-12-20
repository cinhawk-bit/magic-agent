# Magic Agent - Developer Notes  > 

**Status — paused, not currently runnable.** This system depends on Airtable (the card library and synergy tables) and Pinecone (the rules-atoms and bundles namespaces). Both services are inactive on my accounts at present, so the retrieval layer has nothing live to connect to. The code and design stand as built. This is a personal project; my capstone was a separate system.
This document describes internal implementation details and development conventions for Magic Agent.

---

## Purpose

Magic Agent is a structured reasoning backend for Magic: The Gathering.

The system decomposes the Comprehensive Rules into atomic units, derives contextual rule-family bundles, and stores them in Pinecone using namespace separation for precision.

This file documents implementation decisions rather than product framing.

---

## Canonical Embedding Spec

- Model: `text-embedding-3-large`
- Dimension: 3072
- Metric: cosine

Changing the embedding model requires full re-ingest to avoid dimension mismatch.

---

## Pinecone Namespaces

- `mtg-rules-atoms-v1` -> atomic rules
- `bundles` -> derived rule-family bundles

Atoms are retrieved first for precision.
Bundles are retrieved selectively using metadata filters (e.g., `anchor_rule_id`).

---

## Bundle Contract

Bundles:

- Derived strictly from existing atoms
- One rule family per bundle
- No inferred children
- Stored in JSONL format before ingest
- Include:
  - `anchor_rule_id`
  - ordered `atom_ids_in_order`
  - `atom_count`
  - concise embedding summary

---

## Ingestion Pipeline

1. Atom validation and fix
2. JSONL formatting
3. Pinecone upsert into canonical namespace
4. Metadata verification
5. Bundle derivation and separate namespace ingest

---

## Non-Goals

- No local vectorstore as canonical storage
- No SentenceTransformers provider
- No mixed embedding dimensions
- No namespace fallback behavior
