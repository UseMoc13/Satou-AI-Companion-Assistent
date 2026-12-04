"""H34-A contracts, legacy dispatch and proposal boundaries."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from satou.tools.contracts import PermissionTier
from satou.tools.planner import PROPOSAL_SCHEMA, propose_tool
from satou.tools.registry import SafeToolRegistry, ToolValidationError
from templates.tool_template import ExampleTextLength


class ToolContractTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.registry = SafeToolRegistry(Path(folder))

    def test_catalog_and_planner_publish_only_the_existing_allowlist(self):
        contracts = self.registry.list_contracts()
        ids = ["system_status", "workspace_files", "read_workspace_file"]
        self.assertEqual([contract.tool_id for contract in contracts], ids)
        self.assertEqual([contract.summary() for contract in contracts], list(self.registry.list_tools()))
        self.assertEqual(PROPOSAL_SCHEMA["properties"]["tool"]["enum"], ["none", *ids])
        for contract in contracts:
            self.assertEqual(contract.permission_tier, PermissionTier.LOCAL_READ)
            self.assertEqual(contract.side_effects, ())
            self.assertTrue(contract.category)
            self.assertTrue(contract.description)
            self.assertFalse(contract.parameter_schema["additionalProperties"])
            self.assertFalse(contract.result_schema["additionalProperties"])
            json.dumps(contract.parameter_schema)
            json.dumps(contract.result_schema)

    def test_catalog_inspection_cannot_change_validation(self):
        file_contract = self.registry.list_contracts()[-1]
        file_contract.parameter_schema["required"].clear()
        with self.assertRaises(ToolValidationError):
            self.registry.validate("read_workspace_file", {})
        self.assertEqual(self.registry.list_contracts()[-1].parameter_schema["required"], ["path"])

    def test_dispatch_preserves_result_keys_and_does_not_call_a_handler_on_validation(self):
        with patch("satou.tools.registry.read_text", return_value="Synthetic content") as read:
            self.registry.validate("read_workspace_file", {"path": "sample.txt"})
            read.assert_not_called()
            result = self.registry.execute("read_workspace_file", {"path": "sample.txt"})
            read.assert_called_once_with("sample.txt", self.registry.workspace)
        self.assertEqual(result, {"path": "sample.txt", "content": "Synthetic content"})
        self.assertEqual(self.registry.execute("workspace_files"), {"files": [], "truncated": False})
        self.assertEqual(set(self.registry.execute("system_status")), {"os", "release", "python", "architecture"})

    def test_planner_reads_catalog_without_dispatching(self):
        local = Mock()
        local._post.return_value = {"message": {"content": json.dumps({
            "tool": "read_workspace_file", "arguments": {"path": "sample.txt"}, "reason": "Baca contoh",
        })}}
        with patch("satou.tools.registry.read_text") as read:
            proposal = propose_tool(local, "mock", "Baca sample.txt", self.registry)
            read.assert_not_called()
        self.assertEqual(proposal.name, "read_workspace_file")
        prompt = local._post.call_args.args[1]["messages"][0]["content"]
        for contract in self.registry.list_contracts():
            self.assertIn(contract.tool_id, prompt)
            self.assertIn(contract.description, prompt)

    def test_template_implements_contract_and_is_unavailable_through_registry(self):
        example = ExampleTextLength()
        example.validate({"text": "contoh"})
        self.assertEqual(example.run(self.registry.workspace, {"text": "contoh"}), {"length": 6})
        with self.assertRaises(ToolValidationError):
            example.validate({"text": 6})
        with self.assertRaises(ToolValidationError):
            self.registry.execute(example.contract.tool_id, {"text": "contoh"})


if __name__ == "__main__":
    unittest.main()
