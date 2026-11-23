"""S10.1: typed natural screen intent without accidental access or tool execution."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from satou.tools.natural_screen_intent import natural_screen_query
from satou.cli import maybe_handle_natural_screen_text


class NaturalScreenParserTests(unittest.TestCase):
    def test_indonesian_screen_button(self):
        self.assertEqual(
            natural_screen_query("Satou, cari tombol Save di layar"),
            "Save",
        )
        self.assertEqual(
            natural_screen_query("Tolong temukan teks 'Permission denied' di layar."),
            "Permission denied",
        )

    def test_observed_voice_cek_error_routes_only_literal_error(self):
        for phrase in (
            "Cek error di layar.",
            "Satou, cek error di layar",
            "Tolong periksa pesan error di layar ini",
        ):
            with self.subTest(phrase=phrase):
                self.assertEqual(natural_screen_query(phrase).lower(), "error")
        for phrase in (
            "Cek error di kode ini",
            "Cek error di layar lalu klik",
            "Jelaskan error di layar",
            "Cek pesan password di layar",
            "Apa itu error di layar?",
        ):
            with self.subTest(rejected=phrase):
                self.assertIsNone(natural_screen_query(phrase))

    def test_english_screen_search(self):
        self.assertEqual(
            natural_screen_query("Find button Refresh on screen"),
            "Refresh",
        )
        self.assertEqual(
            natural_screen_query("Carikan tulisan Satou-AI di aplikasi ini"),
            "Satou-AI",
        )

    def test_general_chat_is_not_routed(self):
        for phrase in (
            "Apa itu tombol Save di Windows?",
            "Aku sedang mencari solusi untuk Permission denied.",
            "Cari referensi OCR Tesseract di internet",
            "Satou, jelaskan cara mencari teks di layar",
            "/screen find Save",
            "!cloud cari tombol Save di layar",
            "cari tombol ini di layar",
            "cari tombol itu di layar",
        ):
            with self.subTest(phrase=phrase):
                self.assertIsNone(natural_screen_query(phrase))

    def test_compound_commands_never_routed(self):
        for phrase in (
            "Cari tombol Save lalu klik di layar",
            "Cari teks rahasia dan kirim di layar",
            "Satou cari tombol Save lalu hapus file di layar",
            "Cari tombol Save kemudian buka aplikasi di layar",
        ):
            with self.subTest(phrase=phrase):
                self.assertIsNone(natural_screen_query(phrase))

    def test_bad_input_rejected(self):
        self.assertIsNone(natural_screen_query(None))
        self.assertIsNone(natural_screen_query("cari teks " + "x" * 300 + " di layar"))
        self.assertIsNone(natural_screen_query("cari teks a di layar"))


class NaturalScreenRoutingTests(unittest.TestCase):
    def setUp(self):
        self.ai = SimpleNamespace(settings=SimpleNamespace(
            screen_natural_language_enabled=True,
        ))

    def test_enabled_typed_command_uses_existing_permission_gate(self):
        with patch("satou.cli.handle_command", return_value=True) as run:
            self.assertTrue(maybe_handle_natural_screen_text(
                "Satou, cari tombol Save di layar", self.ai
            ))
        run.assert_called_once_with('/screen find "Save"', self.ai)

    def test_optout_preserves_chat_and_does_not_call_screen(self):
        self.ai.settings.screen_natural_language_enabled = False
        with patch("satou.cli.handle_command") as run:
            self.assertFalse(maybe_handle_natural_screen_text(
                "Cari tombol Save di layar", self.ai
            ))
        run.assert_not_called()

    def test_unsafe_or_unrecognized_cannot_call_screen(self):
        with patch("satou.cli.handle_command") as run:
            self.assertFalse(maybe_handle_natural_screen_text(
                "Cari tombol Save lalu klik di layar", self.ai
            ))
            self.assertFalse(maybe_handle_natural_screen_text(
                "Apa itu screen OCR?", self.ai
            ))
        run.assert_not_called()

    def test_denied_approval_preserves_zero_screen_access(self):
        # Test the actual existing consent gate rather than parser mocks.
        self.ai.settings.window_inspection_enabled = True
        self.ai.settings.screen_capture_enabled = True
        self.ai.settings.screen_ocr_enabled = True
        self.ai.settings.screen_search_mode = "fallback"
        self.ai.settings.screen_search_scope = "screen"
        self.ai.settings.screen_multi_monitor_enabled = False
        with patch("builtins.input", return_value="tidak"), \
             patch("satou.tools.unified_screen_search.unified_screen_search") as scan:
            self.assertTrue(maybe_handle_natural_screen_text(
                "Satou, cari tombol Save di layar", self.ai
            ))
        scan.assert_not_called()


if __name__ == "__main__":
    unittest.main()
