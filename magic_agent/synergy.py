from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

# Canonical synergy tags (human-facing) and machine signals.
# Keep these concise and focused on mechanical verbs.

CANONICAL_TAGS: set[str] = {
    "Life Loss",
    "Life Gain",
    "Drain",
    "+1/+1 Counters",
    "Death Triggers",
    "Combat Damage Triggers",
    "Tokens",
    "Card Draw",
    "Ramp",
    "Artifact/Enchantment Removal",
    "Graveyard",
    "Exile",
}

TAG_SYNONYMS: dict[str, str] = {
    # Drain archetype
    "life drain": "Drain",
    "drain": "Drain",
    "aristocrats": "Death Triggers",
    "life-siphon": "Drain",
    "life matters": "Life Gain",
    # Counters
    "+1/+1": "+1/+1 Counters",
    "+1/+1 counter": "+1/+1 Counters",
    "counters": "+1/+1 Counters",
    "proliferate": "+1/+1 Counters",  # often interacts; still keep as counters bucket
    # Events
    "death triggers": "Death Triggers",
    "dies": "Death Triggers",
    "when a creature dies": "Death Triggers",
    "combat damage": "Combat Damage Triggers",
    # Resources
    "draw": "Card Draw",
    "card draw": "Card Draw",
    "ramp": "Ramp",
    "mana": "Ramp",
    # Removal
    "remove artifact": "Artifact/Enchantment Removal",
    "remove enchantment": "Artifact/Enchantment Removal",
}


@dataclass(frozen=True)
class Signals:
    sources: set[str]
    payoffs: set[str]


def normalize_tags(tags: Iterable[str] | None) -> list[str]:
    """Normalize a freeform tag list to the canonical set.

    - Applies case-folding, trims, maps synonyms.
    - Filters to known canonical tags, preserving deduped order.
    """
    seen: set[str] = set()
    out: list[str] = []
    for t in tags or []:
        t2 = str(t).strip().lower()
        if not t2:
            continue
        mapped = TAG_SYNONYMS.get(t2, None)
        # Try contains-based mapping for common phrases
        if mapped is None:
            for k, v in TAG_SYNONYMS.items():
                if k in t2:
                    mapped = v
                    break
        label = mapped or t2.title()
        if label in CANONICAL_TAGS and label not in seen:
            out.append(label)
            seen.add(label)
    return out


def extract_signals(oracle_text: str | None) -> Signals:
    """Extract machine-readable signals from oracle text.

    Signals are coarse-grained mechanical verbs used for reasoning:
    - sources: events or effects a card emits (e.g., causes life loss, creates counters)
    - payoffs: rewards or triggers responding to events (e.g., gain life when opponents lose life)
    """
    text = (oracle_text or "").lower()
    src: set[str] = set()
    pay: set[str] = set()

    # Life loss / drain engines
    if "target opponent loses" in text or "opponent loses" in text or "lose life" in text:
        src.add("causes_opponent_life_loss")
    if "whenever an opponent loses life" in text:
        pay.add("life_loss_trigger")
        if "you gain" in text or "gain that much life" in text:
            pay.add("gains_life")
            pay.add("drain_engine")

    # Life gain sources
    if "you gain" in text and "life" in text:
        src.add("gains_life")

    # Counters
    if "+1/+1 counter" in text or "+1/+1 counters" in text:
        src.add("creates_plus1_counters")
    if "proliferate" in text:
        src.add("proliferate")

    # Death triggers
    if "dies" in text or "when a creature dies" in text:
        pay.add("death_trigger")

    # Combat damage triggers
    if "whenever this creature deals combat damage" in text or "combat damage to a player" in text:
        pay.add("combat_damage_trigger")

    # Tokens
    if "create" in text and "token" in text:
        src.add("creates_tokens")

    return Signals(sources=src, payoffs=pay)
