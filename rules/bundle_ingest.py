#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MTG Rules Bundles → Pinecone Ingestion Script
Reads bundles from JSONL, upserts to Pinecone (no embedding), logs results.
LANE: BUNDLES_DERIVED - Bundles are derived views, not canonical.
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
from pinecone import Pinecone as PineconeClient
from openai import OpenAI

# Load environment variables
load_dotenv()

PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")
PINECONE_HOST = os.getenv("PINECONE_HOST")
PINECONE_INDEX = os.getenv("PINECONE_INDEX")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "text-embedding-3-large")
EMBEDDING_DIMENSION = int(os.getenv("EMBEDDING_DIMENSION", "3072"))

# Paths
BUNDLES_DIR = Path(__file__).parent / "bundles"
INGEST_LOG_DIR = Path(__file__).parent / "ingest_logs"
INGEST_LOG_DIR.mkdir(exist_ok=True)

def read_bundles(file_path):
    """Read bundles from JSONL file."""
    bundles = []
    with open(file_path, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                bundles.append(json.loads(line))
    return bundles

def embed_text(client, text):
    """Embed text using OpenAI."""
    response = client.embeddings.create(
        input=text,
        model=EMBEDDING_MODEL,
        dimensions=EMBEDDING_DIMENSION
    )
    return response.data[0].embedding

def ingest_to_pinecone(bundles):
    """Embed bundles and upsert to Pinecone in batches."""
    import time
    
    openai_client = OpenAI(api_key=OPENAI_API_KEY)
    pinecone_client = PineconeClient(api_key=PINECONE_API_KEY)
    index = pinecone_client.Index(host=PINECONE_HOST)
    
    upserted_ids = []
    failures = []
    batch_size = 150
    
    print(f"Processing {len(bundles)} bundles in batches of {batch_size}...")
    
    for batch_start in range(0, len(bundles), batch_size):
        batch_end = min(batch_start + batch_size, len(bundles))
        batch = bundles[batch_start:batch_end]
        batch_num = (batch_start // batch_size) + 1
        total_batches = (len(bundles) + batch_size - 1) // batch_size
        
        print(f"\n📦 Batch {batch_num}/{total_batches} ({len(batch)} bundles)...")
        
        vectors_to_upsert = []
        
        for bundle in batch:
            bundle_id = bundle.get("id")
            
            # Use rule_id as embedding text (stable, representative of the bundle)
            text_to_embed = bundle.get("rule_id", bundle_id)
            
            try:
                vector = embed_text(openai_client, text_to_embed)
            except Exception as e:
                print(f"    ⚠️  Embedding failed for {bundle_id}: {e}")
                failures.append(bundle_id)
                continue
            
            metadata = {
                "rule_id": bundle.get("rule_id"),
                "atom_type": bundle.get("atom_type"),
                "section": bundle.get("section"),
                "source": bundle.get("source"),
                "atom_ids_in_order": json.dumps(bundle.get("atom_ids_in_order", [])),
                "covers": json.dumps(bundle.get("covers", [])),
                "atom_count": bundle.get("atom_count", 0),
                "parent_rule_id": bundle.get("parent_rule_id"),
            }
            
            # Include bundle_text if present
            if "bundle_text" in bundle:
                metadata["bundle_text"] = bundle.get("bundle_text", "")
            
            vectors_to_upsert.append({
                "id": bundle_id,
                "values": vector,
                "metadata": metadata
            })
        
        try:
            index.upsert(vectors=vectors_to_upsert)
            print(f"  ✅ Upserted {len(vectors_to_upsert)} bundles")
            upserted_ids.extend([v["id"] for v in vectors_to_upsert])
        except Exception as e:
            print(f"  ❌ Error upserting batch: {e}")
            failures.extend([v["id"] for v in vectors_to_upsert])
        
        time.sleep(0.5)
    
    return upserted_ids, failures

def main():
    bundle_file = BUNDLES_DIR / "bundles_2026-01-29_id-only.jsonl"
    
    if not bundle_file.exists():
        print(f"❌ Bundle file not found: {bundle_file}")
        sys.exit(1)
    
    print(f"📂 Reading bundles from: {bundle_file}")
    bundles = read_bundles(bundle_file)
    print(f"✅ Loaded {len(bundles)} bundles")
    
    print(f"\n🔗 Connecting to Pinecone...")
    print(f"   Index: {PINECONE_INDEX}")
    print(f"   Host: {PINECONE_HOST}")
    
    upserted_ids, failures = ingest_to_pinecone(bundles)
    
    # Summary
    print(f"\n{'='*60}")
    print(f"INGESTION SUMMARY")
    print(f"{'='*60}")
    print(f"Total bundles:    {len(bundles)}")
    print(f"Upserted:         {len(upserted_ids)}")
    print(f"Failures:         {len(failures)}")
    
    if failures:
        print(f"\n❌ Failed bundle IDs:")
        for bundle_id in failures[:10]:
            print(f"   - {bundle_id}")
        if len(failures) > 10:
            print(f"   ... and {len(failures) - 10} more")
    else:
        print(f"\n✅ All bundles ingested successfully!")
    
    # Log results
    log_file = INGEST_LOG_DIR / f"bundle_ingest_{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}.json"
    with open(log_file, "w", encoding="utf-8") as f:
        json.dump({
            "timestamp": datetime.now().isoformat(),
            "total_bundles": len(bundles),
            "upserted_count": len(upserted_ids),
            "failure_count": len(failures),
            "failed_ids": failures,
            "source_file": str(bundle_file)
        }, f, indent=2)
    
    print(f"\n📝 Log saved to: {log_file}")

if __name__ == "__main__":
    main()
