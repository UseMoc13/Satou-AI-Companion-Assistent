"""S16 A7 typed local-only chat sandbox tests; all providers injected."""
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from satou.core.dual_mode_readiness_s16 import SATOU_TARGET
from satou.core.local_qwen_chat_sandbox_s16 import (
    SandboxSession, enable, disable, reply, status, handle_sandbox_command,
)

URL = "http://127.0.0.1:11434"


def tags(_):
    import json
    return json.dumps({"models": [{"name": SATOU_TARGET}]}).encode()


class LocalChatSandboxTests(unittest.TestCase):
    def test_sandbox_defaults_off_and_does_not_call_model(self):
        s = SandboxSession()
        called = Mock()
        self.assertEqual(reply(s, "Halo", chat=called)[0], "inactive")
        called.assert_not_called()
        self.assertIn("nonaktif", status(s))

    def test_explicit_enable_checks_exact_local_model(self):
        s = SandboxSession()
        self.assertEqual(enable(s, URL, fetch_tags=tags), "active")
        self.assertTrue(s.active)
        self.assertEqual(s.endpoint, URL)
        self.assertEqual(enable(s, URL, fetch_tags=tags), "already_active")

    def test_remote_endpoint_rejected(self):
        s = SandboxSession()
        self.assertEqual(enable(s, "https://api.groq.com", fetch_tags=tags),
                         "invalid_endpoint")
        self.assertFalse(s.active)

    def test_missing_model_does_not_activate(self):
        import json
        s = SandboxSession()
        result = enable(s, URL, fetch_tags=lambda _: json.dumps(
            {"models": [{"name": "gemma3:4b"}]}).encode())
        self.assertEqual(result, "model_missing")
        self.assertFalse(s.active)

    def test_chat_single_local_ollama_call_with_bounded_options(self):
        s = SandboxSession(active=True, endpoint=URL)
        fake = Mock(return_value="Halo juga!")
        code, answer = reply(s, "Halo", chat=fake)
        self.assertEqual((code, answer), ("ok", "Halo juga!"))
        fake.assert_called_once()
        args, options = fake.call_args
        self.assertEqual(args[0], SATOU_TARGET)
        self.assertEqual(args[1][-1], {"role": "user", "content": "Halo"})
        self.assertEqual(options["num_ctx"], 2048)
        self.assertEqual(options["max_tokens"], 128)
        self.assertEqual(len(s.turns), 2)

    def test_followup_keeps_only_three_successful_pairs(self):
        s = SandboxSession(active=True, endpoint=URL)
        seen = []
        def fake(_, messages, **kwargs):
            seen.append(messages)
            return "Ya"
        for n in range(5):
            self.assertEqual(reply(s, f"Pesan {n}", chat=fake)[0], "ok")
        self.assertEqual(len(s.turns), 6)
        self.assertEqual(s.turns[0]["content"], "Pesan 2")
        self.assertEqual(len(seen[-1]), 1 + 2 * 3 + 1)
        self.assertIn("3/3", status(s))

    def test_invalid_inputs_do_not_call_provider(self):
        s = SandboxSession(active=True, endpoint=URL)
        fake = Mock(side_effect=AssertionError("must not call"))
        for text in ("", "/open https://example.com", "!cloud halo",
                     "x" * 451, "Halo\x00", " halo "):
            self.assertEqual(reply(s, text, chat=fake)[0], "invalid_input")
        fake.assert_not_called()
        self.assertEqual(s.turns, [])

    def test_errors_and_bad_outputs_leave_history_intact(self):
        s = SandboxSession(active=True, endpoint=URL)
        self.assertEqual(reply(s, "Halo", chat=lambda *a, **k: "Baik")[0], "ok")
        before = list(s.turns)
        def fail(*args, **kwargs):
            raise TimeoutError("private filename")
        self.assertEqual(reply(s, "Kabar?", chat=fail), ("local_error", ""))
        self.assertEqual(reply(s, "Kabar?", chat=lambda *a, **k: ""), ("invalid_response", ""))
        self.assertEqual(s.turns, before)

    def test_off_clears_history_and_inactive(self):
        s = SandboxSession(active=True, endpoint=URL,
                           turns=[{"role": "user", "content": "private"}])
        self.assertEqual(disable(s), "off")
        self.assertEqual(s.turns, [])
        self.assertEqual(s.endpoint, "")
        self.assertFalse(s.active)

    def test_cli_only_explicit_prefix_and_no_change_to_production(self):
        ai = SimpleNamespace(settings=SimpleNamespace(ollama_url=URL))
        out = []
        self.assertFalse(handle_sandbox_command("halo", ai, emit=out.append))
        self.assertTrue(handle_sandbox_command("/s16-qwen on", ai, emit=out.append,
                                               fetch_tags=tags))
        self.assertTrue(handle_sandbox_command("/s16-qwen say Hai",
                                               ai, emit=out.append,
                                               chat=lambda *a, **k: "Halo!"))
        self.assertIn("Halo!", out[-1])
        self.assertTrue(handle_sandbox_command("/s16-qwen off", ai, emit=out.append))
        self.assertEqual(ai._s16_qwen_sandbox.turns, [])
        self.assertFalse(hasattr(ai, "history"))
        self.assertFalse(hasattr(ai, "_groq_chat_h39"))

    def test_direct_identity_with_greeting_never_calls_base_model(self):
        s = SandboxSession(active=True, endpoint=URL)
        model = Mock(return_value="Aku Qwen3.5 dari Alibaba.")
        code, answer = reply(s, "Halo, siapa kamu?", chat=model)
        self.assertEqual(code, "ok")
        self.assertIn("Satou", answer)
        self.assertNotIn("Alibaba", answer)
        model.assert_not_called()
        self.assertEqual(len(s.turns), 2)

    def test_identity_without_greeting_uses_project_canonical_reply(self):
        from satou.core.character_session import identity_reply
        s = SandboxSession(active=True, endpoint=URL)
        for question in ("Siapa kamu?", "Namamu siapa?", "Perkenalkan dirimu."):
            answer = reply(s, question, chat=Mock(
                side_effect=AssertionError("identity model called")))[1]
            self.assertEqual(answer, identity_reply(question, "satou"))
        self.assertEqual(len(s.turns), 6)

    def test_nonidentity_still_calls_qwen_and_preserves_technical_truth(self):
        s = SandboxSession(active=True, endpoint=URL)
        model = Mock(return_value="Aku memakai model lokal Qwen.")
        code, answer = reply(s, "Kamu menggunakan model apa?", chat=model)
        self.assertEqual((code, answer), ("ok", "Aku memakai model lokal Qwen."))
        model.assert_called_once()
        system_prompt = model.call_args.args[1][0]["content"]
        self.assertIn("teknologi", system_prompt)
        self.assertIn("Satou", system_prompt)

    def test_identity_is_bounded_in_ram_and_cleared_by_off(self):
        s = SandboxSession(active=True, endpoint=URL)
        model = Mock(return_value="Jawaban.")
        for _ in range(4):
            code, answer = reply(s, "Halo, siapa kamu?", chat=model)
            self.assertEqual(code, "ok")
        model.assert_not_called()
        self.assertEqual(len(s.turns), 6)
        disable(s)
        self.assertEqual(s.turns, [])
        self.assertFalse(s.active)

    def test_bad_subcommand_does_not_start_model(self):
        ai = SimpleNamespace(settings=SimpleNamespace(ollama_url=URL))
        outputs = []
        handle_sandbox_command("/s16-qwen /screen", ai, emit=outputs.append)
        self.assertIn("Format", outputs[0])
        self.assertFalse(ai._s16_qwen_sandbox.active)

    def test_status_command_does_not_probe_or_synthesize(self):
        ai = SimpleNamespace(settings=SimpleNamespace(ollama_url=URL))
        outputs = []
        self.assertTrue(handle_sandbox_command("/s16-qwen status", ai,
                                               emit=outputs.append,
                                               fetch_tags=lambda _: self.fail("network"),
                                               chat=lambda *a, **k: self.fail("chat")))
        self.assertIn("nonaktif", outputs[0])


if __name__ == "__main__":
    unittest.main()
