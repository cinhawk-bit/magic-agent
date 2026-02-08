"""Minimal agent runtime loop (plan -> act -> observe)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from .memory import MemoryStore
from .plan import Plan, PlanStep
from .tools import ToolRegistry


@dataclass
class AgentRuntime:
    """Executes a plan using registered tools and stores outputs."""

    memory: MemoryStore
    tools: ToolRegistry

    def run(self, plan: Plan) -> None:
        for step in plan.steps:
            self._run_step(plan, step)

    def _run_step(self, plan: Plan, step: PlanStep) -> None:
        step.status = "running"
        if not step.tool:
            step.status = "failed"
            step.result = "No tool specified"
            return
        tool = self.tools.get(step.tool)
        if tool is None:
            step.status = "failed"
            step.result = f"Unknown tool: {step.tool}"
            return
        try:
            result = tool.handler(**step.args)
            step.status = "done"
            step.result = result
            self.memory.add_event(
                {
                    "goal": plan.goal,
                    "step": step.name,
                    "tool": step.tool,
                    "result": result,
                }
            )
        except Exception as exc:
            step.status = "failed"
            step.result = str(exc)

    def last_result(self) -> Optional[str]:
        if not self.memory.history:
            return None
        return self.memory.history[-1].get("result")
