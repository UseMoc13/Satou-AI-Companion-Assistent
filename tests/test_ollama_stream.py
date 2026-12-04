"""Ollama NDJSON and Assistant history safety tests, without network/AI."""
import json
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.providers.ollama import Ollama
from satou.providers.ollama_stream import StreamProviderError
from satou.core.assistant import Assistant


class Response:
    def __init__(self, events):
        self.events = [json.dumps(e).encode("utf-8") + b"\n" for e in events]
        self.closed = False

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.closed = True

    def __iter__(self):
        return iter(self.events)


def event(chunk="", done=False, **extras):
    return {"message": {"content": chunk}, "done": done, **extras}


def assistant():
    ai = Assistant.__new__(Assistant)
    ai.settings = SimpleNamespace(
        enable_cloud=False, conversation_log=False, name="Satou",
        chat_model="qwen3.5:2b", fast_model="qwen3.5:0.8b",
        num_ctx=4096, max_tokens=128, keep_alive="30m", profile=False,
    )
    ai.local = Mock()
    ai.memory = Mock()
    ai.memory.search.return_value = []
    ai.memory.relevant_facts.return_value = []  # SQLite retrieval returns a list
    ai.history = []
    return ai


class StreamTests(unittest.TestCase):
    def test_ndjson_tokens_and_final_stats(self):
        client = Ollama("http://127.0.0.1:11434")
        response = Response([event("Halo "), event("Satou"), event("", True, eval_count=2)])
        with patch("satou.providers.ollama_stream.urlopen", return_value=response):
            tokens = list(client.chat_stream("qwen3.5:2b", [{"role": "user", "content": "halo"}]))
        self.assertEqual(tokens, ["Halo ", "Satou"])
        self.assertEqual(client.last_stats["eval_count"], 2)
        self.assertTrue(response.closed)

    def test_no_done_is_error(self):
        client = Ollama("http://127.0.0.1:11434")
        response = Response([event("Halo")])
        with patch("satou.providers.ollama_stream.urlopen", return_value=response):
            with self.assertRaises(StreamProviderError):
                list(client.chat_stream("qwen3.5:2b", []))
        self.assertTrue(response.closed)

    def test_assistant_commits_only_after_done(self):
        ai = assistant()
        ai.local.chat_stream.return_value = iter(["Halo ", "semuanya."])
        result = list(ai.reply_stream("Perkenalkan dirimu"))
        self.assertEqual(result, ["Halo ", "semuanya."])
        self.assertEqual(ai.history[-1]["content"], "Halo semuanya.")

    def test_cancelled_mid_stream_not_saved(self):
        ai = assistant()
        cancelled = threading.Event()
        def fake_stream(*_args, **_kwargs):
            yield "Halo. "
            cancelled.set()
            yield "yang kedua"
        ai.local.chat_stream.side_effect = fake_stream
        self.assertEqual(list(ai.reply_stream("Perkenalkan dirimu", cancelled)), ["Halo. "])
        self.assertEqual(ai.history, [])
        ai.memory.log.assert_not_called()

    def test_exception_does_not_commit_partial_answer(self):
        ai = assistant()
        def broken():
            yield "Halo. "
            raise ConnectionError("broken connection")
        ai.local.chat_stream.return_value = broken()
        with self.assertRaises(ConnectionError):
            list(ai.reply_stream("Perkenalkan dirimu"))
        self.assertEqual(ai.history, [])


if __name__ == "__main__":
    unittest.main()
