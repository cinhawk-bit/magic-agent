# MTG Comprehensive Rules – Rule Atoms

This directory contains authoritative rule-atom files derived from the Magic: The Gathering Comprehensive Rules.

**Schema version:** 1.1  
**Embedding model:** text-embedding-3-large  
**Dimension / metric:** 3072 / cosine  
**Index (atoms namespace):** mtg-rules-atoms-v1  

## Atom Contract

- One rule or subrule per record.
- Parent/child relationships explicitly defined.
- CR text preserved verbatim.
- No inferred or generated rule structure.
- JSONL format only.

## Bundle Contract (Derived)

Bundles are generated from existing atoms and stored in a separate namespace:

- Namespace: `bundles`
- One rule family per bundle
- No inferred subsections
- Includes:
 	- `anchor_rule_id`
 	- ordered `atom_ids_in_order`
 	- `atom_count`
 	- summary used for embeddings

## Source of Truth

- The `atoms/` directory contains canonical rule atoms.
- Rule text is preserved verbatim from the Comprehensive Rules.
- One rule (or rule family) per file.
- `atoms_fixed/` contains validated post-fix outputs.
- `atoms_archive/` contains historical or superseded versions.
