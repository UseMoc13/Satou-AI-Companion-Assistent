"""Read-only discovery of Satou tools and local SKILL.md descriptions.

Discovery never invokes tools or skills. Tool execution and approvals remain
owned by Satou's existing permission gateway and trusted runtime callers.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re

from satou.tools.registry import SafeToolRegistry

_MAX_SKILL_BYTES = 64 * 1024
_MAX_SKILLS = 100


@dataclass(frozen=True)
class ToolDescriptor:
    tool_id: str
    description: str
    category: str
    permission_tier: str
    parameter_summary: str
    side_effects: tuple[str, ...]
    read_only: bool


@dataclass(frozen=True)
class SkillDescriptor:
    name: str
    description: str
    path: str


class CapabilityDiscovery:
    """Expose bounded metadata, never executable handlers or raw skill bodies."""

    def __init__(self, registry: SafeToolRegistry, skill_roots: tuple[Path, ...] = ()):
        self._registry = registry
        self._skill_roots = tuple(Path(root).absolute() for root in skill_roots)

    def list_tools(self) -> tuple[ToolDescriptor, ...]:
        result = []
        for contract in self._registry.list_contracts():
            result.append(ToolDescriptor(
                tool_id=contract.tool_id,
                description=contract.description,
                category=contract.category,
                permission_tier=str(contract.permission_tier),
                parameter_summary=contract.parameter_summary,
                side_effects=tuple(contract.side_effects),
                read_only=(str(contract.permission_tier) == "local_read" and not contract.side_effects),
            ))
        return tuple(result)

    def find_tool(self, tool_id: str) -> ToolDescriptor | None:
        if not isinstance(tool_id, str) or not tool_id.strip():
            return None
        return next((item for item in self.list_tools() if item.tool_id == tool_id.strip()), None)

    def list_skills(self) -> tuple[SkillDescriptor, ...]:
        found: list[SkillDescriptor] = []
        seen: set[Path] = set()
        for root in self._skill_roots:
            if not root.is_dir() or root.is_symlink():
                continue
            try:
                candidates = sorted(root.glob("*/SKILL.md"), key=lambda p: p.as_posix().casefold())
            except OSError:
                continue
            for file_path in candidates:
                if len(found) >= _MAX_SKILLS:
                    return tuple(found)
                try:
                    resolved = file_path.resolve(strict=True)
                    if resolved in seen or not resolved.is_relative_to(root):
                        continue
                    if file_path.is_symlink() or not resolved.is_file() or resolved.stat().st_size > _MAX_SKILL_BYTES:
                        continue
                    raw = resolved.read_text(encoding="utf-8")
                except (OSError, UnicodeError, RuntimeError):
                    continue
                name, description = _skill_metadata(raw, file_path.parent.name)
                if not name or not description:
                    continue
                seen.add(resolved)
                found.append(SkillDescriptor(name=name[:100], description=description[:500], path=str(resolved)))
        return tuple(found)


def _skill_metadata(text: str, fallback_name: str) -> tuple[str, str]:
    """Extract only frontmatter name/description; never return instructions/body."""
    if not isinstance(text, str) or len(text) > _MAX_SKILL_BYTES:
        return "", ""
    match = re.match(r"\A---\s*\n(.*?)\n---\s*(?:\n|$)", text, flags=re.DOTALL)
    if not match:
        return "", ""
    fields: dict[str, str] = {}
    for line in match.group(1).splitlines():
        key, sep, value = line.partition(":")
        if sep and key.strip().lower() in {"name", "description"}:
            fields[key.strip().lower()] = value.strip().strip("\"'")
    name = fields.get("name", fallback_name).strip()
    description = fields.get("description", "").strip()
    if any(ord(char) < 32 and char not in "\t" for char in name + description):
        return "", ""
    return name, description
