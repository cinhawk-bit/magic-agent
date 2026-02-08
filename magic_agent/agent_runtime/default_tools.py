"""Default tool wiring for the agent runtime."""

from __future__ import annotations

import json
from typing import Any, Dict

from .. import tools_api
from .tools import Tool, ToolRegistry


def _as_json(payload: Dict[str, Any]) -> str:
    return json.dumps(payload, ensure_ascii=False)


def build_default_registry() -> ToolRegistry:
    """Register a minimal set of tools backed by existing APIs."""
    registry = ToolRegistry()

    registry.register(
        Tool(
            name="ask_agent",
            description="General ask using the RAG pipeline.",
            handler=lambda prompt: _as_json(
                tools_api.tool_ask_rules_two_pass(prompt=prompt)
            ),
        )
    )

    registry.register(
        Tool(
            name="quote_rule",
            description="Quote a specific rules chunk by rule id.",
            handler=lambda rule_id, section=None: _as_json(
                tools_api.tool_quote_rule(rule_id=rule_id, section=section)
            ),
        )
    )

    registry.register(
        Tool(
            name="ask_rules_two_pass",
            description="Two-pass rules query with citations.",
            handler=lambda prompt, tags=None, terms=None, rule_ids=None: _as_json(
                tools_api.tool_ask_rules_two_pass(
                    prompt=prompt,
                    tags=tags,
                    terms=terms,
                    rule_ids=rule_ids,
                )
            ),
        )
    )

    return registry
