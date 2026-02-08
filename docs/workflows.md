# Workflows

Step-by-step flows for common operations.

## Ingest

- Collect source files → normalize → chunk → persist to vectorstore.

## Rules RAG

- Load rules → embed → query via CLI → return citations.

## Airtable Sync

- Fetch sanitized rows → validate fields → upsert with backoff.

## Diagnostics

- CLI smoke checks → config validation → logging review.
