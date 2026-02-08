"""Tool registry for agent actions."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Dict, Optional


@dataclass
class Tool:
    """Single callable tool."""

    name: str
    description: str
    handler: Callable[..., str]


class ToolRegistry:
    """Registry of tools available to the agent runtime."""

    def __init__(self) -> None:
        self._tools: Dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        self._tools[tool.name] = tool

    def get(self, name: str) -> Optional[Tool]:
        return self._tools.get(name)

    def names(self) -> list[str]:
        return sorted(self._tools.keys())
