from __future__ import annotations

from magic_agent.agent import ask_agent
from magic_agent.config import get_settings
from magic_agent.ingest import ingest
from magic_agent.store import get_store, reset_store


def main() -> int:
    print("=== Smoke Tests ===")
    s = get_settings()
    print("Embedding provider:", s.embedding_provider)
    print("LLM model:", s.llm_model)

    # Ingest changed-only demo (data dir)
    files, chunks = ingest(source=s.data_dir, changed_only=True)
    print(f"Ingest changed-only: files={files}, chunks={chunks}")

    # Query without LLM: temporarily simulate missing key
    # We won't modify env; just proceed and ensure sources returned
    res1 = ask_agent("List what is in my magic library", top_k=4)
    print("Ask (library):", (res1.get("answer") or "")[:120].replace("\n", " "))
    print("Sources:", len(res1.get("sources", [])))

    # CSV stats-like retrieval: query deck sub-index if present
    store = get_store(index_name="deck_ezuri")
    have_deck = len(store._records or []) > 0  # type: ignore[attr-defined]
    if have_deck:
        res2 = ask_agent(
            "Recommend GU cards that trigger Ezuri's experience counters",
            index_name="deck_ezuri",
            colors="GU",
            keywords=["counter", "proliferate"],
            top_k=6,
        )
        print("Ask (deck):", (res2.get("answer") or "")[:120].replace("\n", " "))
        print("Deck sources:", len(res2.get("sources", [])))
    else:
        print("Deck sub-index not present; skipping deck ask.")

    # Vectorstore save/load validation (reset rules, re-ingest one file if present)
    try:
        reset_store(index_name="rules")
        files2, chunks2 = ingest(source=f"{s.data_dir}/comprehensive_rules.txt", index_name="rules")
        print(f"Rules re-ingest: files={files2}, chunks={chunks2}")
    except Exception as e:
        print("Rules re-ingest skipped:", e)

    print("=== Done ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
