from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from satou.agent.openhands.capability_discovery import CapabilityDiscovery
from satou.agent.openhands.personality_bridge import build_agent_instructions
from satou.tools.registry import SafeToolRegistry


class OpenHandsFoundationTests(unittest.TestCase):
    def test_capri_personality_bridge_preserves_character_and_permission_boundary(self):
        settings = SimpleNamespace(
            character_id="capri", name="Capri", assistant_enabled=True,
            companion_enabled=True, dialogue_tone="normal",
        )
        prompt = build_agent_instructions(settings)
        self.assertIn("Identitas karakter aktif: Capri", prompt)
        self.assertIn("BATAS EKSEKUSI AGENT", prompt)
        self.assertIn("tidak memberikan akses tool atau persetujuan", prompt)

    def test_personality_bridge_rejects_unmanaged_character(self):
        settings = SimpleNamespace(character_id="", name="Satou")
        with self.assertRaises(ValueError):
            build_agent_instructions(settings)

    def test_tool_discovery_is_metadata_only_and_reports_permission(self):
        with TemporaryDirectory() as tmp:
            registry = SafeToolRegistry(Path(tmp))
            discovery = CapabilityDiscovery(registry)
            tools = discovery.list_tools()
            self.assertEqual(
                {item.tool_id for item in tools},
                {"system_status", "workspace_files", "read_workspace_file"},
            )
            status = discovery.find_tool("system_status")
            self.assertIsNotNone(status)
            self.assertEqual(status.permission_tier, "local_read")
            self.assertTrue(status.read_only)
            self.assertEqual(status.side_effects, ())
            self.assertIsNone(discovery.find_tool("not_registered"))

    def test_skill_discovery_returns_metadata_not_instruction_body(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill = root / "repository-review"
            skill.mkdir()
            (skill / "SKILL.md").write_text(
                "---\nname: Repository Review\ndescription: Inspect repository structure safely.\n---\n"
                "Never expose this body as discovery metadata.\n",
                encoding="utf-8",
            )
            discovered = CapabilityDiscovery(SafeToolRegistry(root), (root,)).list_skills()
            self.assertEqual(len(discovered), 1)
            self.assertEqual(discovered[0].name, "Repository Review")
            self.assertEqual(discovered[0].description, "Inspect repository structure safely.")
            self.assertNotIn("Never expose", discovered[0].description)

    def test_skill_without_frontmatter_is_ignored(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill = root / "no-metadata"
            skill.mkdir()
            (skill / "SKILL.md").write_text("Just instructions, no metadata.", encoding="utf-8")
            self.assertEqual(CapabilityDiscovery(SafeToolRegistry(root), (root,)).list_skills(), ())


if __name__ == "__main__":
    unittest.main()
