"""S10.5-A: bounded single-label screen followups; no implicit tool consent."""
import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from satou.cli import handle_command
from satou.tools.registry import SafeToolRegistry
from satou.tools.screen_followup_s10 import (
    ScreenTargetContext, assistant_screen_context, is_screen_followup,
)
from satou.tools.structured_router_s10 import (
    route_candidate, propose_structured_route,
)


class ScreenContextTests(unittest.TestCase):
    def test_only_explicit_screen_references(self):
        for phrase in (
            "Cari yang sama di jendela ini",
            "Satou, cari teks yang sama di layar lain.",
            "Cari tulisan tadi di layar",
            "Cari yang tadi di jendela ini",
            "Cari yang sebelumnya di layar",
            "Find same text on screen",
        ):
            with self.subTest(phrase=phrase):
                self.assertTrue(is_screen_followup(phrase))
                self.assertIsNone(route_candidate(phrase))
                self.assertEqual(route_candidate(phrase, allow_followup=True), "screen_followup")
        for phrase in (
            "Cari yang sama",
            "Apa itu yang sama?",
            "Cari itu di layar",
            "Cari yang sama di jendela lalu klik",
            "Hapus yang sama di layar",
            "Cari sebelumnya di internet",
            "/route cari yang sama di layar",
        ):
            with self.subTest(phrase=phrase):
                self.assertFalse(is_screen_followup(phrase))

    def test_ttl_and_no_model_calls(self):
        now = [100.0]
        context = ScreenTargetContext(clock=lambda: now[0], lifetime_seconds=120)
        with tempfile.TemporaryDirectory() as folder:
            registry = SafeToolRegistry(Path(folder))
            local = MagicMock()
            text = "Cari teks yang sama di jendela ini"
            self.assertIsNone(propose_structured_route(
                local, "qwen3.5:2b", text, registry, screen_context=context
            ))
            context.remember_found_target("Error")
            proposal = propose_structured_route(
                local, "qwen3.5:2b", text, registry, screen_context=context
            )
            self.assertEqual(proposal.tool, "screen_find")
            self.assertEqual(proposal.arguments, {"query": "Error"})
            self.assertFalse(proposal.inferred)
            now[0] = 219.9
            self.assertEqual(context.current_target(), "Error")
            now[0] = 220.0
            self.assertIsNone(context.current_target())
            self.assertIsNone(propose_structured_route(
                local, "qwen3.5:2b", text, registry, screen_context=context
            ))
            local._post.assert_not_called()

    def test_clear_and_invalid_target(self):
        context = ScreenTargetContext()
        with self.assertRaises(ValueError):
            context.remember_found_target("x")
        self.assertIsNone(context.current_target())
        context.remember_found_target("Permission denied")
        context.clear()
        self.assertIsNone(context.current_target())

    def test_opt_in_is_not_inherited_or_persistent(self):
        disabled = SimpleNamespace(settings=SimpleNamespace(
            contextual_screen_followups_enabled=False
        ))
        self.assertIsNone(assistant_screen_context(disabled))
        enabled = SimpleNamespace(settings=SimpleNamespace(
            contextual_screen_followups_enabled=True
        ))
        ctx = assistant_screen_context(enabled)
        ctx.remember_found_target("Error")
        self.assertIs(ctx, assistant_screen_context(enabled))
        other = SimpleNamespace(settings=enabled.settings)
        self.assertIsNone(assistant_screen_context(other).current_target())


class ScreenContextCliTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.ai = SimpleNamespace(
            local=MagicMock(), memory=MagicMock(),
            settings=SimpleNamespace(
                contextual_screen_followups_enabled=True,
                structured_tool_router_enabled=True,
                screen_intent_model="qwen3.5:2b",
                chat_model="qwen3.5:2b",
                workspace=Path(folder.name),
                window_inspection_enabled=True,
                screen_capture_enabled=True, screen_ocr_enabled=True,
                screen_search_mode="fallback", screen_search_scope="window",
                screen_multi_monitor_enabled=False,
                num_ctx=4096, keep_alive="30m",
            )
        )
        self.scan = SimpleNamespace(
            source="ocr", matches=[SimpleNamespace(
                role="ocr", name="Error", rectangle=(0, 0, 10, 10)
            )], elapsed=0.1, nodes=0,
            monitor_bounds=(0, 0, 1920, 1080),
            scope="window", scan_region=(10, 10, 500, 500),
            uia_seconds=0.0, capture_seconds=0.1,
            ocr_seconds=0.1, preview_seconds=0.0,
            processing_seconds=0.1, uia_available=False, truncated=False,
        )

    def test_refusal_and_zero_matches_do_not_create_context(self):
        with patch("builtins.input", return_value="tidak"), \
             patch("satou.tools.unified_screen_search.unified_screen_search") as scan, \
             redirect_stdout(io.StringIO()):
            handle_command('/screen find "Error"', self.ai)
        scan.assert_not_called()
        self.assertFalse(hasattr(self.ai, "_screen_target_context_s10_5"))
        empty = SimpleNamespace(**{**self.scan.__dict__, "matches": []})
        with patch("builtins.input", return_value="YA"), \
             patch("satou.tools.unified_screen_search.unified_screen_search",
                   return_value=empty), \
             redirect_stdout(io.StringIO()):
            handle_command('/screen find "Error"', self.ai)
        self.assertIsNone(assistant_screen_context(self.ai).current_target())

    def test_successful_real_scan_creates_context_and_requires_fresh_consents(self):
        with patch("builtins.input", return_value="YA"), \
             patch("satou.tools.unified_screen_search.unified_screen_search",
                   return_value=self.scan) as scan, \
             redirect_stdout(io.StringIO()):
            handle_command('/screen find "Error"', self.ai)
        scan.assert_called_once()
        context = assistant_screen_context(self.ai)
        self.assertEqual(context.current_target(), "Error")

        with patch("builtins.input", side_effect=["TARGET", "tidak"]), \
             patch("satou.tools.unified_screen_search.unified_screen_search") as scan, \
             redirect_stdout(io.StringIO()):
            handle_command("/route Cari teks yang sama di jendela ini", self.ai)
        scan.assert_not_called()
        self.ai.local._post.assert_not_called()

        with patch("builtins.input", side_effect=["TARGET", "YA"]), \
             patch("satou.tools.unified_screen_search.unified_screen_search",
                   return_value=self.scan) as scan, \
             redirect_stdout(io.StringIO()):
            handle_command("/route Cari teks yang sama di jendela ini", self.ai)
        scan.assert_called_once()

    def test_missing_context_never_asks_for_approval(self):
        with patch("builtins.input") as typed, \
             patch("satou.tools.unified_screen_search.unified_screen_search") as scan, \
             redirect_stdout(io.StringIO()):
            handle_command("/route Cari yang sama di jendela ini", self.ai)
        typed.assert_not_called()
        scan.assert_not_called()


if __name__ == "__main__":
    unittest.main()
