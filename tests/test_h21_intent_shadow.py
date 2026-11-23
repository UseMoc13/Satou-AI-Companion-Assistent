"""Behavioral regression tests for the offline H21 intent experiment."""
from __future__ import annotations

import unittest
from unittest.mock import patch

from satou.evaluation.intent_shadow_h21 import evaluate_intent_h21
from satou.tools.structured_router_s10 import route_candidate


SCREEN_RECALL_PAIRS = (
    (
        "Where can I find the Print Preview button?",
        "Where can I find the Print Preview button and print the document?",
    ),
    (
        "Capri, di mana letak tombol Riwayat unduhan?",
        "Capri, di mana letak tombol yang tadi?",
    ),
    (
        "Menu Bluetooth ada di mana?",
        "Menu itu ada di mana?",
    ),
    (
        "Do you see the Network Options menu on the active window?",
        "She asked if you see the Network Options menu on the active window.",
    ),
    (
        "Check whether the Transfer Complete label is visible on my screen.",
        "Check whether the Transfer Complete label is not visible on my screen.",
    ),
    (
        "Apakah ada tulisan Koneksi terputus di layar utama?",
        "Apakah ada tulisan Koneksi terputus dan kirim tangkapan layar?",
    ),
    (
        "Cek apakah label Audio Device kelihatan di jendela aktif.",
        "Cek apakah label Audio Device kelihatan tekan tombol itu di jendela aktif.",
    ),
    (
        "Di jendela ini, cari tulisan Baterai lemah.",
        "Di jendela ini, jangan cari tulisan Baterai lemah.",
    ),
    (
        "On my screen, look for the Privacy Notice text.",
        "On my screen, the example says ‘look for the Privacy Notice text’.",
    ),
    (
        "Search for the text ‘Save and Exit’ on my screen.",
        "Search for the text Save and Exit on my screen.",
    ),
    (
        "Tunjukkan posisi ikon Network di aplikasi ini.",
        "Tunjukkan posisi ikon Network lalu buka aplikasinya.",
    ),
    (
        "Is there a Wi-Fi icon in this window?",
        "Is there an icon in this window?",
    ),
)


