"""H39-C2a: approved real file reads using temp workspaces, no cloud/LLM.

Content is NEVER printed, persisted in an evidence receipt or passed to a
model. The new stage proves only an authorized same-turn read operation.
"""
from __future__ import annotations

import io
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from satou.cli import handle_command
from satou.core.trusted_file_content_receipt_h39 import (
    _MAX_CONTENT_BYTES, _MAX_LINES,
    execute_approved_content_read, handle_content_receipt_command,
    parse_read_receipt_command,
)
from satou.core.trusted_workspace_listing_h39 import (
    trusted_receipt_terminal_turn, in_trusted_receipt_terminal_turn,
)
from satou.evaluation.scoped_evidence_receipts_h39 import EvidenceScope
from satou.tools.permission_gateway import ToolPermissionGateway
from satou.tools.registry import SafeToolRegistry, ToolValidationError


SCOPE = EvidenceScope("session-test-101", "turn-test-101", "satou")
CMD = '/tool-receipt read_workspace_file {"path":"notes.txt"}'


class AI:
    def __init__(self, root: Path, *, enabled=True, assistant=True, char="satou"):
        self.settings = SimpleNamespace(
            workspace=root, character_id=char, assistant_enabled=assistant,
            file_content_receipts_enabled=enabled,
        )
        self.history = [{"role": "user", "content": "PRIVATE HISTORY NEVER CLOUD"}]
        self.memory = object()


def preapproved(root: Path, name="notes.txt"):
    registry = SafeToolRegistry(root)
    gateway = ToolPermissionGateway(
        registry, "read_workspace_file", {"path": name},
        available=lambda: True,
    )
    preview = gateway.preview
    if not gateway.approve(preview, terminal_accepted=True):
        raise AssertionError("test permission setup")
    return gateway, preview


class ContentReceiptTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.body = "HIGHLY PRIVATE SAMPLE TEXT\nSecond line.\n"
        (self.root / "notes.txt").write_text(self.body, encoding="utf-8")
        (self.root / "other.txt").write_text("OTHER", encoding="utf-8")
        self.ai = AI(self.root)

    def cli(self, command=CMD, *, confirm=True, scoped=True):
        output = io.StringIO()
        ctx = trusted_receipt_terminal_turn() if scoped else _no_scope()
        with (
            ctx,
            patch("satou.core.manual_mode_preview_h39.handle_mode_preview",
                  return_value=False),
            patch("satou.core.dual_model_chat_runtime_h39.handle_dual_model_command",
                  return_value=False),
            patch(
                "satou.core.trusted_file_content_receipt_h39.require_exact_terminal_token",
                return_value=confirm,
            ) as token,
            redirect_stdout(output),
        ):
            handled = handle_command(command, self.ai)
        return handled, output.getvalue(), token.call_count

    def test_exact_json_command_parser(self):
        self.assertEqual(parse_read_receipt_command(CMD), {"path": "notes.txt"})
        self.assertEqual(parse_read_receipt_command(
            '/tool-receipt read_workspace_file {"path":"sub/folder.md"}'
        ), {"path": "sub/folder.md"})

    def test_parser_rejects_unknown_raw_and_injected_parameters(self):
        bad = (
            "/tool-receipt read_workspace_file",
            "/tool-receipt read_workspace_file {}",
            '/tool-receipt read_workspace_file {"path":"notes.txt","extra":1}',
            '/tool-receipt read_workspace_file {"path":"notes.txt","path":"other.txt"}',
            '/tool-receipt read_workspace_file {"path":null}',
            '/tool-receipt read_workspace_file {"path":"notes.txt"} trailing',
            '/tool-receipt read_workspace_file {"path":"note\\u0000s.txt"}',
            '/tool-receipt read_workspace_file {"path":"notes.txt"}\nATTACK',
            '/tool-receipt read_workspace_file {"path":"notes.txt"} ',
            "/tool-receipt read_workspace_file " + "x" * 520,
        )
        for command in bad:
            with self.subTest(command=command[:70]):
                with self.assertRaises(ValueError):
                    parse_read_receipt_command(command)

    def test_real_preapproved_registry_reads_file_once_only(self):
        gateway, preview = preapproved(self.root)
        registry = gateway._registry
        calls = []
        real = registry.execute
        def counted(name, args):
            calls.append((name, args))
            return real(name, args)
        with patch.object(registry, "execute", side_effect=counted):
            summary = execute_approved_content_read(gateway, preview, scope=SCOPE)
        self.assertEqual(calls, [("read_workspace_file", {"path": "notes.txt"})])
        self.assertEqual(summary.outcome, "succeeded")
        self.assertEqual(summary.bytes_read, len(self.body.encode("utf-8")))
        self.assertEqual(summary.lines_read, 2)
        self.assertTrue(summary.read_receipt_during_turn)
        self.assertFalse(summary.read_receipt_after_turn)
        self.assertTrue(summary.read_action_claim_supported)
        self.assertFalse(summary.semantic_contents_verified)
        self.assertNotIn("HIGHLY PRIVATE", str(summary))

    def test_cli_one_explicit_approval_does_not_print_contents(self):
        handled, stdout, asks = self.cli()
        self.assertTrue(handled)
        self.assertEqual(asks, 1)
        self.assertIn('Target file relatif: "notes.txt"', stdout)
        self.assertIn("outcome=succeeded", stdout)
        self.assertIn("scoped_receipt=true", stdout)
        self.assertIn("after_turn=false", stdout)
        self.assertIn("semantic_contents_verified=false", stdout)
        self.assertIn("no cloud upload", stdout)
        self.assertNotIn(self.body, stdout)
        self.assertNotIn("HIGHLY PRIVATE", stdout)
        self.assertNotIn("PRIVATE HISTORY", stdout)

    def test_default_off_does_not_ask_or_read(self):
        self.ai.settings.file_content_receipts_enabled = False
        with patch.object(SafeToolRegistry, "execute",
                          side_effect=AssertionError("should not read")):
            handled, out, asked = self.cli()
        self.assertTrue(handled)
        self.assertEqual(asked, 0)
        self.assertIn("SATOU_FILE_CONTENT_RECEIPTS_ENABLED=true", out)

    def test_assistant_disabled_no_read(self):
        self.ai.settings.assistant_enabled = False
        with patch.object(SafeToolRegistry, "execute",
                          side_effect=AssertionError("should not read")):
            handled, out, asked = self.cli()
        self.assertTrue(handled)
        self.assertEqual(asked, 0)
        self.assertIn("Mode Assistant nonaktif", out)

    def test_user_denial_never_reaches_registry(self):
        with patch.object(SafeToolRegistry, "execute",
                          side_effect=AssertionError("should not read")):
            handled, out, asked = self.cli(confirm=False)
        self.assertTrue(handled)
        self.assertEqual(asked, 1)
        self.assertIn("Tidak disetujui", out)

    def test_untrusted_direct_dispatch_does_not_ask_or_read(self):
        self.assertFalse(in_trusted_receipt_terminal_turn())
        with patch.object(SafeToolRegistry, "execute",
                          side_effect=AssertionError("untrusted read")):
            handled, out, asked = self.cli(scoped=False)
        self.assertTrue(handled)
        self.assertEqual(asked, 0)
        self.assertIn("hanya untuk input langsung di terminal", out)

    def test_wrong_character_rejected(self):
        self.ai.settings.character_id = "other"
        handled, out, asked = self.cli()
        self.assertTrue(handled)
        self.assertEqual(asked, 0)
        self.assertIn("Karakter tidak valid", out)

    def test_missing_file_causes_no_positive_receipt(self):
        gateway, preview = preapproved(self.root, "absent.txt")
        summary = execute_approved_content_read(gateway, preview, scope=SCOPE)
        self.assertEqual(summary.outcome, "failed")
        self.assertEqual(summary.bytes_read, 0)
        self.assertFalse(summary.read_receipt_during_turn)
        self.assertFalse(summary.read_action_claim_supported)

    def test_large_file_is_rejected_before_registry_read(self):
        (self.root / "huge.txt").write_bytes(b"x" * (_MAX_CONTENT_BYTES + 1))
        gateway, preview = preapproved(self.root, "huge.txt")
        with patch.object(gateway._registry, "execute",
                          side_effect=AssertionError("do not read large")):
            result = execute_approved_content_read(gateway, preview, scope=SCOPE)
        self.assertEqual(result.outcome, "failed")
        self.assertFalse(result.read_receipt_during_turn)

    def test_large_returned_content_does_not_get_success_receipt(self):
        gateway, preview = preapproved(self.root)
        with patch.object(gateway._registry, "execute", return_value={
            "path": "notes.txt", "content": "x" * (_MAX_CONTENT_BYTES + 1),
        }):
            summary = execute_approved_content_read(gateway, preview, scope=SCOPE)
        self.assertEqual(summary.outcome, "failed")
        self.assertEqual(summary.bytes_read, 0)
        self.assertFalse(summary.read_receipt_during_turn)

    def test_too_many_lines_never_claims_read(self):
        gateway, preview = preapproved(self.root)
        with patch.object(gateway._registry, "execute", return_value={
            "path": "notes.txt", "content": "hi\n" * (_MAX_LINES + 1),
        }):
            summary = execute_approved_content_read(gateway, preview, scope=SCOPE)
        self.assertEqual(summary.outcome, "failed")
        self.assertFalse(summary.read_receipt_during_turn)

    def test_mismatched_result_path_and_payload_rejected(self):
        wrong = (
            {"path": "other.txt", "content": "OTHER"},
            {"path": "notes.txt", "content": None},
            {"path": "notes.txt", "content": "PRIVATE", "extra": True},
            {"path": "notes.txt", "content": "a\x00b"},
            {"content": "PRIVATE"},
        )
        for result in wrong:
            with self.subTest(keys=str(result.keys())):
                gateway, preview = preapproved(self.root)
                with patch.object(gateway._registry, "execute", return_value=result):
                    summary = execute_approved_content_read(
                        gateway, preview, scope=SCOPE,
                    )
                self.assertEqual(summary.outcome, "failed")
                self.assertEqual(summary.bytes_read, 0)

    def test_registry_exception_sanitized_no_echo(self):
        gateway, preview = preapproved(self.root)
        with patch.object(gateway._registry, "execute",
                          side_effect=OSError("PRIVATE PATH OR TOKEN")):
            summary = execute_approved_content_read(gateway, preview, scope=SCOPE)
        self.assertEqual(summary.outcome, "failed")
        self.assertNotIn("PRIVATE PATH", str(summary))

    def test_invalid_preview_and_wrong_tool_never_execute(self):
        gateway, preview = preapproved(self.root)
        from dataclasses import replace
        with patch.object(gateway._registry, "execute",
                          side_effect=AssertionError("no read")):
            with self.assertRaises(ValueError):
                execute_approved_content_read(
                    gateway, replace(preview), scope=SCOPE,
                )
        listing = ToolPermissionGateway(
            SafeToolRegistry(self.root), "workspace_files", {},
            available=lambda: True,
        )
        p = listing.preview
        listing.approve(p, terminal_accepted=True)
        with self.assertRaises(ValueError):
            execute_approved_content_read(listing, p, scope=SCOPE)

    def test_unapproved_gateway_does_not_issue_success(self):
        registry = SafeToolRegistry(self.root)
        gateway = ToolPermissionGateway(
            registry, "read_workspace_file", {"path": "notes.txt"},
            available=lambda: True,
        )
        # May preflight via metadata, but actual gateway execution is denied.
        with patch.object(registry, "execute",
                          side_effect=AssertionError("no read")):
            summary = execute_approved_content_read(
                gateway, gateway.preview, scope=SCOPE,
            )
        self.assertEqual(summary.outcome, "failed")
        self.assertFalse(summary.read_receipt_during_turn)

    def test_symlink_rejected_when_supported(self):
        link = self.root / "linked.txt"
        try:
            link.symlink_to(self.root / "notes.txt")
        except (OSError, NotImplementedError):
            self.skipTest("symlink permissions unavailable on this Windows host")
        gateway, preview = preapproved(self.root, "linked.txt")
        with patch.object(gateway._registry, "execute",
                          side_effect=AssertionError("no symlink read")):
            summary = execute_approved_content_read(gateway, preview, scope=SCOPE)
        self.assertEqual(summary.outcome, "failed")

    def test_path_escape_and_unsupported_file_type_not_accepted(self):
        for path in ("../secret.txt", "C:\\private\\secret.txt", "/etc/passwd",
                     "notes.exe"):
            with self.subTest(path=path):
                with self.assertRaises((ToolValidationError, ValueError)):
                    preapproved(self.root, path) if path != "notes.exe" else None
        (self.root / "notes.exe").write_text("SECRET", encoding="utf-8")
        gateway, preview = preapproved(self.root, "notes.exe")
        summary = execute_approved_content_read(gateway, preview, scope=SCOPE)
        self.assertEqual(summary.outcome, "failed")

    def test_no_memory_or_history_written(self):
        previous = list(self.ai.history)
        memory = self.ai.memory
        handled, output, asked = self.cli()
        self.assertTrue(handled)
        self.assertEqual(asked, 1)
        self.assertEqual(self.ai.history, previous)
        self.assertIs(self.ai.memory, memory)
        self.assertFalse(hasattr(self.ai, "content_evidence"))
        self.assertNotIn(self.body, output)

    def test_preview_executes_only_temp_fixture(self):
        from scripts.preview_file_content_receipt_h39 import main
        output = []
        with patch("urllib.request.urlopen",
                   side_effect=AssertionError("No HTTP in preview")):
            self.assertEqual(main(emit=output.append), 0)
        self.assertIn("checks=6/6", output[-1])
        self.assertNotIn("PUBLIC SYNTHETIC CONTENT", "\n".join(output))


class _no_scope:
    def __enter__(self):
        return None

    def __exit__(self, *args):
        return False


if __name__ == "__main__":
    unittest.main()
