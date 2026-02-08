"""Airtable table schemas and helpers.

Defines allowed/required fields per table and normalization utilities.
"""

from __future__ import annotations

from typing import Dict, Iterable, Optional, Set


TABLE_LIBRARY = "Library"
TABLE_SYNERGY_LIBRARY = "Synergy Library"
TABLE_RULE_BOOKS = "Rule Books"
TABLE_MTG_RULES_GLOSSARY = "MTG_Rules_Glossary"


ALLOWED_FIELDS: Dict[str, Set[str]] = {
    TABLE_LIBRARY: {
        "Quantity",
        "Name",
        "Finish",
        "Condition",
        "Language",
        "Tags",
        "Edition Name",
        "Edition Code",
        "Multiverse Id",
        "Scryfall ID",
        "MTGO ID",
        "Collector Number",
        "Mana Value",
        "Colors",
        "Identities",
        "Types",
        "Sub-types",
        "Super-types",
        "Rarity",
        "Scryfall Oracle ID",
    },
    TABLE_SYNERGY_LIBRARY: {
        "Quantity",
        "Name",
        "Finish",
        "Condition",
        "Date Added",
        "Language",
        "Purchase Price",
        "Tags",
        "Edition Name",
        "Edition Code",
        "Multiverse Id",
        "Scryfall ID",
        "MTGO ID",
        "Collector Number",
        "Mana Value",
        "Colors",
        "Identities",
        "Types",
        "Sub-types",
        "Super-types",
        "Rarity",
        "Scryfall Oracle ID",
        "Synergy",
        "Rule Books",
    },
    TABLE_RULE_BOOKS: {
        "Title",
        "Rule Book File",
        "Description",
        "Library",
    },
    TABLE_MTG_RULES_GLOSSARY: {
        # Variant A
        "Rule Title",
        "Rule Description",
        "Definitions",
        "Revision Date",
        "Study Guide",
        "MTG_Rules_Glossary",
        # Variant B
        "rule_id",
        "section",
        "header",
        "rule_text",
        "keywords",
        "source_version",
        "Rule Book File",
        "summary",
        "glossary_terms",
    },
}


REQUIRED_FIELDS: Dict[str, Set[str]] = {
    TABLE_LIBRARY: {"Name"},
    TABLE_SYNERGY_LIBRARY: {"Name"},
    TABLE_RULE_BOOKS: {"Title", "Rule Book File"},
    TABLE_MTG_RULES_GLOSSARY: {"rule_id", "rule_text"},  # allow Variant B minimum
}


def allowed_fields_for(table: str) -> Set[str]:
    return ALLOWED_FIELDS.get(table, set())


def required_fields_for(table: str) -> Set[str]:
    return REQUIRED_FIELDS.get(table, set())


def normalize_color_identity(raw: Optional[str]) -> Optional[str]:
    if not raw:
        return None
    s = str(raw).upper()
    letters = "".join([c for c in s if c in {"W", "U", "B", "R", "G"}])
    return letters or None


def normalize_record(table: str, record: Dict[str, object]) -> Dict[str, object]:
    out: Dict[str, object] = {}
    # Copy allowed fields only
    allowed = allowed_fields_for(table)
    for k, v in record.items():
        if k in allowed:
            out[k] = v
    # Normalize tags to a clean comma-separated list
    if "Tags" in out and isinstance(out["Tags"], str):
        tags = [t.strip() for t in str(out["Tags"]).split(",") if t.strip()]
        out["Tags"] = ", ".join(tags)
    # Normalize color identity (Colors/Identities) to compact letters
    for key in ("Colors", "Identities"):
        if key in out and isinstance(out[key], str):
            norm = normalize_color_identity(str(out[key]))
            if norm:
                out["color_identity"] = norm
                break
    return out


__all__ = [
    "TABLE_LIBRARY",
    "TABLE_SYNERGY_LIBRARY",
    "TABLE_RULE_BOOKS",
    "TABLE_MTG_RULES_GLOSSARY",
    "allowed_fields_for",
    "required_fields_for",
    "normalize_record",
]