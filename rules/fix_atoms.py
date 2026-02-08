import json
import glob
import os
import sys
import re
from pathlib import Path

def fix_atoms_section(section_num):
    """Fix parent/child structure for a given section number."""
    SRC_GLOB = f"rules/atoms/cr_{section_num}*.jsonl"
    OUT_DIR = Path(f"rules/atoms_fixed/{section_num}")
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    def strip_cr_prefix(x: str) -> str:
        return x[3:] if isinstance(x, str) and x.startswith("cr:") else x

    # Compile regex patterns for performance
    parent_regex = re.compile(r"^\d+\.\d+$")
    child_regex = re.compile(r"^\d+\.\d+[a-z]+$")

    def is_parent(rule_id: str) -> bool:
        # parent is like 703.4 (digit.digit only)
        return isinstance(rule_id, str) and bool(parent_regex.match(rule_id))

    def is_child(rule_id: str) -> bool:
        # child is like 703.4a (has trailing letters)
        return isinstance(rule_id, str) and bool(child_regex.match(rule_id))

    files = sorted(glob.glob(SRC_GLOB))
    if not files:
        raise SystemExit(f"No files matched {SRC_GLOB}")

    total_changed = 0

    for fp in files:
        out_fp = OUT_DIR / os.path.basename(fp)
        out_lines = []
        changed = 0
        parent_count = 0
        child_count = 0
        other_count = 0

        with open(fp, "r", encoding="utf-8") as f:
            for line_no, line in enumerate(f, start=1):
                line = line.strip()
                if not line:
                    continue

                obj = json.loads(line)
                before = json.dumps(obj, sort_keys=True)

                rule_id = obj.get("rule_id")

                # Parent record (e.g., 703.4)
                if is_parent(rule_id):
                    obj["atom_type"] = "parent"
                    obj["parent_rule_id"] = None
                    obj["requires_context"] = False
                    obj["context_rule_ids"] = []
                    parent_count += 1

                # Child record (e.g., 703.4a)
                elif is_child(rule_id):
                    parent = obj.get("parent_rule_id")
                    if parent:
                        obj["parent_rule_id"] = strip_cr_prefix(parent)
                        obj["requires_context"] = True
                        ctx = obj.get("context_rule_ids") or []
                        # store context as rule ids (no cr: prefix)
                        ctx = [strip_cr_prefix(x) for x in ctx]
                        if obj["parent_rule_id"] not in ctx:
                            ctx.insert(0, obj["parent_rule_id"])
                        obj["context_rule_ids"] = ctx

                    # FORCE child type (prevents drift)
                    obj["atom_type"] = "rule"
                    child_count += 1
                else:
                    other_count += 1

                after = json.dumps(obj, sort_keys=True)
                if after != before:
                    changed += 1

                out_lines.append(json.dumps(obj, ensure_ascii=False))

        with open(out_fp, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(out_lines) + "\n")

        print(f"{fp} -> {out_fp}")
        print(f"  | {parent_count} parents, {child_count} children, {other_count} other | changed {changed} records")
        total_changed += changed

    return total_changed

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python fix_atoms.py <section_number> [end_section]")
        print("Example: python fix_atoms.py 703")
        print("Example: python fix_atoms.py 800 811")
        sys.exit(1)

    start_section = int(sys.argv[1])
    end_section = int(sys.argv[2]) if len(sys.argv) > 2 else start_section
    
    total_changed = 0
    try:
        for section in range(start_section, end_section + 1):
            total = fix_atoms_section(str(section))
            total_changed += total
        print(f"\nTotal records changed across all sections: {total_changed}")
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)
