"""H39-B3.22 read-only local dual-model readiness contract."""
import unittest

from satou.core.dual_model_readiness_h39 import (
    TARGETS, ModelTarget, inspect_target, readiness_report,
)
from scripts.check_dual_model_readiness_h39 import main


class DualModelReadinessTests(unittest.TestCase):
    def test_default_is_offline(self):
        lines = []
        self.assertEqual(main([], emit=lines.append,
                              fetch=lambda *args: 1 / 0), 0)
        self.assertIn("OFFLINE PREVIEW", "\n".join(lines))

    def test_expected_roles_and_separate_ports(self):
        self.assertEqual({x.role for x in TARGETS}, {"assistant", "companion"})
        self.assertEqual({x.url.rsplit(":", 1)[-1] for x in TARGETS},
                         {"11434", "11435"})

    def test_rejects_nonlocal_url(self):
        for url in ("https://example.com:11434", "http://10.0.0.2:11434",
                    "http://127.0.0.1:11434@evil.com:80"):
            with self.assertRaises(ValueError):
                ModelTarget("assistant", "qwen3.5:4b-q4_K_M", url)

    def test_reports_installed_but_not_loaded(self):
        def fetch(url, endpoint, timeout):
            if endpoint == "/api/tags":
                return {"models": [{"name": TARGETS[0].model}]}
            return {"models": []}
        row = inspect_target(TARGETS[0], fetch=fetch)
        self.assertTrue(row["installed"])
        self.assertFalse(row["loaded"])
        self.assertFalse(row["cpu_only_confirmed"])

    def test_cpu_profile_unknown_is_not_falsely_confirmed(self):
        def fetch(url, endpoint, timeout):
            if endpoint == "/api/tags":
                return {"models": [{"name": TARGETS[1].model}]}
            return {"models": [{"name": TARGETS[1].model}]}
        row = inspect_target(TARGETS[1], fetch=fetch)
        self.assertTrue(row["loaded"])
        self.assertEqual(row["processor"], "unknown")
        self.assertFalse(row["cpu_only_confirmed"])

    def test_readiness_two_servers_and_failure(self):
        def fetch(url, endpoint, timeout):
            if url.endswith(":11435"):
                raise ConnectionRefusedError()
            if endpoint == "/api/tags":
                return {"models": [{"name": TARGETS[0].model}]}
            return {"models": []}
        report = readiness_report(fetch=fetch)
        self.assertTrue(report[0]["reachable"])
        self.assertFalse(report[1]["reachable"])
        lines = []
        self.assertEqual(main(["--live-local"], emit=lines.append, fetch=fetch), 2)

    def test_no_models_are_started_by_probe(self):
        called = []
        def fetch(url, endpoint, timeout):
            called.append(endpoint)
            return {"models": []}
        readiness_report(fetch=fetch)
        self.assertEqual(called, ["/api/tags", "/api/ps"] * 2)


if __name__ == "__main__":
    unittest.main()
