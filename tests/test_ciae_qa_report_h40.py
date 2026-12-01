"""Regression for the PowerShell-safe compact report entry."""
import json
import subprocess
import sys
import unittest

from satou.tools.ciae_qa_report_h40 import summarize


class ReportTests(unittest.TestCase):
    def test_summary_preserves_input(self):
        report={"rules":{"matches":2,"results":[1]},"retrieval":[{"cases":3,"results":[2]}],
                "execution_count":0}
        out=summarize(report,"development")
        self.assertEqual(out,{"rules":{"matches":2},"retrieval":[{"cases":3}],"execution_count":0})
        self.assertIn("results",report["rules"])
        self.assertIn("results",report["retrieval"][0])
        self.assertEqual(summarize({"cases":200,"results":[1]},"evaluation"),{"cases":200})

    def test_module_invocations(self):
        for kind in ("development","evaluation"):
            with self.subTest(kind=kind):
                run=subprocess.run([sys.executable,"-m","satou.tools.ciae_qa_report_h40",kind],
                                   capture_output=True,text=True,check=True,timeout=30)
                report=json.loads(run.stdout)
                self.assertEqual(report["execution_count"],0)
                self.assertEqual(report["network_count"],0)
                self.assertNotIn("results",report)
                if kind=="development":
                    self.assertEqual(report["rules"]["cases"],32)
                    self.assertNotIn("results",report["rules"])
                    self.assertTrue(all("results" not in row for row in report["retrieval"]))
                else:
                    self.assertEqual(report["cases"],200)


if __name__=="__main__":
    unittest.main()
