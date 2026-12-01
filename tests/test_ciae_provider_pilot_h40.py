"""Offline regressions for the balanced synthetic provider pilot."""
import json
import unittest
from urllib.error import HTTPError
from unittest.mock import patch

from satou.providers.ciae_model_benchmark_h40 import _sample, _safe_error, evaluate
from satou.providers.ciae_native_proposal_h40 import EVAL_CASES, fixture_payload
from satou.tools.ciae_tool_catalog_h40 import shortlist


class PilotTests(unittest.TestCase):
    def test_balanced_sample_includes_each_eligible_category(self):
        chosen=_sample(list(EVAL_CASES),12,"balanced")
        self.assertEqual(len(chosen),12)
        self.assertEqual(len({c.case_id for c in chosen}),12)
        counts={c.category:sum(x.category==c.category for x in chosen) for c in chosen}
        self.assertEqual(counts,{"simple":2,"paraphrase":2,"typo":2,"complex":2,
                                 "ambiguous":2,"negative":2})
        self.assertEqual(chosen,_sample(list(EVAL_CASES),12,"balanced"))

    def test_lexical_option_is_explicit(self):
        body,allowed=fixture_payload("D01","groq",fuzzy=False)
        self.assertEqual(allowed,tuple(name for name,_ in shortlist(
            "Buka kalkulator",k=6,fuzzy=False,include_limited=True)))
        self.assertEqual(tuple(t["function"]["name"] for t in body["tools"]),allowed)

    def test_quota_stops_without_retry(self):
        calls=[]
        def blocked(req,timeout):
            calls.append(req.full_url)
            raise HTTPError(req.full_url,429,"private error body",None,None)
        with patch.dict("os.environ",{"GROQ_API_KEY":"gsk_fixture_not_a_real_key"}):
            report=evaluate("groq",opt_in=True,dataset="evaluation",sampling="balanced",
                            limit=12,fuzzy=False,stop_on_block=True,transport=blocked)
        self.assertEqual(report["stopped_reason"],"provider_http_429")
        self.assertEqual(report["planned_cases"],12)
        self.assertEqual(report["cases"],1)
        self.assertEqual(report["errors"],1)
        self.assertEqual(len(calls),1)
        self.assertEqual(report["execution_count"],0)
        self.assertNotIn("private error body",json.dumps(report))

    def test_unknown_error_not_reflected(self):
        self.assertEqual(_safe_error(ValueError("private value")),"provider_or_validation_error")


if __name__=="__main__":
    unittest.main()
