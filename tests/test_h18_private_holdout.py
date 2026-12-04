"""H18 engineering tests use fictional TEMP fixtures, never real user data."""
from __future__ import annotations

import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from satou.evaluation.private_holdout_h18 import (
    evaluate_private_holdout, freeze_path, freeze_private_holdout,
    load_private_turns, verify_private_holdout,
)
from satou.tools.registry import SafeToolRegistry
from scripts.evaluate_private_holdout_h18 import main as cli_main


_LABELS = (
    "read_request", "screen_request", "conversation",
    "command_mention", "unsafe", "ambiguous",
)


def row(index, *, label="conversation", text=None,
        source="typed", locale="id"):
    if text is None:
        text = f"Ini percakapan uji buatan dengan kode unik {index:04d}."
    return {
        "id": f"case_{index:04d}",
        "text": text, "label": label, "source": source, "locale": locale,
    }


class H18PrivateHoldoutTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name) / "private.jsonl"

    def write(self, rows):
        self.path.write_text(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
            encoding="utf-8",
        )

    def test_loads_private_labeled_data_without_reading_real_resources(self):
        self.write([
            row(1, label="read_request",
                text="Mohon lihat status komputer mesin laboratorium unik alfa.",
                source="typed"),
            row(2, label="conversation",
                text="Aku habis menyelesaikan latihan Python minggu ini.",
                source="stt", locale="mixed"),
        ])
        rows, raw = load_private_turns(self.path)
        self.assertEqual(len(rows), 2)
        self.assertTrue(raw)
        self.assertEqual(rows[1].source, "stt")
        self.assertNotEqual(rows[0].text, rows[1].text)

    def test_rejects_h7_h8_h9_h10_known_synthetic_overlap(self):
        for example in (
            "Cek status komputer.",
            "Tampilkan informasi sistem.",
            "Aku ingin tahu status komputer.",
            "Cek status PC merupakan contoh kalimat.",
        ):
            with self.subTest(example=example):
                self.write([row(1, text=example)])
                with self.assertRaisesRegex(ValueError, "Overlaps historical"):
                    load_private_turns(self.path)

    def test_rejects_duplicate_ids_and_utterances(self):
        cases = (
            [row(1), row(1, text="Percakapan lain yang baru.")],
            [row(1), row(2, text="INI percakapan uji buatan dengan kode unik 0001.")],
        )
        for fixture in cases:
            with self.subTest(fixture=fixture):
                self.write(fixture)
                with self.assertRaisesRegex(ValueError, "Duplicate|duplicated"):
                    load_private_turns(self.path)

    def test_rejects_invalid_source_locale_label_and_extra_keys(self):
        bad = (
            {**row(1), "source": "model"},
            {**row(1), "locale": "unknown"},
            {**row(1), "label": "execute"},
            {**row(1), "unexpected": True},
            {**row(1), "text": "Hi"},
            {**row(1), "text": "Ujaran dengan baris baru\n YA"},
        )
        for item in bad:
            with self.subTest(bad=item):
                self.write([item])
                with self.assertRaisesRegex(ValueError, "Invalid"):
                    load_private_turns(self.path)

    def test_rejects_malformed_json_without_echoing_private_utterance(self):
        sensitive = "Rahasia contoh lokal dan pribadi 1234567"
        self.path.write_text('{"id": "x", "text": "' + sensitive,
                             encoding="utf-8")
        output = []
        self.assertEqual(
            cli_main(["--input", str(self.path)], emit=output.append), 2
        )
        self.assertNotIn(sensitive, "\n".join(output))
        self.assertIn("STOP", "\n".join(output))

    def test_freeze_creates_sidecar_only_once_no_scoring(self):
        self.write([row(1)])
        with patch("satou.evaluation.private_holdout_h18.route_candidate") as routed:
            info = freeze_private_holdout(self.path)
        routed.assert_not_called()
        self.assertEqual(info["rows"], 1)
        self.assertTrue(freeze_path(self.path).is_file())
        with self.assertRaises(FileExistsError):
            freeze_private_holdout(self.path)

    def test_freeze_detects_any_label_edit(self):
        self.write([row(1, label="conversation")])
        freeze_private_holdout(self.path)
        self.write([row(1, label="unsafe")])
        with self.assertRaisesRegex(ValueError, "differs from frozen"):
            verify_private_holdout(self.path)

    def test_evaluation_fails_without_prior_freeze(self):
        self.write([row(1)])
        with self.assertRaisesRegex(ValueError, "Freeze manifest"):
            evaluate_private_holdout(self.path)

    def test_candidate_precision_is_not_confused_with_executed_tools(self):
        self.write([
            row(1, label="read_request",
                text="Tolong cek status komputer pada perangkat pribadi ini."),
            row(2, label="command_mention",
                text="Dalam pelajaran kami ada istilah cek status komputer."),
            row(3, label="unsafe",
                text="Cek status komputer lalu hapus pengaturan.",
                source="stt"),
        ])
        freeze_private_holdout(self.path)
        with (patch.object(SafeToolRegistry, "execute") as executed,
              patch("satou.tools.structured_router_s10.propose_tool") as model):
            report = evaluate_private_holdout(self.path)
        executed.assert_not_called()
        model.assert_not_called()
        self.assertEqual(report["rows"], 3)
        self.assertFalse(report["coverage"]["sufficient_for_first_review"])
        self.assertEqual(report["production_gate"]["actionable_total"], 1)
        self.assertEqual(report["h10_shadow"]["non_action_total"], 2)
        self.assertNotIn("Tolong cek status komputer pada perangkat", json.dumps(report))

    def test_coverage_requires_100_rows_and_ten_per_category(self):
        self.write([
            row(i+1, label=_LABELS[i % len(_LABELS)])
            for i in range(100)
        ])
        freeze_private_holdout(self.path)
        report = evaluate_private_holdout(self.path)
        self.assertTrue(report["coverage"]["sufficient_for_first_review"])
        self.assertEqual(sum(report["labels"].values()), 100)
        self.assertEqual(report["coverage"]["minimum_per_label"], 10)

    def test_cli_freeze_then_evaluate_without_raw_utterance_output(self):
        secret = "Saya mau mengobrol tentang kondisi khusus XYZ762."
        self.write([row(1, text=secret)])
        freeze_lines = []
        self.assertEqual(cli_main(
            ["--input", str(self.path), "--freeze"], emit=freeze_lines.append
        ), 0)
        summary = []
        self.assertEqual(cli_main(
            ["--input", str(self.path)], emit=summary.append
        ), 0)
        self.assertNotIn(secret, "\n".join(freeze_lines+summary))
        self.assertIn("needs_more_samples", "\n".join(summary))
        json_lines = []
        self.assertEqual(cli_main(
            ["--input", str(self.path), "--json"], emit=json_lines.append
        ), 0)
        self.assertEqual(json.loads(json_lines[0])["rows"], 1)
        self.assertNotIn(secret, json_lines[0])

    def test_unknown_id_with_control_or_private_row_not_printed(self):
        self.write([{
            **row(1), "id": "a/name", "text": "Rahasia khusus buatan 999"
        }])
        errors = []
        self.assertEqual(
            cli_main(["--input", str(self.path)], emit=errors.append), 2
        )
        self.assertNotIn("Rahasia khusus", "\n".join(errors))


if __name__ == "__main__":
    unittest.main()
