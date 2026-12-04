"""S16 A9 local-only persona diagnostics; mocks never call external providers."""
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from satou.core.dual_mode_readiness_s16 import SATOU_TARGET
from satou.core.qwen_persona_quality_s16 import (
    QualityTally, report, review_turn,
)
from satou.core.manual_qwen_terminal_route_s16 import (
    guard_active_slash, handle_route_command, intercept_typed_chat, route_state,
)

URL = "http://127.0.0.1:11434"


def tags(_):
    import json
    return json.dumps({"models": [{"name": SATOU_TARGET}]}).encode()


def owner():
    return SimpleNamespace(settings=SimpleNamespace(
        character_id="satou", ollama_url=URL))


class PersonaQualityTests(unittest.TestCase):
    def test_unprompted_model_mention_is_flagged(self):
        flags = review_turn("Apa itu Python?", "Qwen adalah aku di balik layar.")
        self.assertIn("unprompted_model_mention", flags)

    def test_explicit_model_question_not_flagged(self):
        flags = review_turn("Kamu menggunakan model apa?", "Aku memakai Qwen lokal.")
        self.assertNotIn("unprompted_model_mention", flags)

    def test_unsolicited_question_is_flagged(self):
        flags = review_turn("Jelaskan Python.", "Python bahasa pemrograman. Mau contoh?")
        self.assertIn("unsolicited_followup", flags)

    def test_user_request_for_dialogue_not_overflagged(self):
        flags = review_turn("Ayo ngobrol, tanya aku tentang Python.", "Kamu suka Python?")
        self.assertNotIn("unsolicited_followup", flags)

    def test_claim_to_have_changed_pc_is_only_flagged_not_executed(self):
        flags = review_turn("Halo", "Aku sudah menghapus file itu.")
        self.assertIn("unsupported_action_claim", flags)

    def test_repeated_short_phrase_flagged(self):
        flags = review_turn("Halo", "Aku sedang belajar. Aku sedang belajar.")
        self.assertIn("repeated_phrase", flags)

    def test_tally_never_stores_raw_text(self):
        tracker = QualityTally()
        secret = "private-name-from-example"
        tracker.add(review_turn("Apa itu Python?", f"Qwen {secret}. Mau lanjut?"))
        self.assertEqual(tracker.reviewed, 1)
        self.assertEqual(tracker.counts["unprompted_model_mention"], 1)
        self.assertEqual(tracker.counts["unsolicited_followup"], 1)
        self.assertNotIn(secret, str(tracker))
        self.assertNotIn(secret, " ".join(report(tracker)))

    def test_manual_quality_audit_readonly_does_not_probe(self):
        ai = owner()
        output = []
        self.assertTrue(handle_route_command("/s16-chat qa", ai, emit=output.append,
                                             fetch_tags=lambda _: self.fail("network")))
        self.assertIn("0 respons", output[0])
        self.assertFalse(route_state(ai).session.active)

    def test_active_qwen_turn_counts_flags_and_qa_slash_is_allowed(self):
        ai = owner()
        handle_route_command("/s16-chat on", ai, emit=lambda _: None,
                             fetch_tags=tags)
        outputs = []
        chat = Mock(return_value="Qwen bisa membantu. Ingin contoh?")
        self.assertTrue(intercept_typed_chat("Jelaskan Python.", ai,
                                             emit=outputs.append, chat=chat))
        self.assertEqual(route_state(ai).quality.reviewed, 1)
        self.assertFalse(guard_active_slash("/s16-chat qa", ai))
        handle_route_command("/s16-chat qa", ai, emit=outputs.append)
        self.assertIn("1 respons", outputs[-4])
        self.assertEqual(len(route_state(ai).session.turns), 2)

    def test_off_resets_both_private_history_and_quality_counts(self):
        ai = owner()
        handle_route_command("/s16-chat on", ai, emit=lambda _: None,
                             fetch_tags=tags)
        intercept_typed_chat("Jelaskan Python.", ai, emit=lambda _: None,
                             chat=lambda *args, **kw: "Qwen. Mau contoh?")
        self.assertEqual(route_state(ai).quality.reviewed, 1)
        handle_route_command("/s16-chat off", ai, emit=lambda _: None)
        self.assertEqual(route_state(ai).quality.reviewed, 0)
        self.assertEqual(route_state(ai).session.turns, [])
        self.assertFalse(route_state(ai).session.active)

    def test_failed_turn_not_counted_and_main_route_untouched(self):
        ai = owner()
        ai.reply = Mock(side_effect=AssertionError("legacy main route"))
        handle_route_command("/s16-chat on", ai, emit=lambda _: None,
                             fetch_tags=tags)
        def fail(*args, **kw):
            raise TimeoutError("secret")
        intercept_typed_chat("Halo", ai, emit=lambda _: None, chat=fail)
        self.assertEqual(route_state(ai).quality.reviewed, 0)
        ai.reply.assert_not_called()

    def test_a9_prompt_discourages_auto_questions_and_model_mentions(self):
        from satou.core.local_qwen_chat_sandbox_s16 import SandboxSession, reply
        session = SandboxSession(active=True, endpoint=URL)
        seen = []
        def fake(_model, messages, **kw):
            seen.extend(messages)
            return "Python adalah bahasa pemrograman."
        self.assertEqual(reply(session, "Jelaskan Python.", chat=fake)[0], "ok")
        self.assertIn("Jangan menyebut Qwen", seen[0]["content"])
        self.assertIn("pertanyaan otomatis", seen[0]["content"])


if __name__ == "__main__":
    unittest.main()
