"""Tiny demo runner for the agent runtime.

Usage:
    python -m magic_agent.agent_runtime.demo --prompt "Explain the project"
"""

from __future__ import annotations

import argparse

from . import AgentRuntime, MemoryStore, Plan, PlanStep, build_default_registry


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a tiny agent demo")
    parser.add_argument("--prompt", default="Summarize the project", help="Prompt for the agent")
    args = parser.parse_args()

    memory = MemoryStore()
    tools = build_default_registry()
    runtime = AgentRuntime(memory=memory, tools=tools)

    plan = Plan(goal=f"Answer: {args.prompt}")
    plan.add_step(
        PlanStep(
            name="ask_agent",
            tool="ask_agent",
            args={"prompt": args.prompt},
        )
    )

    runtime.run(plan)
    result = runtime.last_result() or ""
    print(result)


if __name__ == "__main__":
    main()
