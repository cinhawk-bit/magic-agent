# MTG Comprehensive Rules – Rule Atoms

This directory contains authoritative rule-atom files derived from the Magic: The Gathering Comprehensive Rules.

**Schema version:** 1.0 (parent/exception/bundle)  
**Embedding model:** text-embedding-3-large  
**Dimension/metric:** 3072 / cosine  
**Atom rule:** one subrule per record; CR text verbatim  
**Index:** mtg-rules-atoms-v1

## Source of Truth

- The `atoms/` directory contains canonical rule atoms.
- Rule text is preserved verbatim from the CR.
- One rule (or rule family) per file.

## File Types

- `cr_*_atoms.jsonl` → authoritative rule-atom manifests
- `cr_*_bundle.json` → optional full-context bundles (not used for default retrieval)
- `ingest_logs/` → non-authoritative ingestion/audit logs

## Ingestion Rules

- Do not rewrite or normalize rule text.
- One subrule = one atom.
- Parent rules anchor child rules.
- Metadata may evolve; rule text must not.

## Vector Store

- Pinecone is a retrieval layer only.
- This repository is the system of record.
- Canonical namespace is mtg-rules-atoms-v1. default is deprecated and may be deleted later.
