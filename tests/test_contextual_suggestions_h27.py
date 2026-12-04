"""Suggestion guidance reaches both local reply paths without replacing context."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

from satou.evaluation.natural_dialogue import create_synthetic_assistant


class ContextualSuggestionTests(unittest.TestCase):
    def test_text_and_stream_keep_the_follow_up_topic_and_concrete_suggestion_guidance(self):
        history = [
            {"role": "user", "content": "Aku cari ide kegiatan akhir pekan."},
            {"role": "assistant", "content": "Ada pilihan di rumah atau di luar."},
        ]
        question = "Kalau kegiatan di luar ruangan?"
        for stream in (False, True):
            with self.subTest(stream=stream), TemporaryDirectory() as folder:
                assistant = create_synthetic_assistant(
                    Path(folder), url="http://127.0.0.1:11434",
                    model="mock:latest", character_id="capri",
                )
                assistant.history = [dict(turn) for turn in history]
                assistant.local = Mock()
                assistant.local.chat.return_value = "Coba jalan di taman atau piknik singkat."
                assistant.local.chat_stream.return_value = iter(["Coba jalan di taman."])
                if stream:
                    list(assistant.reply_stream(question))
                    request = assistant.local.chat_stream.call_args
                else:
                    assistant.reply(question)
                    request = assistant.local.chat.call_args

                messages = request.args[1]
                self.assertIn("berikan langsung pilihan konkret", messages[0]["content"])
                self.assertIn("jawab dalam kategori itu", messages[0]["content"])
                self.assertIn("variasikan opsi lainnya", messages[0]["content"])
                self.assertEqual(messages[-3:], history + [{"role": "user", "content": question}])


if __name__ == "__main__":
    unittest.main()
