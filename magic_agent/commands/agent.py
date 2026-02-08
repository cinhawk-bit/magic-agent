import typer

from ..agent_runtime import AgentRuntime, MemoryStore, Plan, PlanStep, build_default_registry

agent = typer.Typer(help="Agent runtime tools")


@agent.command(name="demo")
def agent_demo(
    prompt: str = typer.Option("Summarize the project", "--prompt", help="Prompt for the agent"),
):
    """Run a small agent demo using the default tool registry."""
    memory = MemoryStore()
    tools = build_default_registry()
    runtime = AgentRuntime(memory=memory, tools=tools)

    plan = Plan(goal=f"Answer: {prompt}")
    plan.add_step(
        PlanStep(
            name="ask_agent",
            tool="ask_agent",
            args={"prompt": prompt},
        )
    )

    runtime.run(plan)
    result = runtime.last_result() or ""
    typer.echo(result)
