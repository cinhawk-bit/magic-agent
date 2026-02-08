from __future__ import annotations

import os
from pathlib import Path
import argparse

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "docs" / "system-tree.md"

INCLUDE_DIRS = [
    ROOT / "magic_agent",
    ROOT / "scripts",
]

EXCLUDE_NAMES = {
    "__pycache__",
    ".venv",
    ".venv.bak_20251226_221412",
    ".trash",
    "vectorstore",
    "magic_agent.egg-info",
}


def walk_tree(
    base: Path,
    max_depth: int,
    max_files_per_dir: int,
    lines: list[str],
    max_lines: int,
    include_size: bool,
    include_mtime: bool,
) -> None:
    """Append a truncated filesystem tree to `lines`.

    - Caps depth, lines, and files per directory.
    - Uses "... (truncated)" markers when limits are hit.
    - Optionally includes file size and last-modified time.
    """
    def add_line(s: str) -> None:
        if len(lines) < max_lines:
            lines.append(s)

    for root, dirs, files in os.walk(base):
        rel_root = Path(root).relative_to(base)
        depth = 0 if str(rel_root) == "." else len(rel_root.parts)
        indent = "  " * depth
        # Depth cap: list current folder but do not descend further
        if depth >= max_depth:
            # still show the folder entry
            name = base.name if depth == 0 else rel_root.name
            if depth == 0 and len(lines) < max_lines:
                add_line(f"{name}/")
            # indicate truncation
            add_line(f"{indent}  ... (depth>{max_depth} truncated)")
            # prevent deeper walk
            dirs[:] = []
            files = []
        else:
            # filter dirs and files
            dirs[:] = [d for d in dirs if d not in EXCLUDE_NAMES and not d.startswith(".")]
            files = [f for f in files if f not in EXCLUDE_NAMES]

            # header for root
            name = base.name if depth == 0 else rel_root.name
            if depth == 0 and len(lines) < max_lines:
                add_line(f"{name}/")

            # list dirs (truncated)
            shown_dirs = 0
            for d in dirs:
                if shown_dirs >= max_files_per_dir:
                    add_line(f"{indent}  ... ({len(dirs) - shown_dirs} more dirs)")
                    break
                add_line(f"{indent}  {d}/")
                shown_dirs += 1

            # list files (truncated)
            shown_files = 0
            for f in files:
                if shown_files >= max_files_per_dir:
                    add_line(f"{indent}  ... ({len(files) - shown_files} more files)")
                    break
                entry = f
                if include_size or include_mtime:
                    try:
                        p = Path(root) / f
                        stat = p.stat()
                        parts = []
                        if include_size:
                            parts.append(f"{stat.st_size}B")
                        if include_mtime:
                            from datetime import datetime

                            parts.append(datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M"))
                        entry = f"{f} ({', '.join(parts)})"
                    except Exception:
                        pass
                add_line(f"{indent}  {entry}")
                shown_files += 1

        # Global line cap: stop early if needed
        if len(lines) >= max_lines:
            lines.append("... (global line cap reached; output truncated) ...")
            break


# legacy walk_tree removed: replaced by truncated variant above


def build_mermaid() -> str:
    # Simple component overview stub; adjust as needed
    return (
        "graph TD\n"
        "  CLI[Unified CLI (typer)] --> Commands[commands/*]\n"
        "  Commands --> Agent[agent.py]\n"
        "  Commands --> Ingest[ingest.py]\n"
        "  Commands --> Store[store.py]\n"
        "  Commands --> RAG[rag.py]\n"
        "  Agent --> Tools[tools_api.py]\n"
        "  Store --> Vectorstore[(data/vectorstore)]\n"
        "  Ingest --> Data[data/*]\n"
        "  Airtable[airtable.py] --> External((Airtable API))\n"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate a truncated system tree")
    parser.add_argument("--max-depth", type=int, default=4, help="Max folder depth to traverse")
    parser.add_argument(
        "--max-lines", type=int, default=600, help="Global max lines in output (includes headers)"
    )
    parser.add_argument(
        "--max-files-per-dir", type=int, default=50, help="Max files/dirs listed per directory"
    )
    parser.add_argument(
        "--include-mermaid", action="store_true", help="Include component overview (Mermaid)"
    )
    parser.add_argument(
        "--include-size", action="store_true", help="Include file sizes"
    )
    parser.add_argument(
        "--include-mtime", action="store_true", help="Include file last-modified time"
    )
    args = parser.parse_args()

    TARGET.parent.mkdir(parents=True, exist_ok=True)
    sections: list[str] = []
    sections.append("# System Tree\n")
    sections.append(
        f"(capped: depth<={args.max_depth}, lines<={args.max_lines}, per-folder<={args.max_files_per_dir})\n"
    )
    for d in INCLUDE_DIRS:
        if d.exists():
            lines: list[str] = []
            walk_tree(
                d,
                max_depth=args.max_depth,
                max_files_per_dir=args.max_files_per_dir,
                lines=lines,
                max_lines=args.max_lines,
                include_size=args.include_size,
                include_mtime=args.include_mtime,
            )
            sections.append(f"## {d.relative_to(ROOT)}\n")
            sections.append("```\n")
            sections.extend(lines)
            sections.append("```\n")
    if args.include_mermaid:
        sections.append("\n## Components (Mermaid)\n")
        sections.append("```mermaid\n")
        sections.append(build_mermaid())
        sections.append("\n```\n")
    TARGET.write_text("\n".join(sections), encoding="utf-8")
    print(f"Wrote {TARGET}")


if __name__ == "__main__":
    main()
