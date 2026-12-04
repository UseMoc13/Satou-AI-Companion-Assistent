"""S10.2: local model proposal, conservative routing and two consent gates."""
import io
import json
import unittest
from contextlib import redirect_stdout
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from satou.tools.local_screen_intent import (
    ScreenIntentProposal, may_request_screen_search,
    validate_screen_intent, propose_screen_intent, explicit_user_label,
)
from satou.cli import maybe_handle_local_screen_intent


class LocalScreenIntentRulesTests(unittest.TestCase):
    def test_varied_indonesian_and_english_queries_are_candidates(self):
        for phrase in (
            "Satou, di mana tombol Save?",
            "Aku nggak bisa menemukan tombol Save.",
            "Tunjukkan letak tombol Refresh di aplikasi ini.",
            "Where is the Save button on screen?",
            "Bantu cari label Permission denied di layar",
        ):
            with self.subTest(phrase=phrase):
                self.assertTrue(may_request_screen_search(phrase))

    def test_general_chat_and_unsafe_commands_not_sent_to_model(self):
        for phrase in (
            "Apa itu tombol Save?",
            "Jelaskan cara menggunakan layar Windows",
            "Cari referensi UI Automation di internet",
            "Halo Satou",
            "Cari tombol Save lalu klik di layar",
            "Cari tombol Save dan hapus file di layar",
            "Buka aplikasi lalu cari tombol Save",
            "cari tombol Save dan kirim hasil ke email",
            "/screen find Save",
            "!cloud cari tombol Save di layar",
        ):
            with self.subTest(phrase=phrase):
                self.assertFalse(may_request_screen_search(phrase))

    def test_closed_schema_none_and_explicit_target(self):
        self.assertIsNone(validate_screen_intent(
            {"intent": "none", "target": "", "reason": "bukan pencarian"},
            "Di mana tombol Save?"
        ))
        proposal = validate_screen_intent(
            {"intent": "screen_search", "target": "Save", "reason": "cari UI"},
            "Di mana tombol Save?"
        )
        self.assertEqual(proposal, ScreenIntentProposal("Save", False, "cari UI"))
        inferred = validate_screen_intent(
            {"intent": "screen_search", "target": "Save", "reason": "terjemahan"},
            "Di mana tombol untuk menyimpan dokumen?"
        )
        self.assertTrue(inferred.inferred)

    def test_exact_observed_qwen_proposal_is_grounded_to_save(self):
        # Regression from Windows: Qwen3.5:2b returned full prose as target.
        proposal = validate_screen_intent(
            {"intent": "screen_search",
             "target": "Save button location on screen",
             "reason": "search button"},
            "Satou, di mana tombol Save?"
        )
        self.assertEqual(proposal.target, "Save")
        self.assertFalse(proposal.inferred)

    def test_explicit_labels_are_extracted_from_varied_phrases(self):
        examples = {
            "Satou, di mana tombol Save?": "Save",
            "Aku nggak bisa menemukan tombol Save.": "Save",
            "Tunjukkan letak tombol Refresh di aplikasi ini.": "Refresh",
            "Bantu cari label Permission denied di layar": "Permission denied",
            "Where is the Save button on screen?": "Save",
            "Di mana tombol untuk menyimpan dokumen?": None,
        }
        for utterance, expected in examples.items():
            with self.subTest(utterance=utterance):
                self.assertEqual(explicit_user_label(utterance), expected)

    def test_inferred_instruction_like_targets_are_rejected(self):
        for target in ("Save button location on screen", "find the save button"):
            with self.subTest(target=target), self.assertRaises(ValueError):
                validate_screen_intent(
                    {"intent": "screen_search", "target": target, "reason": "guess"},
                    "Di mana tombol untuk menyimpan dokumen?"
                )

    def test_malformed_or_unsafe_proposal_rejected(self):
        base = {"intent": "screen_search", "target": "Save", "reason": "x"}
        for bad in (
            {**base, "approved": True},
            {**base, "target": "Save lalu klik"},
            {**base, "target": "hapus file"},
            {**base, "target": "ini"},
            {**base, "target": "\nSAVE"},
            {**base, "target": "Save\""},
            {"intent": "none", "target": "Save", "reason": "x"},
            {"intent": "screen_search", "target": 22, "reason": "x"},
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                validate_screen_intent(bad, "Di mana tombol Save?")

    def test_one_ollama_request_strict_json_and_no_tool_calls(self):
        local = MagicMock()
        local._post.return_value = {"message": {"content": json.dumps({
            "intent": "screen_search", "target": "Save", "reason": "UI"
        })}}
        with patch("satou.tools.unified_screen_search.unified_screen_search") as scan:
            result = propose_screen_intent(local, "qwen3.5:2b", "Di mana tombol Save?")
        self.assertEqual(result.target, "Save")
        scan.assert_not_called()
        local._post.assert_called_once()
        endpoint, payload = local._post.call_args.args
        self.assertEqual(endpoint, "/api/chat")
        self.assertFalse(payload["stream"])
        self.assertFalse(payload["think"])
        self.assertEqual(payload["options"]["temperature"], 0)
        self.assertFalse(payload["format"]["additionalProperties"])
        self.assertEqual(payload["format"]["properties"]["intent"]["enum"],
                         ["none", "screen_search"])

    def test_malformed_model_answer_fails_without_retry(self):
        local = MagicMock()
        local._post.return_value = {"message": {"content": "not JSON"}}
        self.assertIsNone(propose_screen_intent(
            local, "qwen3.5:2b", "Di mana tombol Save?"
        ))
        local._post.assert_called_once()

    def test_gate_does_not_call_model_for_unsafe_request(self):
        local = MagicMock()
        self.assertIsNone(propose_screen_intent(
            local, "qwen3.5:2b", "Cari tombol Save lalu klik di layar"
        ))
        local._post.assert_not_called()


class LocalScreenIntentCliTests(unittest.TestCase):
    def setUp(self):
        self.ai = SimpleNamespace(
            settings=SimpleNamespace(
                screen_local_intent_enabled=True, screen_intent_model="qwen3.5:2b",
                num_ctx=4096, keep_alive="30m",
                screen_capture_enabled=True, screen_ocr_enabled=True,
                window_inspection_enabled=True, screen_search_scope="screen",
                screen_search_mode="fallback", screen_multi_monitor_enabled=False,
            ),
            local=MagicMock(),
        )
        self.proposal = ScreenIntentProposal("Save", False, "cari elemen")

    def test_optout_preserves_regular_chat_no_model(self):
        self.ai.settings.screen_local_intent_enabled = False
        with patch("satou.tools.local_screen_intent.propose_screen_intent") as model:
            self.assertFalse(maybe_handle_local_screen_intent(
                "Di mana tombol Save?", self.ai
            ))
        model.assert_not_called()

    def test_target_denied_never_enters_screen_handler(self):
        with patch("satou.tools.local_screen_intent.propose_screen_intent",
                   return_value=self.proposal), \
             patch("builtins.input", return_value="tidak"), \
             patch("satou.cli.handle_command") as execute, \
             redirect_stdout(io.StringIO()):
            self.assertTrue(maybe_handle_local_screen_intent(
                "Di mana tombol Save?", self.ai
            ))
        execute.assert_not_called()

    def test_target_approval_routes_only_via_existing_screen_gate(self):
        with patch("satou.tools.local_screen_intent.propose_screen_intent",
                   return_value=self.proposal), \
             patch("builtins.input", return_value="TARGET"), \
             patch("satou.cli.handle_command", return_value=True) as execute, \
             redirect_stdout(io.StringIO()):
            self.assertTrue(maybe_handle_local_screen_intent(
                "Di mana tombol Save?", self.ai
            ))
        execute.assert_called_once_with('/screen find "Save"', self.ai)

    def test_final_ya_denied_no_ui_or_capture(self):
        with patch("satou.tools.local_screen_intent.propose_screen_intent",
                   return_value=self.proposal), \
             patch("builtins.input", side_effect=["TARGET", "tidak"]), \
             patch("satou.tools.unified_screen_search.unified_screen_search") as scan, \
             redirect_stdout(io.StringIO()):
            self.assertTrue(maybe_handle_local_screen_intent(
                "Di mana tombol Save?", self.ai
            ))
        scan.assert_not_called()

    def test_no_proposal_cannot_ask_approval_or_access_screen(self):
        with patch("satou.tools.local_screen_intent.propose_screen_intent",
                   return_value=None), \
             patch("builtins.input") as approval, \
             patch("satou.cli.handle_command") as execute, \
             redirect_stdout(io.StringIO()):
            self.assertTrue(maybe_handle_local_screen_intent(
                "Di mana tombol Save?", self.ai
            ))
        approval.assert_not_called()
        execute.assert_not_called()

    def test_chat_routing_rejects_compound_without_model(self):
        with patch("satou.tools.local_screen_intent.propose_screen_intent") as model:
            self.assertFalse(maybe_handle_local_screen_intent(
                "Cari tombol Save lalu klik di layar", self.ai
            ))
        model.assert_not_called()


if __name__ == "__main__":
    unittest.main()
