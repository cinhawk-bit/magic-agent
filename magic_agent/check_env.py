from pathlib import Path

from dotenv import dotenv_values

from magic_agent.config import get_settings

if __name__ == "__main__":
    s = get_settings()
    print("OPENAI_API_KEY:", "SET" if s.openai_api_key else "MISSING")
    # Airtable
    import os as _os

    at_key = _os.environ.get("AIRTABLE_API_KEY")
    print("AIRTABLE_API_KEY:", "SET" if at_key else "MISSING")
    # Check whether `.env` contains the key without revealing it
    root_env = Path(__file__).resolve().parent.parent / ".env"
    if root_env.exists():
        vals = dotenv_values(str(root_env))
        has_key = bool(vals.get("OPENAI_API_KEY"))
        print(".env has OPENAI_API_KEY:", "YES" if has_key else "NO")
        has_at = bool(vals.get("AIRTABLE_API_KEY"))
        print(".env has AIRTABLE_API_KEY:", "YES" if has_at else "NO")
        print(".env keys:", ", ".join(sorted(vals.keys())))
    else:
        print(".env not found at", root_env)
    print("Embedding provider:", s.resolve_embedding_provider())
    print("LLM model:", s.llm_model)
    print("TOP_K:", s.top_k)
    print("Chunk size/overlap:", s.chunk_size, s.chunk_overlap)
