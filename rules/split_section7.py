#!/usr/bin/env python3
"""Split Section 7 atoms and bundles by section number."""

import json
from pathlib import Path
from collections import defaultdict

def parse_concatenated_arrays(file_path):
    """Parse file with multiple concatenated JSON arrays."""
    lines = file_path.read_text(encoding='utf-8').splitlines()
    
    arrays = []
    bracket_depth = 0
    buffer = []
    
    for line in lines:
        buffer.append(line)
        bracket_depth += line.count('[') - line.count(']')
        
        # When we close an array (depth returns to 0)
        if bracket_depth == 0 and buffer:
            try:
                arr_text = '\n'.join(buffer)
                arr = json.loads(arr_text)
                if isinstance(arr, list):
                    arrays.append(arr)
                buffer = []
            except json.JSONDecodeError:
                pass  # might be incomplete, keep buffering
    
    # Flatten all arrays into one list
    all_items = []
    for arr in arrays:
        all_items.extend(arr)
    
    return all_items

def split_by_section(items, section_key='section'):
    """Group items by section number."""
    by_section = defaultdict(list)
    for item in items:
        section = item.get(section_key, 'unknown')
        by_section[section].append(item)
    return dict(by_section)

def write_jsonl(items, file_path):
    """Write items as JSONL (one JSON object per line)."""
    with open(file_path, 'w', encoding='utf-8') as f:
        for item in items:
            f.write(json.dumps(item, ensure_ascii=False) + '\n')

def write_json(item, file_path):
    """Write single item as pretty JSON."""
    with open(file_path, 'w', encoding='utf-8') as f:
        json.dump(item, f, ensure_ascii=False, indent=2)

def main():
    incoming = Path('rules/incoming')
    atoms_dir = Path('rules/atoms')
    bundles_dir = Path('rules/bundles')
    
    # Parse atoms
    print("Parsing atoms file...")
    atoms_file = incoming / 'section7_atoms.jsonl (all atoms 700–732).txt'
    all_atoms = parse_concatenated_arrays(atoms_file)
    print(f"Loaded {len(all_atoms)} atoms")
    
    # Split atoms by section
    atoms_by_section = split_by_section(all_atoms)
    print(f"Sections: {sorted(atoms_by_section.keys())}")
    
    # Write atoms per section
    print("\nWriting atom files...")
    for section, atoms in sorted(atoms_by_section.items()):
        output_file = atoms_dir / f'cr_{section}_atoms.jsonl'
        write_jsonl(atoms, output_file)
        print(f"  {output_file.name}: {len(atoms)} atoms")
    
    # Parse bundles (check if it's array or multiple objects)
    print("\nParsing bundles file...")
    bundles_file = incoming / 'section7_bundles.json (all bundles 700–732).txt'
    all_bundles = parse_concatenated_arrays(bundles_file)
    print(f"Loaded {len(all_bundles)} bundles")
    
    # Split bundles by section
    bundles_by_section = split_by_section(all_bundles)
    
    # Write bundles per section (one bundle = one file)
    print("\nWriting bundle files...")
    for section, bundles in sorted(bundles_by_section.items()):
        if len(bundles) == 1:
            # Single bundle for section
            output_file = bundles_dir / f'cr_{section}_bundle.json'
            write_json(bundles[0], output_file)
            print(f"  {output_file.name}: 1 bundle")
        else:
            # Multiple bundles? Unexpected but handle it
            print(f"  WARNING: Section {section} has {len(bundles)} bundles (expected 1)")
            for i, bundle in enumerate(bundles):
                output_file = bundles_dir / f'cr_{section}_bundle_{i+1}.json'
                write_json(bundle, output_file)
                print(f"    {output_file.name}")
    
    print("\n✓ Section 7 files split successfully!")
    print(f"Atoms: {len(atoms_by_section)} sections, {len(all_atoms)} total atoms")
    print(f"Bundles: {len(bundles_by_section)} sections, {len(all_bundles)} total bundles")

if __name__ == '__main__':
    main()
