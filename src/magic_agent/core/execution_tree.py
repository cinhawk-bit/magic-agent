from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import List, Optional


class CapsExceededError(RuntimeError):
    pass


@dataclass
class ExecutionCaps:
    max_depth: int = 5
    max_nodes: int = 1000
    max_children: int = 10
    max_duration_seconds: int = 300


@dataclass
class ExecutionNode:
    name: str
    depth: int
    parent: Optional[ExecutionNode] = None
    children: List[ExecutionNode] = field(default_factory=list)
    started_at: float = field(default_factory=lambda: time.time())
    ended_at: Optional[float] = None


class ExecutionTree:
    """
    Lightweight execution tree with capacity caps (depth/nodes/children/time).

    - Tracks total node count and root start time.
    - Enforces caps on additions.
    - No concurrency; suitable for deterministic planning/execution.
    """

    def __init__(self, caps: ExecutionCaps):
        self.caps = caps
        self.root = ExecutionNode(name="root", depth=0, parent=None)
        self.node_count = 1
        self._started_at = self.root.started_at

    def _check_duration(self) -> None:
        if self.caps.max_duration_seconds <= 0:
            return
        elapsed = time.time() - self._started_at
        if elapsed > self.caps.max_duration_seconds:
            raise CapsExceededError(f"Max duration exceeded: {elapsed:.2f}s > {self.caps.max_duration_seconds}s")

    def _check_add_child(self, parent: ExecutionNode) -> None:
        self._check_duration()
        if self.node_count + 1 > self.caps.max_nodes:
            raise CapsExceededError(f"Max nodes exceeded: {self.node_count + 1} > {self.caps.max_nodes}")
        if parent.depth + 1 > self.caps.max_depth:
            raise CapsExceededError(f"Max depth exceeded: {parent.depth + 1} > {self.caps.max_depth}")
        if len(parent.children) + 1 > self.caps.max_children:
            raise CapsExceededError(
                f"Max children exceeded for '{parent.name}': {len(parent.children) + 1} > {self.caps.max_children}"
            )

    def add_child(self, parent: ExecutionNode, name: str) -> ExecutionNode:
        """Add a child node enforcing caps; returns the new node."""
        self._check_add_child(parent)
        node = ExecutionNode(name=name, depth=parent.depth + 1, parent=parent)
        parent.children.append(node)
        self.node_count += 1
        return node

    def finish(self, node: Optional[ExecutionNode] = None) -> None:
        target = node or self.root
        target.ended_at = time.time()

