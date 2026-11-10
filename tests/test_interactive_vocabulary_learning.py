"""S4: an approved spoken correction is the ONLY persistence trigger."""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.voice.engine import VoiceEngine, VoicePhase
from satou.voice.vocabulary import load_personal_vocabulary
from satou.voice.vocabulary_learning import (
    read_learned_aliases, save_approved_alias, forget_learned_alias,
)


class LocalLearningStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "aliases.json"
        self.catalog = {"groups": {"games": ["Arknights", "Hollow Knight"]},
                        "confirmed_aliases": [], "suggested_aliases": []}

    def test_only_known_canonical_terms_saved(self):
        self.assertFalse(save_approved_alias("arc night", "Unknown Game", catalog=self.catalog, path=self.path))
        self.assertFalse(self.path.exists())
        self.assertTrue(save_approved_alias("arc night", "Arknights", catalog=self.catalog, path=self.path))
        self.assertEqual(read_learned_aliases(self.path), [{"heard": "arc night", "canonical": "Arknights"}])

    def test_case_insensitive_idempotency_and_no_retargeting(self):
        self.assertTrue(save_approved_alias("arc night", "Arknights", catalog=self.catalog, path=self.path))
        self.assertTrue(save_approved_alias("ARC NIGHT", "Arknights", catalog=self.catalog, path=self.path))
        self.assertFalse(save_approved_alias("arc night", "Hollow Knight", catalog=self.catalog, path=self.path))
        self.assertEqual(len(read_learned_aliases(self.path)), 1)

    def test_reject_large_invalid_control_and_identical(self):
        for heard, canonical in [
            ("", "Arknights"), ("x" * 101, "Arknights"),
            ("hi\nthere", "Arknights"), ("Arknights", "Arknights"),
            ("arc night", "x" * 101),
        ]:
            self.assertFalse(save_approved_alias(heard, canonical, catalog=self.catalog, path=self.path))
        self.assertFalse(self.path.exists())

    def test_corrupt_store_is_not_overwritten(self):
        self.path.write_text("{broken", encoding="utf-8")
        self.assertFalse(save_approved_alias("arc night", "Arknights", catalog=self.catalog, path=self.path))
        self.assertEqual(self.path.read_text(encoding="utf-8"), "{broken")

    def test_remove_by_index(self):
        self.assertTrue(save_approved_alias("arc night", "Arknights", catalog=self.catalog, path=self.path))
        self.assertTrue(save_approved_alias("holo night", "Hollow Knight", catalog=self.catalog, path=self.path))
        self.assertFalse(forget_learned_alias(0, self.path))
        self.assertTrue(forget_learned_alias(1, self.path))
        self.assertEqual(read_learned_aliases(self.path)[0]["heard"], "holo night")

    def test_learning_after_forgetting_every_alias(self):
        self.assertTrue(save_approved_alias("arc night", "Arknights", catalog=self.catalog, path=self.path))
        self.assertTrue(forget_learned_alias(1, self.path))
        self.assertEqual(read_learned_aliases(self.path), [])
        self.assertTrue(save_approved_alias("holo night", "Hollow Knight", catalog=self.catalog, path=self.path))
        self.assertEqual(read_learned_aliases(self.path)[0]["canonical"], "Hollow Knight")

    def test_private_overlay_merges_without_mutating_catalog(self):
        self.assertTrue(save_approved_alias("arc night", "Arknights", catalog=self.catalog, path=self.path))
        catalog_path = Path(self.tmp.name) / "catalog.json"
        catalog_path.write_text(json.dumps(self.catalog), encoding="utf-8")
        merged = load_personal_vocabulary(catalog_path, learned_path=self.path)
        self.assertEqual(merged["confirmed_aliases"][0]["heard"], "arc night")
        self.assertEqual(json.loads(catalog_path.read_text())["confirmed_aliases"], [])

    def test_learned_alias_precedes_seeded_candidate(self):
        self.assertTrue(save_approved_alias("ark night", "Arknights", catalog=self.catalog, path=self.path))
        catalog_path = Path(self.tmp.name) / "catalog.json"
        catalog = dict(self.catalog)
        catalog["suggested_aliases"] = [{"heard":"ark night","canonical":"Arknights","context":["game","main"]}]
        catalog_path.write_text(json.dumps(catalog), encoding="utf-8")
        from satou.voice.vocabulary import alias_candidates
        result = alias_candidates("aku main ark night", load_personal_vocabulary(catalog_path, self.path))
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["source"], "confirmed_aliases")


