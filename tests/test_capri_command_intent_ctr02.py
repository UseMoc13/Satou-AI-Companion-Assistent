"""CTR-02B deterministic alias resolver regression tests."""
import unittest

from satou.tools.capri_command_envelope_ctr02 import (
    gesture_command_envelope, parse_command_envelope,
)
from satou.tools.capri_command_intent_ctr02 import resolve_envelope, resolve_text


class CapriCommandIntentCtr02Tests(unittest.TestCase):
    def test_aliases_map_to_existing_registered_intents(self):
        cases = {
            "daftar aplikasi yang terbuka": "agent_desktop_list_apps",
            "tampilkan jendela yang sedang terbuka": "agent_desktop_list_windows",
            "jendela apa yang aktif": "agent_desktop_active_window",
            "cek jumlah monitor": "agent_desktop_list_displays",
            "kecilkan jendela Notepad": "agent_desktop_registered_window",
            "besarkan jendela Notepad": "agent_desktop_registered_window",
            "fokuskan ke Notepad": "agent_desktop_registered_window",
            "pulihkan jendela Notepad": "agent_desktop_registered_window",
            "tutup aplikasi Notepad": "agent_desktop_close_app",
            "ambil screenshot Notepad": "agent_desktop_screenshot",
            "baca tulisan di Notepad": "agent_desktop_ocr",
        }
        for phrase, expected in cases.items():
            with self.subTest(phrase=phrase):
                result = resolve_text(phrase)
                self.assertEqual(result.status, "resolved")
                self.assertEqual(result.intent.tool_id, expected)

    def test_application_launch_alias_uses_registered_parser(self):
        result = resolve_text("buka aplikasi Notepad")
        self.assertEqual(result.status, "resolved")
        self.assertEqual(result.intent.tool_id, "agent_desktop_launch")

    def test_browser_search_alias_uses_existing_browser_parser(self):
        result = resolve_text("cari musik di YouTube")
        self.assertEqual(result.status, "resolved")
        self.assertEqual(result.intent.tool_id, "agent_desktop_browser_navigate")

    def test_negation_and_conditions_abstain(self):
        for phrase in (
            "jangan screenshot Notepad",
            "batal kecilkan jendela Notepad",
            "kalau Notepad terbuka kecilkan jendelanya",
            "mungkin buka aplikasi Notepad",
        ):
            with self.subTest(phrase=phrase):
                self.assertEqual(resolve_text(phrase).status, "abstained")

    def test_questions_are_not_commands(self):
        self.assertEqual(resolve_text("buka Notepad?").reason, "question_not_command")

    def test_unknown_or_ambiguous_targets_abstain(self):
        for phrase in ("buka aplikasi yang tadi", "screenshot", "baca tulisan di layar", "baca tulisan di monitor", "ocr pada seluruh layar"):
            with self.subTest(phrase=phrase):
                self.assertEqual(resolve_text(phrase).status, "abstained")

    def test_compound_workflow_uses_existing_bounded_planner(self):
        result = resolve_text("buka kalkulator lalu besarkan jendelanya")
        self.assertEqual(result.status, "resolved")
        self.assertEqual(result.intent.tool_id, "agent_desktop_task_plan")

    def test_envelope_resolution_is_modality_independent(self):
        text = "Capri, kecilkan jendela Notepad"
        results = [
            resolve_envelope(parse_command_envelope(text, source=source))
            for source in ("voice", "text", "dock")
        ]
        self.assertEqual({r.intent.tool_id for r in results}, {"agent_desktop_registered_window"})

    def test_same_command_window_reference_is_expanded_explicitly(self):
        result = resolve_text("buka kalkulator lalu besarkan jendelanya")
        self.assertEqual(result.status, "resolved")
        self.assertEqual(result.intent.tool_id, "agent_desktop_task_plan")

    def test_ocr_requires_an_explicit_application_target(self):
        for phrase in (
            "baca tulisan di layar",
            "baca tulisan di monitor",
            "baca tulisan di seluruh layar",
            "ocr pada seluruh layar",
            "ocr untuk desktop",
            "ocr semua monitor",
        ):
            with self.subTest(phrase=phrase):
                self.assertEqual(resolve_text(phrase).status, "abstained")
        result = resolve_text("baca tulisan di Notepad")
        self.assertEqual(result.status, "resolved")
        self.assertEqual(result.intent.tool_id, "agent_desktop_ocr")

    def test_gesture_does_not_fall_through_to_free_text(self):
        result = resolve_envelope(gesture_command_envelope("open_palm"))
        self.assertEqual(result.status, "abstained")
        self.assertEqual(result.reason, "gesture_map_not_connected")


if __name__ == "__main__":
    unittest.main()