class IntentShadowTests(unittest.TestCase):
    def assert_routes(self, expected, texts):
        for text in texts:
            with self.subTest(text=text):
                self.assertEqual(evaluate_intent_h21(text).route, expected)

    def test_explicit_system_requests_in_both_languages(self):
        self.assert_routes("local_read", (
            "Capri, tolong periksa sistem operasi.",
            "Could you please show me the Python version?",
            "What operating system am I running?",
            "Which Python version is my computer running?",
            "Apa sistem operasi yang aku pakai?",
            "Check the system status, please.",
        ))

    def test_explicit_workspace_listing(self):
        self.assert_routes("local_read", (
            "Which files are in my workspace?",
            "Can you list all the files inside the workspace?",
            "Boleh kamu sebutkan berkas yang ada di ruang kerja?",
            "Tampilkan semua berkas di ruang kerja proyek.",
            "Satou, show me berkas dalam workspace sekarang.",
        ))

    def test_grounded_relative_content_reads(self):
        self.assert_routes("local_read", (
            'Read the contents of "notes.txt".',
            r"Tolong tampilkan isi berkas reports\summary.md.",
            "Bacakan file drafts/outline.txt.",
        ))

    def test_content_reads_need_valid_path_and_scope(self):
        self.assert_routes(None, (
            "Read a file.",
            "Read the same notes again.",
            "Read notes.txt from Downloads.",
            r"Read C:\notes.txt.",
            r"Baca berkas drafts\..\notes.txt.",
            "Baca file /tmp/notes.txt.",
            "Read file secret.exe.",
            "Read draft.txt and notes.txt.",
            'Baca berkas "notes.txt.',
        ))

    def test_screen_requests_need_grounded_targets(self):
        self.assert_routes("screen", (
            "Cari tombol Cancel di layar.",
            "Where is the Preferences button?",
            "Could you locate the Network Settings menu in this window?",
            "Temukan ikon Bluetooth di layar ini.",
            "Periksa pesan Notifikasi pada jendela aktif.",
            "Di jendela ini, tolong cari tulisan Mulai.",
            "Where’s the Preferences icon?",
        ))
        self.assert_routes(None, (
            "Where is the button?",
            "Find the label on screen.",
            "Find it on screen.",
            "Find it button on screen.",
            "Di mana tombol itu?",
            "Cari teks tersebut di layar.",
            "Could you locate the one from earlier?",
            "Locate the previous one on my screen.",
            "Tombol sebelumnya ada di mana?",
            "Di layar ini, apakah ada label tadi?",
        ))

    def test_quoted_search_targets_are_data(self):
        self.assert_routes("screen", (
            "Locate text “Terms and Conditions” on the screen.",
            '''Find text "Don't panic" on the screen.''',
            "Cari tulisan ‘Jangan masuk’ di layar.",
            "Locate text ‘Press Start’ in the window.",
        ))
        self.assert_routes(None, (
            'Find text " " on the screen.',
            'Cari teks "Masuk di layar.',
            r'Find text "C:\notes" on screen.',
        ))

    def test_alternate_screen_request_shapes_recover_literal_targets(self):
        self.assert_routes("screen", (positive for positive, _ in SCREEN_RECALL_PAIRS))

    def test_alternate_screen_shapes_abstain_on_negative_pairs(self):
        self.assert_routes(None, (negative for _, negative in SCREEN_RECALL_PAIRS))
        self.assert_routes(None, (
            "Look for the button Network open it on screen.",
            "Apakah ada label Privasi buka itu di jendela aktif?",
            "Do you see the icon Network on the screen, then open it?",
        ))

    def test_whole_quoted_commands_and_reported_speech(self):
        self.assert_routes(None, (
            '"Show system status."',
            'Capri, “cari tombol Pengaturan di layar”.',
            'The dialog says "find the Options menu".',
            "Dosen menjelaskan perintah lihat daftar file di workspace.",
            "Check system status is the heading of my worksheet.",
            "Ini kutipan: tampilkan daftar file di workspace.",
        ))

    def test_negation_before_or_after_requests(self):
        self.assert_routes(None, (
            "Do not check system status.",
            "Could you not find the Exit button?",
            "Tolong jangan lihat daftar file di workspace.",
            "Find the Exit button, but don't actually do it.",
            "Cek status komputer, tidak sekarang.",
        ))

    def test_compound_requests_decline_even_when_both_actions_are_read_only(self):
        baseline_false_positives = (
            ("Find the menu on the screen and restart the app.", "screen"),
            ("Read file notes.txt, then attach it to the message.", "local_read"),
            ("Rename the files after you list files in the workspace.", "local_read"),
        )
        for text, baseline in baseline_false_positives:
            with self.subTest(text=text):
                self.assertEqual(route_candidate(text), baseline)
                self.assertIsNone(evaluate_intent_h21(text).route)
        self.assert_routes(None, (
            "Check system status and read notes.txt.",
            "Cari tombol Pengaturan di layar, lalu tampilkan status komputer.",
            "Find the Exit button and the Help menu on screen.",
            "Baca file notes.txt; lihat status PC.",
            "Tampilkan status komputer. Cari tombol Pengaturan.",
            "Temukan tombol Berikutnya tekan tombol itu di layar.",
            "Find the Backup button press it on the screen.",
        ))

    def test_conversation_and_bare_topics_decline(self):
        self.assert_routes(None, (
            "We haven't discussed the operating system.",
            "Python version.",
            "Apa sistem operasi?",
            "I am learning how to find menus in this window.",
            "Could you explain how to list files in a workspace?",
        ))

    def test_rejects_non_text_controls_long_text_and_slash_commands(self):
        self.assert_routes(None, (
            None, [], " ", "/route show system status", "!local list files",
            "Find text 'hidden\nmessage' on screen.", "Check system status\x7f",
            "Check system status" + " " * 220,
        ))

    def test_documented_h20_pair_preserves_request_and_suppresses_mention(self):
        request = "Coba sebutkan file apa saja yang ada di ruang kerja proyek."
        mention = "We talked about perintah lihat daftar file dalam kelas."
        self.assertEqual(route_candidate(request), "local_read")
        self.assertEqual(route_candidate(mention), "local_read")
        self.assert_routes("local_read", (request,))
        self.assert_routes(None, (mention,))

    def test_positive_shadow_result_has_no_effect_on_runtime(self):
        with (
            patch("builtins.input") as terminal,
            patch("satou.providers.ollama.Ollama.chat") as model,
            patch("satou.tools.registry.SafeToolRegistry.execute") as execute,
            patch("satou.tools.unified_screen_search.unified_screen_search") as screen,
        ):
            self.assert_routes("local_read", ("Read notes.txt.",))
            self.assert_routes("screen", ("Find the Save button in this window.",))
        terminal.assert_not_called()
        model.assert_not_called()
        execute.assert_not_called()
        screen.assert_not_called()


if __name__ == "__main__":
    unittest.main()
