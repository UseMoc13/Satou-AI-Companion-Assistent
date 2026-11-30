"""Synthetic-only H40 reliability regressions; no real provider calls."""
import io
import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from satou.providers.ciae_model_benchmark_h40 import (
    evaluate, groq_access_probe, _telemetry,
)
from satou.providers.ciae_native_proposal_h40 import fixture_payload, GROQ_MODEL, parse_reply
from satou.tools.agent_desktop_suite_catalog_h36 import request
from satou.tools.ciae_intent_gate_h40 import bind
from satou.providers.ciae_embedding_benchmark_h40 import _fuse, _metrics
from satou.tools.ciae_application_preview_h41 import BrowserPlan, preview_browser, url_for


class Response(io.BytesIO):
    status = 200


class ReliabilityTests(unittest.TestCase):
    def test_profiles_baseline_unchanged(self):
        baseline, _ = fixture_payload("D01", "ollama", fuzzy=False)
        self.assertNotIn("think", baseline)
        self.assertEqual(baseline["options"]["num_predict"], 256)
        for profile, budget in (("no-think-128",128),("no-think-256",256),("no-think-512",512)):
            payload, _ = fixture_payload("D01", "ollama", profile=profile)
            self.assertIs(payload["think"],False)
            self.assertEqual(payload["options"]["num_predict"],budget)
        payload, _ = fixture_payload("D01", "ollama", profile="default-512")
        self.assertNotIn("think",payload)
        self.assertEqual(payload["options"]["num_predict"],512)
        with self.assertRaises(ValueError):
            fixture_payload("D01","groq",profile="no-think-128")

    def test_length_still_rejected_and_metrics_redacted(self):
        raw = json.dumps({"done":True,"done_reason":"length","eval_count":256,
                          "prompt_eval_count":500,"eval_duration":123,
                          "message":{"role":"assistant","thinking":"private thought"}})
        self.assertEqual(_telemetry(raw,"ollama"),{"completion_reason":"length",
                        "output_tokens":256,"prompt_tokens":500,"generation_ns":123})
        with self.assertRaisesRegex(ValueError,"incomplete_reply"):
            parse_reply(raw,"ollama",())

    def test_unknown_metadata_is_not_reflected(self):
        self.assertEqual(_telemetry(json.dumps({"done_reason":"private","eval_count":"private",
                         "prompt_eval_count":True}),"ollama"),{"completion_reason":"other"})

    def test_incomplete_case_retains_telemetry(self):
        def send(req,timeout):
            payload=json.loads(req.data)
            self.assertIs(payload["think"],False)
            return Response(json.dumps({"done":True,"done_reason":"length",
                "eval_count":128,"message":{"role":"assistant","content":"private"}}).encode())
        report=evaluate("ollama",opt_in=True,profile="no-think-128",limit=1,
                        dataset="evaluation",fuzzy=False,transport=send)
        self.assertEqual(report["completion_reason_counts"],{"length":1})
        self.assertEqual(report["results"][0]["output_tokens"],128)
        self.assertEqual(report["results"][0]["status"],"incomplete_reply")
        self.assertEqual(report["matches"],0)
        self.assertEqual(report["execution_count"],0)
        self.assertNotIn("private",json.dumps(report))
        self.assertGreaterEqual(report["p95_ms"],0)

    def test_access_probe_requires_opt_in(self):
        with self.assertRaises(PermissionError):
            groq_access_probe(transport=lambda *a,**k:self.fail("network"))

    def test_access_probe_fixed_get_and_model_listing(self):
        calls=[]
        def send(req,timeout):
            calls.append(req.full_url)
            self.assertEqual(req.get_method(),"GET")
            self.assertIsNone(req.data)
            return Response(json.dumps({"data":[{"id":GROQ_MODEL},{"id":"private"}]}).encode())
        with patch.dict("os.environ",{"GROQ_API_KEY":"gsk_fixture_not_a_real_key"}):
            out=groq_access_probe(opt_in=True,transport=send)
        self.assertEqual(out,{"status":"ok","model_listed":True})
        self.assertEqual(calls,["https://api.groq.com/openai/v1/models"])

    def test_access_probe_403_stops_without_reflecting_body(self):
        calls=[]
        def send(req,timeout):
            calls.append(req.full_url)
            raise HTTPError(req.full_url,403,"private",None,None)
        with patch.dict("os.environ",{"GROQ_API_KEY":"gsk_fixture_not_a_real_key"}):
            out=groq_access_probe(opt_in=True,transport=send)
        self.assertEqual(out,{"status":"provider_http_403","model_listed":None})
        self.assertEqual(len(calls),1)

    def test_explicit_variants_independently_bind(self):
        action=request("agent_desktop_launch","calculator")
        for text in ("Jalankan aplikasi kalkulator", "Bukain calkulator dong",
                     "Tolong bukakan kalkulator ya!"):
            with self.subTest(text=text):
                self.assertEqual(bind(text,action).status,"bound_candidate")
                self.assertEqual(bind(text,request("agent_desktop_launch","notepad")).status,
                                 "proposal_mismatch")

    def test_rank_fusion_deterministic(self):
        self.assertEqual(_fuse(["b","a"],["c","a"]),["a","b","c"])
        self.assertEqual(_metrics([{"rank":1},{"rank":0},{"rank":2}],"rank"),
                         {"top1":1,"recall_at_6":2,"mrr_at_6":0.5})

    def test_explicit_browser_search_is_one_plan(self):
        text="Buka Firefox, cari musik instrumental di YouTube"
        plan=preview_browser(text)
        self.assertEqual(plan,BrowserPlan("firefox","youtube","musik instrumental"))
        self.assertEqual(url_for(plan),"https://www.youtube.com/results?search_query=musik+instrumental")
        self.assertIsNone(preview_browser("Buka Firefox, cari musik di YouTube lalu tutup Paint"))
        self.assertIsNone(preview_browser("Jangan buka Firefox, cari musik di YouTube"))

    def test_no_binding_for_desire_conditions_or_extra_actions(self):
        action=request("agent_desktop_launch","calculator")
        for text in ("Aku mau pakai kalkulator","Jangan bukain kalkulator",
                     "Bukain kalkulator jika siap","Bukain kalkulator dan Paint",
                     "Bukain kalkulator?","Bukain kalkulator.exe",
                     "Bukain kalkulator lalu buka Paint"):
            with self.subTest(text=text):
                self.assertNotEqual(bind(text,action).status,"bound_candidate")


if __name__ == "__main__":
    unittest.main()
