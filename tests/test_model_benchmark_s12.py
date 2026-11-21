import io
import json
import unittest
from unittest.mock import Mock, patch

from satou.core.model_benchmark_s12 import (
    CASES, CANDIDATES, BenchmarkError, BenchmarkClient, grade, messages_for,
    metrics, consume_stream, preflight, run_benchmark, summary,
)


def stream(*events):
    return io.BytesIO(b"".join(json.dumps(item).encode() + b"\n" for item in events))


def fake_client(model=CANDIDATES[0]):
    c = Mock()
    state = {"resident": False}
    def request(endpoint, name=None):
        if endpoint == "/api/ps":
            return {"models": [{"name": model}]} if state["resident"] else {"models": []}
        if endpoint == "/api/tags":
            return {"models": [{"name": model, "size": 100}]}
        if endpoint == "/api/show":
            return {"capabilities": ["completion", "thinking"]}
        raise AssertionError(endpoint)
    c.request.side_effect = request
    def chat(*args):
        state["resident"] = True
        return {"answer": "17", "thinking_seen": False,
                "metrics": {"first_content_s": 1, "wall_s": 2, "tokens_per_s": 10}}
    c.chat_case.side_effect = chat
    c.unload.side_effect = lambda *_: state.update(resident=False)
    return c


class ModelBenchmarkTests(unittest.TestCase):
    def test_exact(self):
        case = next(c for c in CASES if c["id"] == "logic")
        self.assertTrue(grade(case, "17\n"))
        self.assertFalse(grade(case, "17 pensil"))

    def test_json_type_and_duplicates(self):
        case = next(c for c in CASES if c["id"] == "structured")
        self.assertTrue(grade(case, '{"name":"Mira","count":3}'))
        for value in ('{"name":"Mira","count":3.0}', '{"name":"Mira","count":"3"}',
                      '{"name":"Mira","count":3,"count":3}', '{"name":"Mira","count":3,"x":0}',
                      '```json\n{"name":"Mira","count":3}\n```'):
            self.assertFalse(grade(case, value))

    def test_manual_not_automatic(self):
        self.assertIsNone(grade(CASES[0], "Halo"))

    def test_fixed_context(self):
        context = next(c for c in CASES if c["id"] == "context")
        self.assertEqual(len(messages_for(context)), 6)
        self.assertEqual(len(messages_for(CASES[0])), 2)

    def test_metrics_unknown_distinct(self):
        m = metrics({"eval_count": 20, "eval_duration": 2000000000}, 3, 1)
        self.assertEqual(m["tokens_per_s"], 10)
        self.assertIsNone(m["load_s"])

    def test_stream_content_and_thinking(self):
        result = consume_stream(stream({"message": {"thinking": "hidden"}},
            {"message": {"content": "Halo"}}, {"done": True, "eval_count": 1}), 0, clock=lambda: 1)
        self.assertEqual(result["answer"], "Halo")
        self.assertTrue(result["thinking_seen"])
        self.assertEqual(result["metrics"]["first_content_s"], 1)

    def test_stream_incomplete(self):
        with self.assertRaises(BenchmarkError):
            consume_stream(stream({"message": {"content": "x"}}), 0, clock=lambda: 1)

    def test_stream_reject_tools(self):
        with self.assertRaises(BenchmarkError):
            consume_stream(stream({"message": {"tool_calls": [{"x": 1}]}, "done": True}), 0, clock=lambda: 1)

    def test_stream_deadline(self):
        with self.assertRaises(BenchmarkError):
            consume_stream(stream({"done": True}), 0, clock=lambda: 181)

    def test_preflight_reject_unknown(self):
        c = fake_client()
        with self.assertRaises(BenchmarkError):
            preflight(c, ["remote:cloud"])
        c.request.assert_not_called()

    def test_preflight_reject_resident(self):
        c = Mock()
        c.request.return_value = {"models": [{"name": "other"}]}
        with self.assertRaises(BenchmarkError):
            preflight(c, [CANDIDATES[0]])

    def test_preflight_reject_remote_metadata(self):
        c = fake_client()
        c.request.side_effect = [{"models": []}, {"models": [{"name": CANDIDATES[0], "size": 100}]},
                                 {"capabilities": ["completion"], "remote_host": "example"}]
        with self.assertRaises(BenchmarkError):
            preflight(c, [CANDIDATES[0]])

    def test_preflight_valid(self):
        self.assertTrue(preflight(fake_client(), [CANDIDATES[0]])[0]["thinking_capable"])

    def test_run_and_unload(self):
        c = fake_client()
        report = run_benchmark(c, [CANDIDATES[0]], probe=lambda _: {})
        self.assertEqual(c.chat_case.call_count, 1 + len(CASES))
        c.unload.assert_called_once_with(CANDIDATES[0])
        self.assertEqual(report["models"][0]["summary"]["auto_total"], 4)
        self.assertEqual(report["models"][0]["summary"]["manual_total"], 4)
        self.assertEqual(report["models"][0]["baseline_resources"], {})

    def test_unconfirmed_warm_residency_stops(self):
        c = fake_client()
        c.chat_case.side_effect = None
        c.chat_case.return_value = {"answer": "siap", "metrics": {}}
        with self.assertRaisesRegex(BenchmarkError, "unexpected_warm_residency"):
            run_benchmark(c, [CANDIDATES[0]], probe=lambda _: {})
        c.unload.assert_called_once_with(CANDIDATES[0])

    def test_cleanup_on_inference_failure(self):
        c = fake_client()
        c.chat_case.side_effect = BenchmarkError("failed")
        with self.assertRaises(BenchmarkError):
            run_benchmark(c, [CANDIDATES[0]], probe=lambda _: {})
        c.unload.assert_called_once_with(CANDIDATES[0])

    def test_invalid_repeat(self):
        c = fake_client()
        with self.assertRaises(BenchmarkError):
            run_benchmark(c, [CANDIDATES[0]], 3)
        c.request.assert_not_called()

    def test_payload_no_tools_think_false(self):
        c = BenchmarkClient("http://127.0.0.1:11434")
        context = Mock()
        context.__enter__ = Mock(return_value=stream({"message": {"content": "ok"}, "done": True}))
        context.__exit__ = Mock(return_value=False)
        with patch.object(c.opener, "open", return_value=context) as call:
            c.chat_case(CANDIDATES[0], CASES[0], True)
        req = call.call_args.args[0]
        body = json.loads(req.data)
        self.assertFalse(body["think"])
        self.assertNotIn("tools", body)
        self.assertEqual(body["options"]["num_ctx"], 4096)
        self.assertEqual(req.full_url, "http://127.0.0.1:11434/api/chat")


if __name__ == "__main__":
    unittest.main()
