"""CTR-02A command envelope contract tests."""
import unittest

from satou.tools.capri_command_envelope_ctr02 import (
    CommandEnvelope,
    gesture_command_envelope,
    parse_command_envelope,
)


class CapriCommandEnvelopeCtr02Tests(unittest.TestCase):
    def test_prefix_variants_are_case_insensitive(self):
        for text in (
            "Capri, ambil screenshot",
            "CAPRI ambil screenshot",
            "Hey Capri, ambil screenshot",
            "hey capri ambil screenshot",
        ):
            with self.subTest(text=text):
                result = parse_command_envelope(text, source="text")
                self.assertIsInstance(result, CommandEnvelope)
                self.assertEqual(result.command_text, "ambil screenshot")

    def test_voice_text_and_dock_share_the_same_body(self):
        text = "Capri, kecilkan volume sedikit."
        results = [
            parse_command_envelope(text, source=source)
            for source in ("voice", "text", "dock")
        ]
        self.assertEqual({item.command_text for item in results}, {"kecilkan volume sedikit."})
        self.assertEqual([item.source for item in results], ["voice", "text", "dock"])

    def test_non_prefixed_chat_is_not_a_command(self):
        for text in ("ambil screenshot", "Hai Capri", "Capri", "", "   "):
            with self.subTest(text=text):
                self.assertIsNone(parse_command_envelope(text, source="text"))

    def test_negation_is_preserved_for_downstream_guard(self):
        result = parse_command_envelope("Capri, jangan ambil screenshot", source="voice")
        self.assertEqual(result.command_text, "jangan ambil screenshot")

    def test_unicode_and_whitespace_are_normalized(self):
        result = parse_command_envelope("Capri,   kecilkan   volume   sedikit", source="dock")
        self.assertEqual(result.command_text, "kecilkan volume sedikit")
        composed = parse_command_envelope("Capri, atur cafe\u0301", source="text")
        self.assertEqual(composed.command_text, "atur café")

    def test_control_characters_and_oversized_text_are_rejected(self):
        self.assertIsNone(parse_command_envelope("Capri, buka\nNotepad", source="text"))
        self.assertIsNone(parse_command_envelope("Capri, " + "x" * 700, source="text"))

    def test_invalid_source_and_request_id_fail_closed(self):
        with self.assertRaises(ValueError):
            parse_command_envelope("Capri, buka Notepad", source="assistant")
        with self.assertRaises(ValueError):
            parse_command_envelope("Capri, buka Notepad", source=[])
        with self.assertRaises(ValueError):
            parse_command_envelope("Capri, buka Notepad", source="text", request_id="bad id")

    def test_gesture_envelope_never_contains_free_form_text(self):
        result = gesture_command_envelope("open_palm", request_id="gesture-001")
        self.assertEqual(result.source, "gesture")
        self.assertIsNone(result.command_text)
        self.assertEqual(result.gesture_id, "open_palm")
        self.assertIsNone(gesture_command_envelope("open palm"))
        self.assertIsNone(gesture_command_envelope("open_palm;shutdown"))

    def test_gesture_identifier_is_not_a_permission_token(self):
        result = gesture_command_envelope("capri.toggle_avatar")
        self.assertEqual(result.gesture_id, "capri.toggle_avatar")


if __name__ == "__main__":
    unittest.main()
