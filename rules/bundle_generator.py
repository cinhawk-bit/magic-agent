#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LANE: BUNDLES_DERIVED
Bundle Generator - Creates derived bundle records from atoms.
Bundles reference atoms only. One parent rule family per bundle.
"""

import json
import re
from pathlib import Path
from collections import defaultdict

# Configuration
ATOMS_DIR = Path("rules/atoms")
BUNDLE_OUTPUT_DIR = Path("rules/bundles")
BUNDLE_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Regex patterns for rule parsing
parent_regex = re.compile(r"^\d+\.\d+$")  # e.g., 700.2
child_regex = re.compile(r"^\d+\.\d+[a-z]+$")  # e.g., 700.2a, 700.2ab
_rule_key_re = re.compile(r"^cr:(\d+)\.(\d+)([a-z]*)$")

def rule_sort_key(atom_id: str):
    """Natural sort key for rule IDs: (section_int, rule_num_int, suffix_str)"""
    m = _rule_key_re.match(atom_id)
    if not m:
        return (10**9, 10**9, atom_id)  # Shove weird IDs to the end
    sec = int(m.group(1))
    num = int(m.group(2))
    suf = m.group(3) or ""
    return (sec, num, suf)

def load_all_atoms():
    """Load all atoms from JSONL files in rules/atoms."""
    atoms = {}
    missing_files = []
    
    for atom_file in sorted(ATOMS_DIR.glob("cr_*.jsonl")):
        try:
            with open(atom_file, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    atom = json.loads(line)
                    atoms[atom["id"]] = atom
        except FileNotFoundError:
            missing_files.append(str(atom_file))
    
    return atoms, missing_files

def natural_sort_key(atom_id):
    """Extract sortable components from atom ID for natural sort.
    Converts cr:702.10a -> (702, 10, 'a')
    """
    rule_part = atom_id.replace("cr:", "")
    match = re.match(r"^(\d+)\.(\d+)([a-z]*)$", rule_part)
    if match:
        section = int(match.group(1))
        rule_num = int(match.group(2))
        suffix = match.group(3)
        return (section, rule_num, suffix)
    return (0, 0, "")

def get_rule_family(parent_id, atoms):
    """
    Given a parent rule ID (e.g., 700.2), return:
    {parent_id, [all child IDs in order]}
    """
    # Extract section from parent ID
    match = re.match(r"cr:(\d+\.\d+)", parent_id)
    if not match:
        return None
    
    parent_rule = match.group(1)
    section = parent_rule.split(".")[0]
    
    # Find all children (exact boundary match: parent_rule followed by [a-z]+)
    children = []
    child_pattern = re.compile(rf"^cr:{re.escape(parent_rule)}[a-z]+$")
    
    for atom_id in atoms.keys():
        if child_pattern.match(atom_id):
            children.append(atom_id)
    
    # Sort children naturally (by section, rule_num, suffix)
    children.sort(key=natural_sort_key)
    
    return {
        "parent_id": parent_id,
        "children": children,
        "section": section
    }

def validate_atom_ids(atom_ids, atoms):
    """Check if all atom IDs exist. Return (valid, missing)."""
    missing = [aid for aid in atom_ids if aid not in atoms]
    return len(missing) == 0, missing

def split_bundle(atom_ids, max_atoms=30):
    """Split bundle at atom boundaries if > max_atoms. Returns list of chunks."""
    if len(atom_ids) <= max_atoms:
        return [atom_ids]
    
    chunks = []
    current_chunk = []
    
    for atom_id in atom_ids:
        current_chunk.append(atom_id)
        if len(current_chunk) >= max_atoms:
            chunks.append(current_chunk)
            current_chunk = []
    
    if current_chunk:
        chunks.append(current_chunk)
    
    return chunks

def create_bundle(parent_id, family, atoms, include_text=False, max_atoms=30):
    """Create bundle record(s) for a parent rule family. May split into multiple bundles."""
    atom_ids_in_order = [parent_id] + family["children"]
    
    # Validate all IDs exist
    valid, missing = validate_atom_ids(atom_ids_in_order, atoms)
    if not valid:
        return None, missing
    
    section = family["section"]
    parent_rule = parent_id.replace("cr:", "")
    
    # Split if needed
    chunks = split_bundle(atom_ids_in_order, max_atoms)
    bundles = []
    
    for idx, chunk in enumerate(chunks):
        if len(chunks) > 1:
            bundle_id = f"cr:{parent_rule}_bundle_p{idx+1}"
            rule_id = f"{parent_rule}_bundle_p{idx+1}"
        else:
            bundle_id = f"cr:{parent_rule}_bundle"
            rule_id = f"{parent_rule}_bundle"
        
        bundle = {
            "id": bundle_id,
            "rule_id": rule_id,
            "parent_rule_id": None,
            "atom_type": "bundle",
            "section": section,
            "source": "CR",
            "atom_ids_in_order": chunk,
            "covers": chunk,
            "atom_count": len(chunk)
        }
        
        # Include assembled bundle text (verbatim: single newline separator)
        if include_text:
            text_parts = []
            for aid in chunk:
                if aid in atoms:
                    text_parts.append(atoms[aid].get("text", ""))
            bundle["bundle_text"] = "\n".join(text_parts)
        
        bundles.append(bundle)
    
    return bundles, None

def generate_bundles(include_text=False, max_atoms=30):
    """Generate all bundles for all parent rules."""
    print("Loading atoms...", flush=True)
    atoms, missing_files = load_all_atoms()
    
    if missing_files:
        print(f"Warning: {len(missing_files)} atom files not found")
    
    print(f"+ Loaded {len(atoms)} atoms", flush=True)
    
    # Find all parent rules
    parents = []
    for atom_id in atoms.keys():
        if atoms[atom_id].get("atom_type") == "parent":
            parents.append(atom_id)
    
    # Sort parents with natural sort key (section int, rule num int, suffix)
    parents = sorted(set(parents), key=rule_sort_key)
    print(f"+ Found {len(parents)} parent rules", flush=True)
    
    # Generate bundles
    bundles = []
    all_missing = []
    
    for parent_id in parents:
        family = get_rule_family(parent_id, atoms)
        if not family:
            continue
        
        bundle_list, missing = create_bundle(parent_id, family, atoms, include_text, max_atoms)
        
        if missing:
            all_missing.extend(missing)
            print(f"X {parent_id}: MISSING_ATOMS: {missing}", flush=True)
        else:
            bundles.extend(bundle_list)
    
    if all_missing:
        print(f"\nSTOP: {len(set(all_missing))} atoms missing across bundles")
        print(f"MISSING_ATOMS: {sorted(set(all_missing))}")
        return None
    
    # Write bundles to file
    if include_text:
        output_file = BUNDLE_OUTPUT_DIR / f"bundles_2026-01-29_with-text.jsonl"
    else:
        output_file = BUNDLE_OUTPUT_DIR / f"bundles_2026-01-29_id-only.jsonl"
    
    with open(output_file, "w", encoding="utf-8") as f:
        for bundle in bundles:
            f.write(json.dumps(bundle) + "\n")
    
    print(f"\n=== COMPLETE: Generated {len(bundles)} bundles", flush=True)
    print(f"Saved to: {output_file}", flush=True)
    
    # Summary by section
    sections = defaultdict(int)
    for bundle in bundles:
        sections[bundle["section"]] += 1
    
    print("\nBundle count by section:")
    for section in sorted(sections.keys()):
        print(f"  Section {section}: {sections[section]} bundles")
    
    return bundles

if __name__ == "__main__":
    import sys
    
    include_text = "--with-text" in sys.argv
    max_atoms = 30  # Default: split bundles larger than 30 atoms
    
    # Check for custom max_atoms setting
    for arg in sys.argv[1:]:
        if arg.startswith("--max-atoms="):
            try:
                max_atoms = int(arg.split("=")[1])
            except ValueError:
                pass
    
    bundles = generate_bundles(include_text=include_text, max_atoms=max_atoms)
    
    if bundles is None:
        sys.exit(1)
