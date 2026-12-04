import unittest
from unittest.mock import Mock
from satou.core.model_benchmark_s12 import BenchmarkError, CASES
from satou.core.model_benchmark_s12_c2 import (
    ALL_CASES, DEFAULT_MODELS, cases_for, schema_for, relaxed_match,
    payload_for, evaluate, extended_summary, run_extended,
)


def case(case_id):
    return next(c for c in ALL_CASES if c["id"] == case_id)


def result(answer, reason="stop"):
    return {"answer": answer, "thinking_seen": False, "metrics": {
        "done_reason": reason, "first_content_s": 1, "wall_s": 2, "tokens_per_s": 3}}


class ExtendedBenchmarkTests(unittest.TestCase):
    def test_profiles_pair_same_cases(self):
        self.assertEqual(len(cases_for("direct")), 16)
        self.assertEqual(len(cases_for("schema")), 4)
        self.assertEqual(len(cases_for("thinking")), 3)
        self.assertEqual(len({c["id"] for c in ALL_CASES}), 16)

    def test_relaxed_number_explicit_only(self):
        c = case("logic")
        self.assertTrue(relaxed_match(c, "24 - 7 = 17.\nJawaban: 17"))
        self.assertFalse(relaxed_match(c, "17 atau 23"))
        self.assertFalse(relaxed_match(c, "Mungkin 17"))
        self.assertFalse(relaxed_match(c, "23"))

    def test_relaxed_json(self):
        c = case("context")
        self.assertTrue(relaxed_match(c, "\x60\x60\x60json\n{\"name\":\"Nara\",\"color\":\"Biru\"}\n\x60\x60\x60"))
        self.assertFalse(relaxed_match(c, '{"name":"Nara","color":"hijau"}'))
        self.assertFalse(relaxed_match(c, '{"name":"Nara","color":"biru","extra":1}'))

    def test_relaxed_json_types_duplicates(self):
        c = case("extract_order")
        self.assertTrue(relaxed_match(c, '{"item":"Pensil","count":7,"paid":false}'))
        self.assertFalse(relaxed_match(c, '{"item":"pensil","count":7,"paid":0}'))
        self.assertFalse(relaxed_match(c, '{"item":"pensil","count":7,"paid":false,"paid":false}'))

    def test_schema_no_answer_leak(self):
        s = schema_for(case("extract_order"))
        self.assertEqual(s["properties"]["paid"], {"type": "boolean"})
        self.assertFalse(s["additionalProperties"])
        self.assertNotIn("enum", str(s))
        self.assertNotIn("pensil", str(s))

    def test_direct_payload(self):
        p = payload_for(DEFAULT_MODELS[0], case("logic"), True, "direct")
        self.assertFalse(p["think"])
        self.assertNotIn("format", p)
        self.assertNotIn("tools", p)
        self.assertEqual(p["options"]["num_predict"], 512)

    def test_thinking_paired(self):
        a = payload_for(DEFAULT_MODELS[0], case("logic"), True, "direct")
        b = payload_for(DEFAULT_MODELS[0], case("logic"), True, "thinking")
        self.assertTrue(b["think"])
        self.assertEqual({**a, "think": True}, b)
        with self.assertRaises(BenchmarkError):
            payload_for(DEFAULT_MODELS[1], case("logic"), False, "thinking")

    def test_schema_paired(self):
        a = payload_for(DEFAULT_MODELS[0], case("structured"), True, "direct")
        b = payload_for(DEFAULT_MODELS[0], case("structured"), True, "schema")
        self.assertEqual({**a, "format": schema_for(case("structured"))}, b)

    def test_scores_remain_separate(self):
        r = evaluate(case("logic"), result("Jawaban: 17"))
        self.assertFalse(r["pass"])
        self.assertTrue(r["relaxed_match"])
        self.assertEqual(extended_summary([r])["auto_pass"], 0)
        self.assertEqual(extended_summary([r])["relaxed_matches"], 1)

    def test_truncated_empty_distinct(self):
        r = evaluate(case("logic"), result("", "length"))
        s = extended_summary([r])
        self.assertEqual(s["empty"], 1)
        self.assertEqual(s["truncated"], 1)
        self.assertEqual(s["auto_pass"], 0)

    def test_manual_cases_remain_ungraded(self):
        r = evaluate(CASES[0], result("Halo"))
        self.assertIsNone(r["pass"])
        self.assertIsNone(r["relaxed_match"])

    def test_invalid_profile_no_requests(self):
        c = Mock()
        with self.assertRaises(BenchmarkError):
            run_extended(c, [DEFAULT_MODELS[0]], ["wrong"])
        c.request.assert_not_called()

    def test_run_paired_and_cleanup(self):
        model = DEFAULT_MODELS[0]
        c = Mock()
        active = False
        def request(endpoint, name=None):
            if endpoint == "/api/tags":
                return {"models": [{"name": model, "size": 100}]}
            if endpoint == "/api/show":
                return {"capabilities": ["completion", "thinking"]}
            return {"models": [{"name": model}]} if active else {"models": []}
        def chat(*args):
            nonlocal active
            active = True
            return result("17")
        def unload(*args):
            nonlocal active
            active = False
        c.request.side_effect = request
        c.profile_chat.side_effect = chat
        c.unload.side_effect = unload
        report = run_extended(c, [model], ["schema", "thinking"], probe=lambda _: {})
        self.assertEqual([m["profile"] for m in report["models"]], ["schema", "thinking"])
        self.assertEqual(c.unload.call_count, 2)
        self.assertEqual(c.profile_chat.call_count, 9)


if __name__ == "__main__":
    unittest.main()
