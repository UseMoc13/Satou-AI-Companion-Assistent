"""H39-B3.24: no model output can change modes or authorize tools."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from satou.core.dual_model_chat_runtime_h39 import (
    choose_mode, enabled, handle_dual_model_command, select_chat_backend,
    session_state,
)
from satou.core.interaction_mode_state_h39 import InteractionState
from satou.core.assistant import Assistant


class FakeAssistant:
    def __init__(self, *, flag=True, url="http://127.0.0.1:11434"):
        self.settings = SimpleNamespace(
            dual_model_chat_enabled=flag, timeout=4)
        self.local = SimpleNamespace(base_url=url)
        self.replies = []

    def reply(self, question):
        self.replies.append((question, getattr(self, "_dual_model_temporary_help", False)))
        return "Jawaban teks saja.", "chat"


class DualModelChatRuntimeTests(unittest.TestCase):
    def test_disabled_by_default_never_routes(self):
        ai = FakeAssistant(flag=False)
        lines = []
        self.assertTrue(handle_dual_model_command("/dual-mode companion", ai,
                                                  emit=lines.append))
        self.assertFalse(enabled(ai))
        self.assertIsNone(select_chat_backend(ai, backend="chat", runtime_backend="chat"))
        self.assertIn("nonaktif", "\n".join(lines))

    def test_explicit_manual_mode_and_transient_route(self):
        ai = FakeAssistant()
        self.assertEqual(choose_mode(ai, "companion"), "companion")
        with patch("satou.core.dual_model_chat_runtime_h39.Ollama") as Client:
            Client.return_value.base_url = "http://127.0.0.1:11435"
            client, model = select_chat_backend(
                ai, backend="chat", runtime_backend="chat")
            self.assertEqual(model, "gemma4:e4b-it-q4_K_M")
            self.assertIs(client, Client.return_value)
            self.assertEqual(Client.call_count, 1)
            self.assertEqual(select_chat_backend(
                ai, backend="chat", runtime_backend="chat")[0], client)
            self.assertEqual(Client.call_count, 1)
            ai._dual_model_temporary_help = True
            client, model = select_chat_backend(
                ai, backend="chat", runtime_backend="chat")
            self.assertIs(client, ai.local)
            self.assertEqual(model, "qwen3.5:4b-q4_K_M")
            self.assertEqual(session_state(ai).active_mode, "companion")
            ai._dual_model_temporary_help = False
            self.assertEqual(choose_mode(ai, "assistant"), "assistant")
            self.assertEqual(select_chat_backend(
                ai, backend="chat", runtime_backend="chat")[1],
                "qwen3.5:4b-q4_K_M")

    def test_all_explicit_overrides_ignore_dual_route(self):
        ai = FakeAssistant()
        choose_mode(ai, "companion")
        for backend, original in (("fast", "fast"), ("cloud", "cloud"),
                                  ("chat", "cloud"), ("fast", "chat")):
            self.assertIsNone(select_chat_backend(
                ai, backend=backend, runtime_backend=original))

    def test_explicit_local_override_stays_on_legacy_backend(self):
        ai = FakeAssistant()
        choose_mode(ai, "companion")
        self.assertIsNone(select_chat_backend(
            ai, backend="chat", runtime_backend="chat", ordinary_turn=False))

    def test_existing_tool_provider_is_never_replaced(self):
        ai = FakeAssistant()
        original_client = ai.local
        choose_mode(ai, "companion")
        with patch("satou.core.dual_model_chat_runtime_h39.Ollama") as Client:
            Client.return_value.base_url = "http://127.0.0.1:11435"
            select_chat_backend(ai, backend="chat", runtime_backend="chat")
        self.assertIs(ai.local, original_client)
        choose_mode(ai, "assistant")
        self.assertIs(ai.local, original_client)

    def test_off_restores_legacy_in_memory(self):
        ai = FakeAssistant()
        choose_mode(ai, "assistant")
        self.assertEqual(choose_mode(ai, "off"), "off")
        self.assertFalse(enabled(ai))
        self.assertIsNone(select_chat_backend(
            ai, backend="chat", runtime_backend="chat"))
        self.assertEqual(choose_mode(ai, "companion"), "companion")

    def test_temporary_help_clears_even_if_reply_raises(self):
        ai = FakeAssistant()
        choose_mode(ai, "companion")
        lines = []
        self.assertTrue(handle_dual_model_command(
            "/dual-help Tolong jelaskan traceback", ai, emit=lines.append))
        self.assertEqual(ai.replies, [("Tolong jelaskan traceback", True)])
        self.assertFalse(ai._dual_model_temporary_help)
        self.assertEqual(session_state(ai).active_mode, "companion")
        with patch.object(ai, "reply", side_effect=RuntimeError("test")):
            with self.assertRaises(RuntimeError):
                handle_dual_model_command("/dual-help Tolong jelaskan", ai,
                                          emit=lines.append)
        self.assertFalse(ai._dual_model_temporary_help)

    def test_help_cannot_bypass_disabled_assistant_or_model_override(self):
        ai = FakeAssistant()
        choose_mode(ai, "companion")
        for text in ("/dual-help !cloud something", "/dual-help !fast something",
                     "/dual-help !local something"):
            self.assertTrue(handle_dual_model_command(text, ai, emit=lambda _: None))
        self.assertEqual(ai.replies, [])
        ai.settings.assistant_enabled = False
        self.assertTrue(handle_dual_model_command(
            "/dual-help Tolong jelaskan traceback", ai, emit=lambda _: None))
        self.assertEqual(ai.replies, [])

    def test_invalid_or_noncommand_cannot_switch(self):
        ai = FakeAssistant()
        for command in ("Aku mau mode assistant", "/dual-mode assistant extra",
                        "/dual-help", "/dual-help /app notepad"):
            output = []
            handled = handle_dual_model_command(command, ai, emit=output.append)
            self.assertEqual(handled, command.startswith("/dual-"))
        self.assertFalse(enabled(ai))
        with self.assertRaises(ValueError):
            choose_mode(ai, "auto")

    def test_mismatched_assistant_endpoint_is_rejected(self):
        ai = FakeAssistant(url="http://127.0.0.1:11435")
        choose_mode(ai, "assistant")
        with self.assertRaises(ValueError):
            select_chat_backend(ai, backend="chat", runtime_backend="chat")

    def test_routing_integrated_into_nonstream_stream_and_private(self):
        # Contract guard: both reply paths and private-turn path use the new
        # selection, avoiding a text-only success / voice-only regression.
        import inspect
        source = inspect.getsource(Assistant)
        self.assertGreaterEqual(source.count("select_chat_backend("), 3)
        self.assertIn("iterator = client.chat_stream(", source)
        self.assertIn("answer = client.chat(", source)
        self.assertIn("answer = self.local.chat(", source)  # non-chat paths stay

    def test_cli_command_is_routed_before_legacy_tool_commands(self):
        import inspect
        from satou.cli import handle_command
        source = inspect.getsource(handle_command)
        self.assertIn("handle_dual_model_command(command, ai)", source)
        self.assertLess(source.index("handle_dual_model_command(command, ai)"),
                        source.index("if not getattr(s, \"assistant_enabled\""))

    def test_modes_do_not_change_existing_permissions(self):
        ai = FakeAssistant()
        choose_mode(ai, "companion")
        self.assertEqual(session_state(ai), InteractionState())
        self.assertFalse(hasattr(ai, "tool_authorized"))
        self.assertFalse(hasattr(ai, "task_executed"))


if __name__ == "__main__":
    unittest.main()
