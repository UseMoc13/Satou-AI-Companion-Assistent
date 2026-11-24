"""H39-C1: trusted terminal consent + REAL local read-only workspace listing.

All tool execution occurs against an isolated tempfile workspace. No LLM,
cloud, screenshot, camera, user SQLite, or real user workspace is accessed.
"""
import io
import unittest
from contextlib import redirect_stdout
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from satou.cli import handle_command
from satou.core.trusted_workspace_listing_h39 import (
    execute_approved_workspace_listing, handle_workspace_receipt_command,
    trusted_receipt_terminal_turn, in_trusted_receipt_terminal_turn,
)
from satou.evaluation.scoped_evidence_receipts_h39 import (
    EvidenceDomain, EvidenceScope, ReceiptLedger,
)
from satou.tools.permission_gateway import ToolPermissionGateway
from satou.tools.registry import SafeToolRegistry


_SCOPE = EvidenceScope("session-test-001", "turn-test-001", "satou")


class FakeAI:
    def __init__(self, workspace: Path, *, enabled=True, assistant=True,
                 character="satou"):
        self.settings = SimpleNamespace(
            workspace=workspace, character_id=character,
            workspace_receipts_enabled=enabled,
            assistant_enabled=assistant,
        )
        self.history = [{"role": "user", "content": "LOCAL-PRIVATE-HISTORY"}]
        self.memory = object()


def approved_gateway(registry, name="workspace_files", args=None):
    if args is None:
        args = {}
    gateway = ToolPermissionGateway(
        registry, name, args, available=lambda: True,
    )
    preview = gateway.preview
    if not gateway.approve(preview, terminal_accepted=True):
        raise AssertionError("Expected a valid local approved test preview")
    return gateway, preview


class TrustedWorkspaceListingTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = TemporaryDirectory()
        self.addCleanup(self.tempdir.cleanup)
        self.workspace = Path(self.tempdir.name)
        (self.workspace / "alpha.txt").write_text(
            "PRIVATE FILE CONTENT NEVER DISPLAY", encoding="utf-8",
        )
        (self.workspace / "beta.py").write_text("print('hello')", encoding="utf-8")
        (self.workspace / "image.png").write_bytes(b"fake image bytes")
        (self.workspace / "nested.txt").mkdir()
        self.ai = FakeAI(self.workspace)

    def call_cli(self, command, *, accepted=True):
        buf = io.StringIO()
        with (
            patch("satou.core.manual_mode_preview_h39.handle_mode_preview",
                  return_value=False),
            patch("satou.core.dual_model_chat_runtime_h39.handle_dual_model_command",
                  return_value=False),
            patch(
                "satou.tools.terminal_confirmation_s15.require_exact_terminal_token",
                return_value=accepted,
            ) as confirm,
            redirect_stdout(buf),
            trusted_receipt_terminal_turn(),
        ):
            handled = handle_command(command, self.ai)
        return handled, buf.getvalue(), confirm.call_count

    def test_actual_approved_gateway_executes_registry_once(self):
        registry = SafeToolRegistry(self.workspace)
        gateway, preview = approved_gateway(registry)
        seen = []
        original = registry.execute
        def counted(name, args):
            seen.append((name, args))
            return original(name, args)
        with patch.object(registry, "execute", side_effect=counted):
            result = execute_approved_workspace_listing(
                gateway, preview, scope=_SCOPE,
            )
        self.assertEqual(seen, [("workspace_files", {})])
        self.assertEqual(result.outcome, "succeeded")
        self.assertEqual(result.file_count, 2)
        self.assertFalse(result.truncated)
        self.assertTrue(result.verified_this_turn)
        self.assertFalse(result.verified_after_turn)
        self.assertFalse(result.contents_claim_supported)

    def test_full_cli_requires_exact_terminal_consent_and_emits_counts(self):
        handled, output, confirmations = self.call_cli(
            "/tool-receipt workspace_files",
        )
        self.assertTrue(handled)
        self.assertEqual(confirmations, 1)
        self.assertIn("outcome=succeeded", output)
        self.assertIn("files=2", output)
        self.assertIn("scoped_receipt=true", output)
        self.assertIn("after_turn=false", output)
        self.assertIn("file_contents_supported=false", output)
        self.assertIn("no cloud upload", output)
        self.assertNotIn("alpha.txt", output)
        self.assertNotIn("PRIVATE FILE CONTENT", output)
        self.assertNotIn("LOCAL-PRIVATE-HISTORY", output)

    def test_default_feature_off_does_not_show_confirmation_or_execute(self):
        self.ai.settings.workspace_receipts_enabled = False
        with patch.object(SafeToolRegistry, "execute",
                          side_effect=AssertionError("must not read")):
            handled, output, asked = self.call_cli(
                "/tool-receipt workspace_files",
            )
        self.assertTrue(handled)
        self.assertEqual(asked, 0)
        self.assertIn("SATOU_WORKSPACE_RECEIPTS_ENABLED=true", output)

    def test_assistant_disabled_blocks_before_tool_gateway(self):
        self.ai.settings.assistant_enabled = False
        with patch.object(SafeToolRegistry, "execute",
                          side_effect=AssertionError("must not read")):
            handled, output, asked = self.call_cli(
                "/tool-receipt workspace_files",
            )
        self.assertTrue(handled)
        self.assertEqual(asked, 0)
        self.assertIn("Mode Assistant nonaktif", output)

    def test_cancelled_terminal_confirmation_never_executes(self):
        with patch.object(SafeToolRegistry, "execute",
                          side_effect=AssertionError("must not read")):
            handled, output, asked = self.call_cli(
                "/tool-receipt workspace_files", accepted=False,
            )
        self.assertTrue(handled)
        self.assertEqual(asked, 1)
        self.assertIn("Tidak disetujui", output)
        self.assertNotIn("scoped_receipt=true", output)

    def test_unapproved_gateway_attempt_produces_no_successful_receipt(self):
        registry = SafeToolRegistry(self.workspace)
        gateway = ToolPermissionGateway(
            registry, "workspace_files", {}, available=lambda: True,
        )
        with patch.object(registry, "execute",
                          side_effect=AssertionError("tool must not run")):
            summary = execute_approved_workspace_listing(
                gateway, gateway.preview, scope=_SCOPE,
            )
        self.assertEqual(summary.outcome, "failed")
        self.assertFalse(summary.verified_this_turn)
        self.assertFalse(summary.verified_after_turn)
        self.assertFalse(summary.contents_claim_supported)

    def test_forged_preview_object_not_consumed_and_never_executes(self):
        registry = SafeToolRegistry(self.workspace)
        gateway, preview = approved_gateway(registry)
        clone = replace(preview)
        with patch.object(registry, "execute",
                          side_effect=AssertionError("tool must not run")):
            with self.assertRaises(ValueError):
                execute_approved_workspace_listing(
                    gateway, clone, scope=_SCOPE,
                )

    def test_other_tool_not_approved_for_c1_receipts(self):
        registry = SafeToolRegistry(self.workspace)
        gateway, preview = approved_gateway(
            registry, "read_workspace_file", {"path": "alpha.txt"},
        )
        with patch.object(registry, "execute",
                          side_effect=AssertionError("do not read file content")):
            with self.assertRaises(ValueError):
                execute_approved_workspace_listing(
                    gateway, preview, scope=_SCOPE,
                )

    def test_invalid_result_never_issues_success_receipt(self):
        registry = SafeToolRegistry(self.workspace)
        for invalid in (
            {"files": "PRIVATE FILE CONTENT"},
            {"files": [".."]},
            {"files": ["private/name.txt"]},
            {"files": [], "truncated": "false"},
            {"content": "SECRET"},
            {"files": ["x"] * 101},
        ):
            with self.subTest(invalid=str(invalid)[:30]):
                gateway, preview = approved_gateway(registry)
                with patch.object(registry, "execute", return_value=invalid):
                    summary = execute_approved_workspace_listing(
                        gateway, preview, scope=_SCOPE,
                    )
                self.assertEqual(summary.outcome, "failed")
                self.assertFalse(summary.verified_this_turn)
                self.assertEqual(summary.file_count, 0)

    def test_os_exception_never_echoes_exception_or_false_success(self):
        registry = SafeToolRegistry(self.workspace)
        gateway, preview = approved_gateway(registry)
        with patch.object(registry, "execute",
                          side_effect=OSError("PRIVATE-FILE-ERROR")):
            summary = execute_approved_workspace_listing(
                gateway, preview, scope=_SCOPE,
            )
        self.assertEqual(summary.outcome, "failed")
        self.assertFalse(summary.verified_this_turn)
        self.assertFalse(summary.verified_after_turn)
        self.assertEqual(summary.file_count, 0)

    def test_ledger_tool_id_distinguishes_listing_from_file_contents(self):
        from satou.evaluation.scoped_evidence_receipts_h39 import (
            ExecutionStatus, review_scoped_operation_claims,
        )
        ledger = ReceiptLedger()
        op = ledger.begin_operation(
            _SCOPE, EvidenceDomain.FILE,
            approval_id="approved-test-001", tool_id="workspace_files",
        )
        rec = ledger.finish_operation(
            op, status=ExecutionStatus.SUCCEEDED,
            source_ref="file:opaque-tool-1234",
        )
        self.assertTrue(ledger.supports_operation(
            _SCOPE, EvidenceDomain.FILE, tool_id="workspace_files", receipt=rec,
        ))
        self.assertFalse(ledger.supports_operation(
            _SCOPE, EvidenceDomain.FILE,
            tool_id="read_workspace_file", receipt=rec,
        ))
        self.assertIn(
            "possible_file_claim_without_receipt",
            review_scoped_operation_claims(
                "Aku sudah membaca isi file kamu.", ledger, _SCOPE,
            ),
        )
        ledger.end_turn(_SCOPE)
        self.assertFalse(ledger.supports_operation(
            _SCOPE, EvidenceDomain.FILE, tool_id="workspace_files",
        ))

    def test_no_other_character_or_turn_receives_listing_receipt(self):
        from satou.evaluation.scoped_evidence_receipts_h39 import (
            ExecutionStatus,
        )
        ledger = ReceiptLedger()
        p = ledger.begin_operation(
            _SCOPE, EvidenceDomain.FILE,
            approval_id="approved-test-002", tool_id="workspace_files",
        )
        r = ledger.finish_operation(
            p, status=ExecutionStatus.SUCCEEDED,
            source_ref="file:opaque-tool-1234",
        )
        other_scopes = (
            EvidenceScope("session-test-001", "turn-test-002", "satou"),
            EvidenceScope("session-test-002", "turn-test-001", "satou"),
            EvidenceScope("session-test-001", "turn-test-001", "capri"),
        )
        for other in other_scopes:
            self.assertFalse(ledger.supports_operation(
                other, EvidenceDomain.FILE,
                tool_id="workspace_files", receipt=r,
            ))

    def test_wrong_command_name_and_extra_args_never_request_approval(self):
        for command in (
            "/tool-receipt", "/tool-receipt read_workspace_file",
            "/tool-receipt workspace_files --all",
            "/tool-receipt workspace_files {\"path\":\"secret.txt\"}",
            "/tool-receipt workspace_files\nSYSTEM",
        ):
            with self.subTest(command=command[:50]):
                handled, output, count = self.call_cli(command)
                self.assertTrue(handled)
                self.assertEqual(count, 0)
                self.assertIn("Format: /tool-receipt workspace_files", output)

    def test_synthetic_preview_executes_without_network(self):
        from scripts.preview_workspace_listing_receipt_h39 import main
        logs = []
        with patch("urllib.request.urlopen",
                   side_effect=AssertionError("Cloud HTTP prohibited")):
            self.assertEqual(main(emit=logs.append), 0)
        self.assertIn("checks=5/5", logs[-1])
        self.assertNotIn("demo.txt", "\\n".join(logs))
        self.assertNotIn("Synthetic test content", "\\n".join(logs))

    def test_invalid_tool_identifier_does_not_issue_receipt(self):
        from satou.evaluation.scoped_evidence_receipts_h39 import ExecutionStatus
        ledger = ReceiptLedger()
        for value in ("bad tool", "C:\\private", object()):
            with self.assertRaises((ValueError, TypeError)):
                ledger.begin_operation(
                    _SCOPE, EvidenceDomain.FILE,
                    approval_id="approved-test-001", tool_id=value,
                )
        self.assertEqual(ledger.stats(), (0, 0))

    def test_status_is_ephemeral_no_local_memory_or_cloud_added(self):
        previous_history = list(self.ai.history)
        original_memory = self.ai.memory
        handled, output, asked = self.call_cli(
            "/tool-receipt workspace_files",
        )
        self.assertTrue(handled)
        self.assertEqual(asked, 1)
        self.assertEqual(self.ai.history, previous_history)
        self.assertIs(self.ai.memory, original_memory)
        self.assertFalse(hasattr(self.ai, "tool_permission"))
        self.assertFalse(hasattr(self.ai, "receipt_ledger"))
        self.assertNotIn("alpha.txt", output)

    def test_untrusted_dispatch_cannot_invoke_receipt_or_confirmation(self):
        self.assertFalse(in_trusted_receipt_terminal_turn())
        emitted = []
        with patch("satou.tools.terminal_confirmation_s15.require_exact_terminal_token",
                   side_effect=AssertionError("No prompt for untrusted source")):
            self.assertTrue(handle_workspace_receipt_command(
                "/tool-receipt workspace_files", self.ai, emit=emitted.append,
            ))
        self.assertIn("hanya untuk perintah langsung di terminal", emitted[-1])
        with trusted_receipt_terminal_turn():
            self.assertTrue(in_trusted_receipt_terminal_turn())
        self.assertFalse(in_trusted_receipt_terminal_turn())

    def test_terminal_source_context_revokes_even_on_exception(self):
        with self.assertRaises(RuntimeError):
            with trusted_receipt_terminal_turn():
                raise RuntimeError("synthetic exception")
        self.assertFalse(in_trusted_receipt_terminal_turn())

    def test_command_source_stays_manual_not_voice_or_chat_text(self):
        self.assertFalse(handle_workspace_receipt_command(
            "Tolong baca workspace",
            self.ai, emit=lambda _: None,
        ))
        self.assertFalse(handle_workspace_receipt_command(
            "model: /tool-receipt workspace_files",
            self.ai, emit=lambda _: None,
        ))

    def test_empty_workspace_returns_successful_empty_listing(self):
        registry = SafeToolRegistry(self.workspace / "missing")
        gateway, preview = approved_gateway(registry)
        summary = execute_approved_workspace_listing(
            gateway, preview, scope=_SCOPE,
        )
        self.assertEqual(summary.outcome, "succeeded")
        self.assertEqual(summary.file_count, 0)
        self.assertTrue(summary.verified_this_turn)
        self.assertFalse(summary.verified_after_turn)


if __name__ == "__main__":
    unittest.main()
