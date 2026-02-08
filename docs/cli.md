# CLI Reference

Unified entry: `python -m magic_agent`

Subcommands (examples):

- `basics`: environment checks and info
- `chat`: Q&A and chat utilities
- `rules`: manage and query rules
- `ingest`: add content to vectorstore
- `presets`: saved command presets
- `airtable`: Airtable integrations

## Examples

- Ingest default behavior (no subcommand):
 	- `python -m magic_agent ingest --source magic_agent/data/samples --changed-only`
 	- Accepts options: `--source`, `--index-name`, `--csv-column`, `--changed-only`, `--use-scryfall`, `--chunk-size`, `--chunk-overlap`.

- Ingest explicit subcommand:
 	- `python -m magic_agent ingest do-ingest --source magic_agent/data/samples`

- Synergy ingest with Scryfall enrichment:
 	- `python -m magic_agent ingest ingest-synergy --source "magic_agent/Synergy Library.csv"`

Add more concrete examples per subcommand as we finalize APIs.
