"""S16 A8 manual local Qwen typed-CLI route safety tests (no network)."""
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from satou.core.dual_mode_readiness_s16 import SATOU_TARGET
from satou.core.manual_qwen_terminal_route_s16 import (
    handle_route_command, intercept_typed_chat, guard_active_slash, route_state,
)

URL = "http://127.0.0.1:11434"


def tags(_):
    import json
    return json.dumps({"models": [{"name": SATOU_TARGET}]}).encode()


def ai(character="satou"):
    return SimpleNamespace(settings=SimpleNamespace(
        character_id=character, ollama_url=URL))


class ManualTerminalRouteTests(unittest.TestCase):
    def test_inactive_does_not_intercept_main_chat(self):
        owner = ai()
        self.assertFalse(intercept_typed_chat("Halo", owner))
        self.assertFalse(guard_active_slash("/tool system_status", owner))
        self.assertFalse(hasattr(owner, "_s16_manual_qwen_route"))

    def test_explicit_on_and_off(self):
        owner = ai()
        out = []
        self.assertTrue(handle_route_command("/s16-chat on", owner,
                                             emit=out.append, fetch_tags=tags))
        self.assertTrue(route_state(owner).session.active)
        self.assertTrue(handle_route_command("/s16-chat off", owner,
                                             emit=out.append))
        self.assertFalse(route_state(owner).session.active)
        self.assertEqual(route_state(owner).session.turns, [])

    def test_satou_only(self):
        owner = ai("capri")
        out = []
        handle_route_command("/s16-chat on", owner, emit=out.append,
                             fetch_tags=lambda _: self.fail("probe must not run"))
        self.assertIn("Ditolak", out[-1])
        self.assertFalse(route_state(owner).session.active)

    def test_conflicting_cloud_or_legacy_dual_refused(self):
        for field, value in (
            ("_groq_chat_h39", SimpleNamespace(active=True)),
            ("_groq_chat_h39", SimpleNamespace(local_only=True)),
            ("_dual_model_session_active", True),
        ):
            with self.subTest(field=field, value=value):
                owner = ai()
                setattr(owner, field, value)
                out = []
                handle_route_command("/s16-chat on", owner, emit=out.append,
                                     fetch_tags=lambda _: self.fail("probe"))
                self.assertIn("Ditolak", out[-1])

    def test_manual_turn_never_touches_assistant_reply(self):
        owner = ai()
        owner.reply = Mock(side_effect=AssertionError("legacy main chat"))
        handle_route_command("/s16-chat on", owner, emit=lambda _: None,
                             fetch_tags=tags)
        out = []
        called = Mock(return_value="Balasan lokal")
        self.assertTrue(intercept_typed_chat("Jelaskan Python", owner,
                                             emit=out.append, chat=called))
        self.assertIn("qwen-local-manual", out[-1])
        owner.reply.assert_not_called()
        called.assert_called_once()

    def test_identity_says_satou_and_does_not_call_model(self):
        owner = ai()
        handle_route_command("/s16-chat on", owner, emit=lambda _: None,
                             fetch_tags=tags)
        out = []
        self.assertTrue(intercept_typed_chat(
            "Halo, siapa kamu?", owner, emit=out.append,
            chat=Mock(side_effect=AssertionError("model not needed"))))
        self.assertIn("Satou", out[-1])

    def test_slash_tool_cloud_screen_blocked_while_active(self):
        owner = ai()
        handle_route_command("/s16-chat on", owner, emit=lambda _: None,
                             fetch_tags=tags)
        for command in ("/screen status", "/app notepad", "/groq-mode on",
                        "/dual-mode assistant", "/remember secret", "/s16-qwen on",
                        "/s16-chat on", "/help"):
            with self.subTest(command=command):
                self.assertTrue(guard_active_slash(command, owner, emit=lambda _: None))
        for command in ("/exit", "/quit", "/s16-chat off", "/s16-chat status"):
            self.assertFalse(guard_active_slash(command, owner, emit=lambda _: None))

    def test_overrides_do_not_reach_other_providers(self):
        owner = ai()
        handle_route_command("/s16-chat on", owner, emit=lambda _: None,
                             fetch_tags=tags)
        called = Mock(side_effect=AssertionError("model forbidden"))
        for text in ("!cloud halo", "!fast halo", "!local halo", "/screen find text"):
            out = []
            self.assertTrue(intercept_typed_chat(text, owner,
                                                 emit=out.append, chat=called))
            self.assertIn("Override", out[-1])
        called.assert_not_called()

    def test_off_clears_ram_and_restore_old_route(self):
        owner = ai()
        handle_route_command("/s16-chat on", owner, emit=lambda _: None,
                             fetch_tags=tags)
        intercept_typed_chat("Halo", owner, emit=lambda _: None,
                             chat=lambda *a, **k: "Hai")
        self.assertEqual(len(route_state(owner).session.turns), 2)
        handle_route_command("/s16-chat off", owner, emit=lambda _: None)
        self.assertEqual(route_state(owner).session.turns, [])
        self.assertFalse(intercept_typed_chat("Halo", owner))
        self.assertFalse(guard_active_slash("/screen status", owner))

    def test_invalid_input_fails_local_not_to_legacy(self):
        owner = ai()
        handle_route_command("/s16-chat on", owner, emit=lambda _: None,
                             fetch_tags=tags)
        outputs = []
        self.assertTrue(intercept_typed_chat("x" * 451, owner,
                                             emit=outputs.append,
                                             chat=Mock(side_effect=AssertionError("model"))))
        self.assertIn("invalid_input", outputs[0])

    def test_failed_local_request_never_falls_back_cloud_or_gemma(self):
        owner = ai()
        handle_route_command("/s16-chat on", owner, emit=lambda _: None,
                             fetch_tags=tags)
        outputs = []
        def fail(*args, **kwargs):
            raise TimeoutError("private details")
        self.assertTrue(intercept_typed_chat("Halo", owner, emit=outputs.append,
                                             chat=fail))
        self.assertIn("local_error", outputs[0])
        self.assertNotIn("private details", outputs[0])
        self.assertEqual(route_state(owner).session.turns, [])

    def test_manual_status_safe_and_no_network(self):
        owner = ai()
        output = []
        self.assertTrue(handle_route_command("/s16-chat status", owner,
                                             emit=output.append,
                                             fetch_tags=lambda _: self.fail("no fetch")))
        self.assertIn("nonaktif", output[0])
        self.assertFalse(handle_route_command("/s16-chatjunk on", owner))


if __name__ == "__main__":
    unittest.main()
