"""H19: collector tests use synthetic data only in TemporaryDirectory.

Mocked terminal input; no microphone, UI, LLM, real user files or tools.
"""
from __future__ import annotations

import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from satou.evaluation.private_collector_h19 import (
    append_private_record, fresh_record_id, make_companion_record,
    make_utterance_record, private_collection_status,
)
from satou.evaluation.private_holdout_h18 import (
    freeze_private_holdout, load_private_turns,
)
from satou.evaluation.companion_review_h18 import (
    freeze_companion_reviews, load_reviews,
)
from satou.tools.registry import SafeToolRegistry
from scripts.collect_h19_evidence import main


def fake_answers(*values):
    answers = iter(values)
    return lambda _: next(answers)


class H19CollectorTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "data" / "h18"
        self.holdout = self.root / "holdout.jsonl"
        self.companion = self.root / "companion_reviews.jsonl"
        self.text = "Aku ingin mencoba analisis data Python di hari Jumat."

    def utterance(self, text=None, label="conversation"):
        return make_utterance_record(
            self.text if text is None else text, label, "typed", "id"
        )

    def test_one_manual_entry_is_privately_stored_and_validated(self):
        count = append_private_record(self.root, "utterance", self.utterance())
        self.assertEqual(count, 1)
        self.assertEqual(load_private_turns(self.holdout)[0][0].text, self.text)
        self.assertTrue(self.holdout.is_file())

    def test_multiple_entries_append_and_only_counts_are_public(self):
        for n in range(1, 4):
            self.assertEqual(append_private_record(
                self.root, "utterance",
                self.utterance(text=f"Ujaran baru mengenai proyek Python {n:03d}.")
            ), n)
        status = private_collection_status(self.root)
        self.assertEqual(status["utterance"]["rows"], 3)
        self.assertEqual(status["utterance"]["labels"]["conversation"], 3)
        self.assertFalse(status["utterance"]["ready_to_freeze_first_review"])

    def test_malformed_new_record_leaves_prior_file_bytes_identical(self):
        append_private_record(self.root, "utterance", self.utterance())
        before = self.holdout.read_bytes()
        with self.assertRaisesRegex(ValueError, "Invalid"):
            append_private_record(
                self.root, "utterance",
                self.utterance(text="Oops", label="not_a_label"),
            )
        self.assertEqual(self.holdout.read_bytes(), before)

    def test_historical_overlap_rejected_without_modifying_existing(self):
        append_private_record(self.root, "utterance", self.utterance())
        before = self.holdout.read_bytes()
        with self.assertRaisesRegex(ValueError, "Overlaps historical"):
            append_private_record(self.root, "utterance", self.utterance(
                text="Cek status komputer.", label="read_request"
            ))
        self.assertEqual(self.holdout.read_bytes(), before)

    def test_duplicate_phrase_different_case_cannot_be_appended(self):
        append_private_record(self.root, "utterance", self.utterance())
        before = self.holdout.read_bytes()
        with self.assertRaisesRegex(ValueError, "Duplicate utterance"):
            append_private_record(self.root, "utterance", self.utterance(
                text=self.text.upper(),
            ))
        self.assertEqual(self.holdout.read_bytes(), before)

    def test_freezing_blocks_any_further_appends(self):
        append_private_record(self.root, "utterance", self.utterance())
        freeze_private_holdout(self.holdout)
        with self.assertRaisesRegex(ValueError, "already frozen"):
            append_private_record(self.root, "utterance", self.utterance(
                text="Ujaran lain yang berbeda dari sebelumnya."
            ))
        self.assertEqual(private_collection_status(
            self.root)["utterance"]["rows"], 1)
        self.assertTrue(private_collection_status(self.root)["utterance"]["frozen"])

    def test_companion_reviews_use_h18_schema_and_freeze(self):
        r = make_companion_record("satou", "voice", "mixed",
                                  "5", "4", "3", "n", "y")
        self.assertEqual(append_private_record(
            self.root, "companion", r
        ), 1)
        record = load_reviews(self.companion)[0][0]
        self.assertEqual(record["character"], "satou")
        self.assertTrue(record["overly_short"])
        self.assertFalse(record["unsolicited_offer"])
        freeze_companion_reviews(self.companion)
        with self.assertRaisesRegex(ValueError, "already frozen"):
            append_private_record(self.root, "companion", r)

    def test_bad_companion_rating_or_character_never_written(self):
        for naturalness in ("0", "6", "N/A", ""):
            with self.subTest(naturalness=naturalness), self.assertRaises(
                ValueError
            ):
                make_companion_record("capri", "chat", "id",
                                      naturalness, "4", "5", "y", "n")
        bad = make_companion_record(
            "unknown", "chat", "id", "4", "4", "5", "n", "n"
        )
        with self.assertRaisesRegex(ValueError, "Invalid"):
            append_private_record(self.root, "companion", bad)
        self.assertFalse(self.companion.exists())

    def test_random_ids_are_opaque_and_have_correct_kind_prefix(self):
        a, b = fresh_record_id("utterance"), fresh_record_id("utterance")
        self.assertNotEqual(a, b)
        self.assertTrue(a.startswith("u_"))
        self.assertTrue(fresh_record_id("companion").startswith("r_"))

    def test_cli_declining_mula_i_does_not_create_any_data(self):
        output = []
        self.assertEqual(main(
            ["--kind", "utterance", "--limit", "5"],
            root=self.root, emit=output.append,
            prompt=fake_answers("tidak"),
        ), 0)
        self.assertFalse(self.holdout.exists())
        self.assertTrue(any("Tidak disimpan" in s for s in output))

    def test_cli_guides_utterance_without_raw_echo_or_model_calls(self):
        logs = []
        with (patch.object(SafeToolRegistry, "execute") as execute,
              patch("satou.tools.structured_router_s10.propose_tool") as planner):
            result = main(
                ["--kind", "utterance", "--limit", "2"],
                root=self.root, emit=logs.append,
                prompt=fake_answers(
                    "MULAI", self.text, "conversation", "typed", "id",
                    "Belajar basis data hari ini cukup menyenangkan.",
                    "conversation", "typed", "id",
                ),
            )
        self.assertEqual(result, 0)
        self.assertEqual(len(load_private_turns(self.holdout)[0]), 2)
        self.assertNotIn(self.text, "\n".join(logs))
        execute.assert_not_called()
        planner.assert_not_called()

    def test_cli_companion_mode_collects_only_rating_values(self):
        output = []
        answers = fake_answers(
            "MULAI", "",
            "capri", "chat", "id", "4", "5", "4", "n", "n",
        )
        self.assertEqual(main(
            ["--kind", "companion", "--limit", "1"],
            root=self.root, emit=output.append, prompt=answers
        ), 0)
        row = load_reviews(self.companion)[0][0]
        self.assertEqual(row["character"], "capri")
        self.assertEqual(row["naturalness"], 4)
        self.assertEqual(private_collection_status(
            self.root)["companion"]["characters"]["capri"], 1)

    def test_cli_interrupted_input_saves_nothing_partial(self):
        def broken(question):
            if "MULAI" in question:
                return "MULAI"
            raise EOFError("offline")
        logs = []
        self.assertEqual(main(
            ["--kind", "utterance", "--limit", "5"],
            root=self.root, emit=logs.append, prompt=broken
        ), 0)
        self.assertFalse(self.holdout.exists())
        self.assertTrue(any("interrupted" in row for row in logs))

    def test_status_shows_counts_but_not_private_utterances(self):
        append_private_record(self.root, "utterance", self.utterance())
        output = []
        self.assertEqual(main(
            ["--status"], root=self.root, emit=output.append,
        ), 0)
        self.assertTrue(any("conversation: 1" in x for x in output))
        self.assertNotIn(self.text, "\n".join(output))

    def test_invalid_limit_refuses_to_read_terminal(self):
        with patch("builtins.input") as term:
            self.assertEqual(main(
                ["--kind", "utterance", "--limit", "0"], root=self.root,
                emit=lambda _: None,
            ), 2)
        term.assert_not_called()


if __name__ == "__main__":
    unittest.main()
