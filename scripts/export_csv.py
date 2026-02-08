"""
Export selected data to CSV.

Placeholder: will call integrations/services to write CSV.
"""

import sys
from pathlib import Path

def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("magic_agent/artifacts/export.csv")
    out.parent.mkdir(parents=True, exist_ok=True)
    print(f"[stub] Would export data to: {out}")

if __name__ == "__main__":
    main()