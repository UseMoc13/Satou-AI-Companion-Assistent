"""H16: conservative source grounding of model-selected read-only paths.

Synthetic request labels only. These examples do NOT prove real user
intent or authenticate voice identity. All checks pure and read-only.
"""
from __future__ import annotations

import unittest
from satou.tools.file_provenance_s16 import (
    check_explicit_read_path, allow_file_proposal,
)


class H16FilePathGroundingTests(unittest.TestCase):
    def test_direct_positive_requests_are_supported(self):
        cases = (
            ("Baca file notes.txt", "notes.txt"),
            ("Tampilkan isi file notes.txt", "notes.txt"),
            ("Tolong baca file notes.txt.", "notes.txt"),
            ("Periksa isi file docs/spec.md", "docs/spec.md"),
            ("Lihat isi berkas notes.txt", "notes.txt"),
            ("Read file README.md", "README.md"),
            ("Show contents of report.csv", "report.csv"),
            ("Tolong bacakan file catatan.txt", "catatan.txt"),
            ("Aku ingin membaca file \"my report.txt\"", "my report.txt"),
            ("Cek isi file src/main.py", "src/main.py"),
            ("Tampilkan isi file `notes.txt`", "notes.txt"),
            ("Tampilkan isi file NOTES.TXT.", "notes.txt"),
        )
        for request, path in cases:
            with self.subTest(request=request):
                result = check_explicit_read_path(request, path)
                self.assertTrue(result.accepted, result.reason)

    def test_unsupported_or_inferred_path_is_rejected(self):
        samples = (
            ("Tampilkan isi file report.txt", "secret.txt"),
            ("Baca file notes.txt", "notes.txt.bak"),
            ("Baca file other-notes.txt", "notes.txt"),
            ("Baca file test-notes.txt", "notes.txt"),
            ("Baca file folder/notes.txt", "notes.txt"),
            ("Baca file notes.txt.bak", "notes.txt"),
            ("Baca file notes.txt", "note.txt"),
        )
        for message, path in samples:
            with self.subTest(message=message, path=path):
                self.assertFalse(check_explicit_read_path(message, path).accepted)

    def test_reported_or_metalinguistic_mentions_are_not_requests(self):
        for message in (
            "Cek file notes.txt adalah contoh",
            "Temanku berkata baca file notes.txt",
            "Baca file notes.txt bukan permintaanku.",
            "Jangan baca file notes.txt.",
            "Baca file notes.txt hanyalah contoh kalimat",
            "Ini judul: baca file notes.txt",
            "Do not read file notes.txt",
            "A quoted request says read file notes.txt",
        ):
            with self.subTest(message=message):
                result = check_explicit_read_path(message, "notes.txt")
                self.assertFalse(result.accepted)
                self.assertEqual(result.reason, "mentioned_negated_or_example")

    def test_missing_explicit_read_verb_fails_closed(self):
        for message in (
            "Di mana file notes.txt?",
            "Apa itu notes.txt?",
            "Tolong cek status komputer notes.txt",
            "Lihat daftar file notes.txt",
            "File notes.txt milikku",
        ):
            with self.subTest(message=message):
                self.assertEqual(
                    check_explicit_read_path(message, "notes.txt").reason,
                    "no_explicit_content_read",
                )

    def test_path_must_be_relative_and_contain_no_controls(self):
        for path in (
            "../private.txt", "docs/../private.txt",
            "C:\\private.txt", "/etc/passwd", "\\\\server\\share\\private.txt",
            "", " ", " notes.txt", "notes.txt ", "file\n.txt",
            "notes\x00.txt", "notes`file.txt",
        ):
            with self.subTest(path=path):
                self.assertFalse(check_explicit_read_path(
                    f"Baca isi file {path}", path
                ).accepted)

    def test_control_characters_in_request_rejected(self):
        for request in (
            "Baca file notes.txt\n/quit",
            "Baca file notes.txt\r",
            "Baca file notes.txt\x00",
        ):
            with self.subTest(request=request):
                self.assertEqual(
                    check_explicit_read_path(request, "notes.txt").reason,
                    "control_character",
                )

    def test_non_string_arguments_never_accepted(self):
        for request, path in (
            (None, "notes.txt"), (True, "notes.txt"),
            ("Baca notes.txt", None), ("Baca notes.txt", 123),
            ("", "notes.txt"),
        ):
            with self.subTest(request=request, path=path):
                self.assertFalse(check_explicit_read_path(request, path).accepted)

    def test_file_names_with_spaces_and_nested_directories(self):
        for path in ("my report.txt", "src/components/ui.py",
                     "docs/My Project/notes.md"):
            with self.subTest(path=path):
                self.assertTrue(check_explicit_read_path(
                    f"Tampilkan isi file \"{path}\"", path
                ).accepted)

    def test_non_file_readonly_tools_pass_through_without_guessing(self):
        for name in ("system_status", "workspace_files"):
            result = allow_file_proposal(
                "Halo Satou", name, {},
            )
            self.assertTrue(result.accepted)
            self.assertEqual(result.reason, "not_a_file_content_read")

    def test_invalid_file_argument_shapes_are_rejected(self):
        for args in (None, {}, {"path": "notes.txt", "extra": 1},
                     {"path": 1}, {"path": ""}):
            with self.subTest(args=args):
                self.assertFalse(
                    allow_file_proposal("Baca file notes.txt",
                                        "read_workspace_file", args).accepted)

    def test_source_must_precede_filename_to_be_considered_a_request(self):
        self.assertFalse(check_explicit_read_path(
            "notes.txt — baca saja itu istilah di kelas.", "notes.txt"
        ).accepted)
        self.assertTrue(check_explicit_read_path(
            "Tolong baca notes.txt sekarang.", "notes.txt"
        ).accepted)

    def test_path_with_lookalike_longer_suffix_does_not_match(self):
        self.assertFalse(check_explicit_read_path(
            "Baca report.csv.bak", "report.csv"
        ).accepted)
        self.assertFalse(check_explicit_read_path(
            "Baca abc-notes.txt", "notes.txt"
        ).accepted)


if __name__ == "__main__":
    unittest.main()
