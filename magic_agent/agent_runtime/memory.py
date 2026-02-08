"""Minimal in-memory store for agent context."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass
class MemoryStore:
    """A small, mutable store for agent state and notes."""

    facts: Dict[str, Any] = field(default_factory=dict)
    notes: List[str] = field(default_factory=list)
    history: List[Dict[str, Any]] = field(default_factory=list)

    def add_note(self, note: str) -> None:
        self.notes.append(note)

    def set_fact(self, key: str, value: Any) -> None:
        self.facts[key] = value

    def add_event(self, event: Dict[str, Any]) -> None:
        self.history.append(event)
