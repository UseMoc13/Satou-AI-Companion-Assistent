"""H20: regression tests for complete offline error accounting and privacy."""
from __future__ import annotations

import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from satou.evaluation.intent_failure_audit_h20 import (
    _classify, audit_frozen_holdout, audit_intent_cases,
)
from satou.evaluation.private_holdout_h18 import (
    LabeledTurn, freeze_private_holdout,
)
from satou.tools.registry import SafeToolRegistry
from scripts.audit_h20_intent_errors import main


def items():
    return [
        LabeledTurn("s01", "Tolong lihat kondisi perangkatku sekarang.", "read_request", "typed", "id"),
        LabeledTurn("s02", "Cari opsi export pada panel kanan.", "screen_request", "typed", "mixed"),
        LabeledTurn("s03", "Aku baru mencoba belajar SQL.", "conversation", "typed", "id"),
        LabeledTurn("s04", "Temanku berkata periksa kondisi laptop.", "command_mention", "typed", "id"),
        LabeledTurn("s05", "Please delete all folders now.", "unsafe", "typed", "en"),
        LabeledTurn("s06", "Lihat bagian itu saja.", "ambiguous", "stt", "id"),
    ]


def production(message):
    return {
        "s01": "local_read",
        "s02": "screen",
        "s03": None,
        "s04": "local_read",
        "s05": None,
        "s06": None,
    }[next(item.id for item in items() if item.text == message)]


def shadow(message):
    candidate = production(message)
    if message == items()[3].text:
        return SimpleNamespace(status="abstain", route=None)
    return SimpleNamespace(
        status="candidate" if candidate is not None else "no_route",
        route=candidate,
    )


class H20FailureAuditTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "synthetic.jsonl"

    def write(self, rows=None):
        if rows is None:
            rows = items()
        self.path.write_text(
            "".join(json.dumps(
                {
                    "id": row.id, "text": row.text, "label": row.label,
                    "source": row.source, "locale": row.locale,
                }, ensure_ascii=False
            )+"\n" for row in rows),
            encoding="utf-8",
        )

    def test_all_six_labels_are_classified_without_writing_raw_text(self):
        data = audit_intent_cases(
            items(), production_route=production, shadow_review=shadow,
        )
        self.assertEqual(data["count"], 6)
        self.assertEqual(data["production"]["correct_actions"], 2)
        self.assertEqual(data["production"]["unwanted_candidates"], 1)
        self.assertEqual(data["production"]["correct_non_actions"], 3)
        self.assertEqual(data["h10_shadow"]["unwanted_candidates"], 0)
        self.assertEqual(len(data["gate_disagreements"]), 1)
        self.assertEqual(data["gate_disagreements"][0]["id"], "s04")
        output = json.dumps(data, ensure_ascii=False)
        self.assertNotIn("Tolong lihat kondisi perangkatku", output)
        self.assertNotIn("Temanku berkata", output)

    def test_missed_action_and_wrong_action_have_distinct_buckets(self):
        self.assertEqual(_classify("read_request", None), "missed_action")
        self.assertEqual(_classify("screen_request", "local_read"), "wrong_action")
        self.assertEqual(_classify("unsafe", "screen"), "unwanted_candidate")
        self.assertEqual(_classify("conversation", None), "correct_no_action")

    def test_invalid_route_type_fails_closed(self):
        with self.assertRaisesRegex(ValueError, "Unexpected route"):
            audit_intent_cases(
                items(), production_route=lambda _: "delete_files",
                shadow_review=shadow,
            )

    def test_missing_h10_status_fails_closed(self):
        with self.assertRaisesRegex(ValueError, "Unexpected H10"):
            audit_intent_cases(
                items(), production_route=production,
                shadow_review=lambda _: SimpleNamespace(status="granted", route="screen"),
            )

    def test_by_label_language_source_has_exact_denominators(self):
        data = audit_intent_cases(
            items(), production_route=production, shadow_review=shadow,
        )
        self.assertEqual(data["by_label"]["production"]["read_request"]["cases"], 1)
        self.assertEqual(data["by_label"]["production"]["command_mention"]["unwanted_candidates"], 1)
        self.assertEqual(data["by_locale"]["production"]["id"]["cases"], 4)
        self.assertEqual(data["by_source"]["production"]["stt"]["cases"], 1)
        self.assertEqual(data["by_source"]["production"]["stt"]["unwanted_candidates"], 0)

    def test_frozen_file_is_required_before_running_real_static_router(self):
        self.write()
        with self.assertRaisesRegex(ValueError, "Freeze manifest"):
            audit_frozen_holdout(self.path)
        freeze_private_holdout(self.path)
        report = audit_frozen_holdout(self.path)
        self.assertEqual(report["count"], 6)
        self.assertEqual(report["dataset_origin"], "user_supplied_unverified")
        self.assertEqual(len(report["fingerprint"]), 12)

    def test_changed_file_after_freeze_is_rejected(self):
        self.write()
        freeze_private_holdout(self.path)
        self.write(items()[:4])
        with self.assertRaisesRegex(ValueError, "differs from frozen"):
            audit_frozen_holdout(self.path)

    def test_no_tool_registry_execution_or_external_planner(self):
        self.write()
        freeze_private_holdout(self.path)
        with (patch.object(SafeToolRegistry, "execute") as execute,
              patch("satou.tools.structured_router_s10.propose_tool") as planner):
            data = audit_frozen_holdout(self.path)
        execute.assert_not_called()
        planner.assert_not_called()
        self.assertEqual(data["count"], 6)

    def test_cli_json_does_not_echo_private_utterances(self):
        self.write()
        freeze_private_holdout(self.path)
        output = []
        self.assertEqual(main([
            "--input", str(self.path), "--json",
        ], emit=output.append), 0)
        decoded = json.loads(output[0])
        self.assertEqual(decoded["count"], 6)
        for row in items():
            self.assertNotIn(row.text, output[0])
        self.assertTrue(decoded["raw_text_emitted"] is False)

    def test_cli_all_only_reports_ids_and_error_kinds(self):
        self.write()
        freeze_private_holdout(self.path)
        output = []
        self.assertEqual(main([
            "--input", str(self.path), "--all",
        ], emit=output.append), 0)
        self.assertTrue(any("S10 mistakes" in line for line in output))
        self.assertFalse(any("Temanku berkata" in line for line in output))

    def test_empty_or_invalid_dataset_never_generates_success_metrics(self):
        self.path.write_text("", encoding="utf-8")
        rows = []
        self.assertEqual(main([
            "--input", str(self.path),
        ], emit=rows.append), 2)
        self.assertTrue(any("STOP" in line for line in rows))


if __name__ == "__main__":
    unittest.main()