class VoiceLearningGateTests(unittest.TestCase):
    def engine(self, enabled=True):
        settings = SimpleNamespace(
            name="Satou", profile=False, voice_confirmation=True,
            stt_contextual_correction=True, stt_vocabulary_learning=enabled,
            voice_spoken_confirmation=False, voice_confirm_logprob=-0.85,
            stt_phrase_correction=False, llm_streaming=False,
            tts_backend="windows", piper_model="",
        )
        assistant = SimpleNamespace(settings=settings, reply=Mock(return_value=("OK", "chat")))
        engine = VoiceEngine(assistant)
        engine.phase = VoicePhase.PROCESSING
        return engine, assistant

    def pending(self, enabled=True):
        engine, assistant = self.engine(enabled)
        def transcribe(_):
            engine._last_stt_score = -0.2
            return "Aku main ark night."
        with patch.object(engine, "_transcribe", side_effect=transcribe), patch.object(engine, "_speak"):
            engine._process_turn(b"fake_audio", engine._cancel)
        while not engine.events.empty():
            action, payload = engine.events.get_nowait()
            engine._handle(action, payload)
        self.assertEqual(engine.phase, VoicePhase.CONFIRMING)
        return engine, assistant

    def test_f8_learning_happens_after_approval_only(self):
        engine, assistant = self.pending()
        with patch("satou.voice.vocabulary_learning.save_approved_alias", return_value=True) as save, patch.object(engine, "_speak"):
            save.assert_not_called()
            assistant.reply.assert_not_called()
            engine._handle("f8")
            engine._worker.join(timeout=2)
        save.assert_called_once()
        self.assertEqual(save.call_args.args[:2], ("ark night", "Arknights"))
        assistant.reply.assert_called_once_with("Aku main Arknights.")

    def test_esc_does_not_learn(self):
        engine, assistant = self.pending()
        with patch("satou.voice.vocabulary_learning.save_approved_alias") as save:
            engine._handle("esc")
            save.assert_not_called()
        assistant.reply.assert_not_called()

    def test_f9_does_not_learn(self):
        engine, assistant = self.pending()
        with patch("satou.voice.vocabulary_learning.save_approved_alias") as save, patch.object(engine, "_start_recording"):
            engine._handle("f9")
            save.assert_not_called()
        assistant.reply.assert_not_called()

    def test_opt_out_does_not_persist(self):
        engine, assistant = self.pending(enabled=False)
        with patch("satou.voice.vocabulary_learning.save_approved_alias") as save, patch.object(engine, "_speak"):
            engine._handle("f8")
            engine._worker.join(timeout=2)
            save.assert_not_called()
        assistant.reply.assert_called_once_with("Aku main Arknights.")



class VocabularyCommandTests(unittest.TestCase):
    def test_manual_add_invokes_explicit_store_only(self):
        from satou.cli import handle_command
        ai = SimpleNamespace(settings=SimpleNamespace())
        with patch("satou.voice.vocabulary_learning.save_approved_alias", return_value=True) as save:
            handle_command("/vocab-add ark nites | Arknights", ai)
        save.assert_called_once()
        self.assertEqual(save.call_args.args[:2], ("ark nites", "Arknights"))

    def test_invalid_manual_add_does_not_store(self):
        from satou.cli import handle_command
        ai = SimpleNamespace(settings=SimpleNamespace())
        with patch("satou.voice.vocabulary_learning.save_approved_alias") as save:
            handle_command("/vocab-add missing_separator", ai)
            save.assert_not_called()

    def test_manual_forget_requires_numeric_index(self):
        from satou.cli import handle_command
        ai = SimpleNamespace(settings=SimpleNamespace())
        with patch("satou.voice.vocabulary_learning.forget_learned_alias", return_value=False) as forget:
            handle_command("/vocab-forget abc", ai)
            forget.assert_called_once_with(0)


if __name__ == "__main__":
    unittest.main()
