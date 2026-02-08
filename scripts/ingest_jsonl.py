"""
Ingest JSONL into the vectorstore.

Placeholder: delegates to future `magic_agent.rag.vectorstore` API.
"""

import sys
from pathlib import Path

def main():
    if len(sys.argv) < 2:
        print("Usage: python magic_agent/scripts/ingest_jsonl.py <path-to-jsonl>")
        sys.exit(1)
    src = Path(sys.argv[1])
    if not src.exists():
        print(f"File not found: {src}")
        sys.exit(2)
    print(f"[stub] Would ingest: {src}")

if __name__ == "__main__":
    main()