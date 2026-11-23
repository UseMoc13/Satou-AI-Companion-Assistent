"""Display formats for the active read-only tool catalog."""
from dataclasses import asdict
import json

from satou.tools.registry import SafeToolRegistry


def format_tool_catalog(registry: SafeToolRegistry, *, as_json: bool = False) -> str:
    if as_json:
        return json.dumps([asdict(entry) for entry in registry.list_contracts()],
                          ensure_ascii=False, indent=2)
    return "\n".join(
        f"  {entry.name} — {entry.description} (parameter: {entry.parameter})"
        for entry in registry.list_tools()
    )
