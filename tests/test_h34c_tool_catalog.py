"""The CLI publishes the active catalog without validating or running tools."""
import json
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from satou.cli import handle_command
from satou.tools.registry import SafeToolRegistry


class ToolCatalogTests(unittest.TestCase):
    def setUp(self):
        workspace = Path(self.enterContext(TemporaryDirectory()))
        self.registry = SafeToolRegistry(workspace)
        self.settings = SimpleNamespace(workspace=workspace, assistant_enabled=True)
        self.assistant = SimpleNamespace(settings=self.settings)

    def capture(self, command):
        with redirect_stdout(StringIO()) as output:
            self.assertTrue(handle_command(command, self.assistant))
        return output.getvalue()

    def test_json_matches_registered_contracts_without_dispatch(self):
        with (patch.object(SafeToolRegistry, "validate") as validate,
              patch.object(SafeToolRegistry, "execute") as execute):
            catalog = json.loads(self.capture("/tools --json"))
        validate.assert_not_called()
        execute.assert_not_called()
        contracts = self.registry.list_contracts()
        self.assertEqual([row["tool_id"] for row in catalog], [entry.tool_id for entry in contracts])
        for row, entry in zip(catalog, contracts, strict=True):
            self.assertEqual(row["description"], entry.description)
            self.assertEqual(row["category"], entry.category)
            self.assertEqual(row["permission_tier"], "local_read")
            self.assertEqual(row["parameter_schema"], entry.parameter_schema)
            self.assertEqual(row["result_schema"], entry.result_schema)
            self.assertEqual(row["side_effects"], [])

    def test_assistant_mode_applies_to_catalog(self):
        self.settings.assistant_enabled = False
        with patch.object(SafeToolRegistry, "list_contracts") as contracts:
            self.assertIn("Mode Assistant nonaktif", self.capture("/tools --json"))
        contracts.assert_not_called()

    def test_summary_and_help_keep_existing_entry_points(self):
        self.assertEqual(self.capture("/tools").splitlines(), [
            f"  {spec.name} — {spec.description} (parameter: {spec.parameter})"
            for spec in self.registry.list_tools()
        ])
        self.assertIn("/tools --json", self.capture("/help"))


if __name__ == "__main__":
    unittest.main()
