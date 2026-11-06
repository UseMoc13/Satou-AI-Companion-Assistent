"""Voice correctness regressions: deterministic arithmetic and response limits."""
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.tools.arithmetic import arithmetic_reply, parse_number
from satou.core.assistant import Assistant
from satou.providers.ollama import Ollama
from satou.providers.ollama_stream import StreamProviderError
import json


class Response:
    def __init__(self, events):
        self.events = [json.dumps(e).encode("utf-8") + b"\n" for e in events]
    def __enter__(self):
        return self
    def __exit__(self, *_):
        return False
    def __iter__(self):
        return iter(self.events)


def event(chunk="", done=False, **extras):
    return {"message": {"content": chunk}, "done": done, **extras}


class ArithmeticTests(unittest.TestCase):
    def test_number_words(self):
        for raw, expected in [
            ("satu", 1), ("dua puluh", 20), ("dua puluh satu", 21),
            ("sebelas", 11), ("dua belas", 12), ("seratus", 100),
            ("dua ratus lima puluh", 250), ("999", 999)
        ]:
            with self.subTest(raw=raw):
                self.assertEqual(parse_number(raw), expected)

    def test_voice_addition(self):
        self.assertEqual(arithmetic_reply("Berapa satu ditambah dua puluh?"), "1 + 20 = 21.")
        self.assertEqual(arithmetic_reply("Berapa 1 ditambah 20?"), "1 + 20 = 21.")

    def test_spoken_trailing_berapa_and_pause(self):
        self.assertEqual(arithmetic_reply("Satu, tambah dua berapa?"), "1 + 2 = 3.")
        self.assertEqual(arithmetic_reply("Satu tambah dua berapa?"), "1 + 2 = 3.")
        self.assertEqual(arithmetic_reply("Satu ditambah dua berapa?"), "1 + 2 = 3.")
        self.assertEqual(arithmetic_reply("Dua puluh tambah satu berapa?"), "20 + 1 = 21.")

    def test_spoken_question_does_not_guess_ambiguous_text(self):
        self.assertIsNone(arithmetic_reply("Satu tambah dua berapa panjangnya?"))
        self.assertIsNone(arithmetic_reply("Satu tambah dua bahasa Inggris"))
        self.assertIsNone(arithmetic_reply("Satu tambah dua berapa kali lagi?"))

    def test_other_operations(self):
        self.assertEqual(arithmetic_reply("Berapa 7 kali 6?"), "7 * 6 = 42.")
        self.assertEqual(arithmetic_reply("10 dikurangi tiga"), "10 - 3 = 7.")

    def test_nonmatching_is_not_executed(self):
        for text in ("Halo", "Satu ditambah banyak", "Jelaskan metode penjumlahan",
                     "Berapa jam sekarang?", "1 + 20", "siapa dua puluh?"):
            self.assertIsNone(arithmetic_reply(text))

    def test_assistant_bypasses_ollama(self):
        ai = Assistant.__new__(Assistant)
        ai.settings = SimpleNamespace(enable_cloud=False, conversation_log=False)
        ai.memory = Mock()
        ai.local = Mock()
        ai.history = []
        response, backend = ai.reply("Berapa satu ditambah dua puluh?")
        self.assertEqual((response, backend), ("1 + 20 = 21.", "arithmetic"))
        ai.local.chat.assert_not_called()
        ai.memory.search.assert_not_called()

    def test_stream_arithmetic_bypasses_ollama(self):
        ai = Assistant.__new__(Assistant)
        ai.settings = SimpleNamespace(enable_cloud=False, conversation_log=False)
        ai.memory = Mock()
        ai.local = Mock()
        ai.history = []
        tokens = list(ai.reply_stream("Berapa satu ditambah dua puluh?", threading.Event()))
        self.assertEqual(tokens, ["1 + 20 = 21."])
        ai.local.chat_stream.assert_not_called()
        self.assertEqual(ai.history[-1]["content"], "1 + 20 = 21.")


class StreamLengthTests(unittest.TestCase):
    def test_length_truncation_is_error(self):
        client = Ollama("http://127.0.0.1:11434")
        responses = Response([
            event("Satu dua."),
            event("", True, done_reason="length", eval_count=128)
        ])
        with patch("satou.providers.ollama_stream.urlopen", return_value=responses):
            with self.assertRaisesRegex(StreamProviderError, "batas token"):
                list(client.chat_stream("qwen3.5:2b", []))


if __name__ == "__main__":
    unittest.main()
