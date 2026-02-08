#!/usr/bin/env python3
"""
Query validation script: Test semantic search against Pinecone
"""

import os
import json
from dotenv import load_dotenv
from openai import OpenAI
from pinecone import Pinecone as PineconeClient

from magic_agent.embeddings_config import EMBEDDING_MODEL, EMBEDDING_DIMENSIONS

# Load environment variables
load_dotenv()

PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")
PINECONE_HOST = os.getenv("PINECONE_INDEX_HOST") or os.getenv("PINECONE_HOST")
PINECONE_INDEX = os.getenv("PINECONE_INDEX")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

def embed_query(client, query):
    """Embed query using OpenAI."""
    response = client.embeddings.create(
        input=query,
        model=EMBEDDING_MODEL,
        dimensions=EMBEDDING_DIMENSIONS
    )
    return response.data[0].embedding

def query_pinecone(queries, top_k=5):
    """Run semantic search queries against Pinecone."""
    openai_client = OpenAI(api_key=OPENAI_API_KEY)
    if not all([PINECONE_API_KEY, PINECONE_HOST, PINECONE_INDEX, OPENAI_API_KEY]):
        print("❌ Missing required environment variables!")
        return {}

    pinecone_client = PineconeClient(api_key=PINECONE_API_KEY)
    index = pinecone_client.Index(host=PINECONE_HOST)
    
    print("=" * 70)
    print("SEMANTIC SEARCH VALIDATION")
    print("=" * 70)
    
    results = {}
    
    for query in queries:
        print(f"\n🔍 Query: \"{query}\"")
        print("-" * 70)
        
        # Embed query
        embedding = embed_query(openai_client, query)
        
        # Search Pinecone
        try:
            search_results = index.query(
                vector=embedding,
                top_k=top_k,
                include_metadata=True,
                namespace=PINECONE_INDEX
            )
        except Exception as e:
            print(f"  Error querying: {e}")
            search_results = {"matches": []}
        
        results[query] = search_results
        
        # Display top results
        for i, match in enumerate(search_results.get("matches", [])[:top_k], 1):
            atom_id = match.get("id")
            score = match.get("score", 0)
            metadata = match.get("metadata", {})
            text_preview = metadata.get("text", "")[:80] + "..."
            
            print(f"  #{i} ({score:.3f}) {atom_id}")
            print(f"      {text_preview}")
    
    print("\n" + "=" * 70)
    return results

def validate_results(results, top_k=5):
    """Validate that expected rules appear in the top-K results."""
    expectations = {
        "new object when changing zones": ["cr:400.7", "cr:400.7a", "cr:400.7b"],
        "allowed to be cast find new object": ["cr:400.7h", "cr:400.7g"],
        "Aura leaves the battlefield": ["cr:400.7f"]
    }
    
    print("\n✅ VALIDATION RESULTS")
    print("=" * 70)
    
    all_pass = True
    
    for query, expected_ids in expectations.items():
        if query in results:
            matches = results[query].get("matches", [])
            top_ids = [m.get("id") for m in matches[:top_k] if m.get("id")]
            if top_ids:
                is_match = any(m in expected_ids for m in top_ids)
                status = "✓ PASS" if is_match else "✗ FAIL"
                print(f"{status}: \"{query}\"")
                print(f"       Expected: {expected_ids}")
                print(f"       Top {top_k}:   {top_ids}")
                if not is_match:
                    all_pass = False
            else:
                print(f"✗ FAIL: \"{query}\" (no results)")
                all_pass = False
    
    print("=" * 70)
    if all_pass:
        print("\n🎉 PIPELINE VALIDATED - All queries returned expected atoms!")
    else:
        print("\n⚠️  Some queries did not match expectations - check indexing")
    
    return all_pass

def main():
    queries = [
        "new object when changing zones",
        "allowed to be cast find new object",
        "Aura leaves the battlefield"
    ]
    top_k = 5
    results = query_pinecone(queries, top_k=top_k)
    validate_results(results, top_k=top_k)

if __name__ == "__main__":
    main()
