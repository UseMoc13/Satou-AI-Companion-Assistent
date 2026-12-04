import json
import unittest
from collections import Counter

from satou.tools.ciae_eval_cases_h40 import ROWS
from satou.tools.ciae_eval_runner_h40 import evaluate
from satou.tools.ciae_intent_baseline_h40 import CASES
from satou.tools.agent_desktop_suite_catalog_h36 import SPECS
from satou.providers.ciae_native_proposal_h40 import EVAL_CASES, fixture_payload
from satou.providers.ciae_embedding_benchmark_h40 import _vectors, evaluate as embedding_evaluate


class FrozenEvaluationTests(unittest.TestCase):
    def test_count_categories_and_distinct_context(self):
        self.assertEqual(len(ROWS),200)
        self.assertEqual(len({r["id"] for r in ROWS}),200)
        self.assertEqual(len({(r["text"],r["context"]) for r in ROWS}),200)
        self.assertEqual(Counter(r["category"] for r in ROWS),
            {"simple":30,"paraphrase":40,"typo":20,"complex":30,
             "multi_step":30,"followup":20,"ambiguous":15,"negative":15})
        self.assertFalse({r["text"] for r in ROWS} & {c.text for c in CASES})
        for row in ROWS:
            if row["expected"] is not None:
                self.assertIn(row["expected"][0],SPECS)

    def test_eval_report_not_confusing_deferred_with_success(self):
        report=evaluate()
        self.assertEqual(report["execution_count"],0)
        self.assertEqual(report["network_count"],0)
        self.assertEqual(report["cases"],200)
        self.assertEqual(sum(g["total"] for g in report["groups"].values()),200)
        self.assertEqual(report["groups"]["followup"]["deferred"],20)
        self.assertEqual(report["groups"]["followup"]["matches"],0)
        self.assertEqual(report["groups"]["complex"]["deferred"],12)
        self.assertTrue(all(not row["match"] for row in report["results"] if row["deferred"]))
        for r in report["retrieval"].values():
            self.assertLessEqual(r["top1"],r["recall_at_6"])
            self.assertLessEqual(r["recall_at_6"],r["eligible"])

    def test_native_subset_excludes_unmodeled_context_and_conditions(self):
        self.assertEqual(len(EVAL_CASES),138)
        ids={c.case_id for c in EVAL_CASES}
        for row in ROWS:
            if row["condition"] or row["context"] or row["category"]=="multi_step":
                self.assertNotIn(row["id"],ids)
                with self.assertRaises(ValueError):
                    fixture_payload(row["id"],"groq")
        body,_=fixture_payload(EVAL_CASES[0].case_id,"groq")
        self.assertEqual(body["messages"][1]["content"],EVAL_CASES[0].text)


class EmbeddingTests(unittest.TestCase):
    def test_validate_vectors(self):
        self.assertEqual(_vectors(b'{"model":"embeddinggemma","embeddings":[[3,4]]}',1),
                         ((0.6,0.8),))
        for raw in (b'{"model":"different","embeddings":[[1]]}',
                    b'{"model":"embeddinggemma","embeddings":[[0]]}',
                    b'{"model":"embeddinggemma","embeddings":[[NaN]]}',
                    b'{"model":"embeddinggemma","embeddings":[[true]]}'):
            with self.assertRaises(ValueError):
                _vectors(raw,1)

    def test_embedding_opt_in_before_transport(self):
        def forbidden(*args,**kwargs):
            self.fail("transport called without opt-in")
        with self.assertRaises(PermissionError):
            embedding_evaluate(transport=forbidden)

    def test_synthetic_loopback_transport_and_no_dispatch(self):
        requests=[]
        class Response:
            status=200
            def __init__(self,body):
                self.body=body
            def __enter__(self):
                return self
            def __exit__(self,*args):
                return False
            def read(self,limit):
                return self.body
        def send(req,timeout):
            requests.append(req.full_url)
            body=json.loads(req.data)
            return Response(json.dumps({"model":"embeddinggemma",
                        "embeddings":[[1.0,0.0] for _ in body["input"]]}).encode())
        report=embedding_evaluate(opt_in=True,limit=2,transport=send)
        self.assertEqual(requests,["http://127.0.0.1:11434/api/embed"])
        self.assertEqual(report["eligible"],2)
        self.assertEqual(report["execution_count"],0)


if __name__=="__main__":
    unittest.main()
