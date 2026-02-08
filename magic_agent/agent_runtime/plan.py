"""Plan and plan-step structures for agent execution."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class PlanStep:
    """Single action step for the agent runtime."""

    name: str
    tool: Optional[str] = None
    args: Dict[str, str] = field(default_factory=dict)
    status: str = "pending"  # pending | running | done | failed
    result: Optional[str] = None


@dataclass
class Plan:
    """An ordered set of steps."""

    goal: str
    steps: List[PlanStep] = field(default_factory=list)

    def add_step(self, step: PlanStep) -> None:
        self.steps.append(step)
