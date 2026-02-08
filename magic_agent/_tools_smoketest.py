import json

from .tools_api import call_tool, list_tools


def main():
    print("TOOLS:", json.dumps(list_tools(), ensure_ascii=False, indent=2))
    res = call_tool("quote_rule", rule_id="102.1")
    print("QUOTE:", json.dumps(res, ensure_ascii=False, indent=2))
    res2 = call_tool("preset_rules_sba_combat", top_k=6)
    # Print only size of context to keep output compact
    compact = {k: (v if k != "context" else len(v)) for k, v in res2.items()}
    print("PRESET:", json.dumps(compact, ensure_ascii=False, indent=2))

    # Two-pass rules query smoke
    r2p = call_tool(
        "ask_rules_two_pass",
        prompt="When do state-based actions check for lethal damage after combat? Explain deathtouch interactions.",
        terms=["state-based actions", "combat damage", "deathtouch"],
        rule_ids=["704.5"],
        top_k_first=6,
        top_k_second=4,
    )
    r2p_compact = {
        "answer_len": len((r2p or {}).get("answer", "")),
        "citations": (r2p or {}).get("citations", [])[:4],
        "context_count": len((r2p or {}).get("context", [])),
    }
    print("RULES_TWO_PASS:", json.dumps(r2p_compact, ensure_ascii=False, indent=2))

    # Scryfall ask chain smoke
    sf = call_tool(
        "ask_scryfall",
        prompt="Suggest budget GU experience enablers that fit Ezuri decks.",
        phrases=["experience counter", "proliferate"],
        mode="any",
        ci="GU",
        usd_max=5,
        max_results=10,
    )
    sf_compact = {
        "answer_len": len((sf or {}).get("answer", "")),
        "sources_count": len((sf or {}).get("sources", [])),
        "sample": (sf or {}).get("sources", [])[:3],
    }
    print("ASK_SCRYFALL:", json.dumps(sf_compact, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
