#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MTG Rules Atoms → Pinecone Ingestion Script
Reads atoms from JSONL, embeds via OpenAI, upserts to Pinecone, logs results.
"""

import json
import os
import sys
import io

# Force UTF-8 encoding on Windows
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv
from openai import OpenAI
from pinecone import Pinecone as PineconeClient

# Load environment variables
load_dotenv()

PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")
PINECONE_HOST = os.getenv("PINECONE_HOST")
PINECONE_INDEX = os.getenv("PINECONE_INDEX")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "text-embedding-3-large")
EMBEDDING_DIMENSION = int(os.getenv("EMBEDDING_DIMENSION", "3072"))

# Paths
ATOMS_DIR = Path(__file__).parent / "atoms"
INGEST_LOG_DIR = Path(__file__).parent / "ingest_logs"
INGEST_LOG_DIR.mkdir(exist_ok=True)

def read_atoms(file_path):
    """Read atoms from JSONL file."""
    atoms = []
    with open(file_path, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                atoms.append(json.loads(line))
    return atoms

def embed_text(client, text):
    """Embed text using OpenAI."""
    response = client.embeddings.create(
        input=text,
        model=EMBEDDING_MODEL,
        dimensions=EMBEDDING_DIMENSION
    )
    return response.data[0].embedding

def ingest_to_pinecone(atoms):
    """Embed atoms and upsert to Pinecone in batches."""
    import time
    
    openai_client = OpenAI(api_key=OPENAI_API_KEY)
    pinecone_client = PineconeClient(api_key=PINECONE_API_KEY)
    index = pinecone_client.Index(host=PINECONE_HOST)
    
    upserted_ids = []
    failures = []
    batch_size = 150
    
    print(f"Processing {len(atoms)} atoms in batches of {batch_size}...")
    
    for batch_start in range(0, len(atoms), batch_size):
        batch_end = min(batch_start + batch_size, len(atoms))
        batch = atoms[batch_start:batch_end]
        batch_num = (batch_start // batch_size) + 1
        total_batches = (len(atoms) + batch_size - 1) // batch_size
        
        print(f"\n📦 Batch {batch_num}/{total_batches} ({len(batch)} atoms)...")
        
        vectors_to_upsert = []
        
        for i, atom in enumerate(batch):
            try:
                atom_id = atom["id"]
                atom_text = atom["text"]
                
                # Embed
                embedding = embed_text(openai_client, atom_text)
                
                # Prepare metadata
                metadata = {
                    k: v for k, v in atom.items() 
                    if k not in ["text", "id"] and v is not None
                }
                metadata["text"] = atom_text
                
                vectors_to_upsert.append((atom_id, embedding, metadata))
                print(f"  [{batch_start + i + 1}/{len(atoms)}] Embedded {atom_id}")
                
            except Exception as e:
                failures.append({"id": atom["id"], "error": str(e)})
                print(f"  [{batch_start + i + 1}/{len(atoms)}] ✗ {atom['id']}: {e}")
        
        # Batch upsert
        if vectors_to_upsert:
            try:
                index.upsert(vectors=vectors_to_upsert, namespace="default")
                upserted_ids.extend([v[0] for v in vectors_to_upsert])
                print(f"  ✓ Upserted {len(vectors_to_upsert)} vectors to Pinecone")
            except Exception as e:
                print(f"  ✗ Batch upsert failed: {e}")
                for vector_id, _, _ in vectors_to_upsert:
                    failures.append({"id": vector_id, "error": f"Batch upsert failed: {e}"})
        
        # Rate limiting: small delay between batches
        if batch_end < len(atoms):
            time.sleep(0.5)
    
    return upserted_ids, failures

def create_ingestion_log(atoms_file, atoms, upserted_ids, failures):
    """Create ingestion log."""
    timestamp = datetime.utcnow().isoformat() + "Z"
    
    # Extract rule code from filename (e.g., cr_400_7_atoms.jsonl -> 400-7)
    rule_code = atoms_file.stem.replace("cr_", "").replace("_atoms", "").replace("_", "-")
    
    log_entry = {
        "timestamp": timestamp,
        "atoms_file": atoms_file.name,
        "index_name": PINECONE_INDEX,
        "host": PINECONE_HOST,
        "embedding_model": EMBEDDING_MODEL,
        "embedding_dimension": EMBEDDING_DIMENSION,
        "total_atoms": len(atoms),
        "successfully_upserted": len(upserted_ids),
        "failures": len(failures),
        "upserted_ids": upserted_ids,
        "failed_atoms": failures
    }
    
    # Filename: pinecone_ingest_log_2026-01-14_400-7.json
    date_str = datetime.utcnow().strftime("%Y-%m-%d")
    log_file = INGEST_LOG_DIR / f"pinecone_ingest_log_{date_str}_{rule_code}.json"
    
    with open(log_file, "w") as f:
        json.dump(log_entry, f, indent=2)
    
    print(f"\n✓ Ingestion log saved: {log_file}")
    return log_file

def main():
    print("=" * 60)
    print("MTG Rules Atoms → Pinecone Ingestion")
    print("=" * 60)
    
    # Get filename from command line or use default
    if len(sys.argv) > 1:
        atoms_file = ATOMS_DIR / sys.argv[1]
    else:
        # Default: auto-detect latest atoms file
        atoms_files = sorted(ATOMS_DIR.glob("cr_*_atoms.jsonl"))
        if not atoms_files:
            print("❌ No atoms files found in atoms/")
            return False
        atoms_file = atoms_files[-1]
    
    if not atoms_file.exists():
        print(f"❌ File not found: {atoms_file}")
        return False
    
    # Validate environment
    if not all([PINECONE_API_KEY, OPENAI_API_KEY, PINECONE_HOST]):
        print("❌ Missing required environment variables!")
        return False
    
    # Read atoms
    print(f"\n📖 Reading atoms from {atoms_file.name}...")
    atoms = read_atoms(atoms_file)
    print(f"   Loaded {len(atoms)} atoms")
    
    # Ingest
    print(f"\n🔄 Ingesting to Pinecone ({PINECONE_INDEX})...")
    upserted_ids, failures = ingest_to_pinecone(atoms)
    
    # Log results
    print(f"\n📋 Creating ingestion log...")
    log_file = create_ingestion_log(atoms_file, atoms, upserted_ids, failures)
    
    # Summary
    print("\n" + "=" * 60)
    print(f"✓ Successfully upserted: {len(upserted_ids)}/{len(atoms)}")
    if failures:
        print(f"✗ Failures: {len(failures)}")
    print("=" * 60)
    
    return len(failures) == 0

if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
