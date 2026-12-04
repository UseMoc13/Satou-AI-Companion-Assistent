import unittest
from types import SimpleNamespace
from satou.core.model_inventory import (
    InventoryError, LocalInventoryClient, audit_inventory, byte_count,
    capability_list, configured_roles, local_base, normalized, rows,
)


class FakeClient:
    def __init__(self, ps=True, show=True):
        self.calls = []
        self.ps = ps
        self.show = show

    def request(self, endpoint, model=None):
        self.calls.append((endpoint, model))
        if endpoint == "/api/tags":
            return {"models": [{"name": "chat:latest", "size": 100},
                               {"name": "embed:latest", "size": 200}]}
        if endpoint == "/api/ps":
            if not self.ps:
                raise InventoryError("local_api_unavailable")
            return {"models": [{"name": "chat:latest", "size": 120, "size_vram": 80},
                               {"name": "other:latest", "size": 400, "size_vram": 300}]}
        if endpoint == "/api/show":
            if not self.show:
                raise InventoryError("local_api_unavailable")
            return {"capabilities": ["embedding"] if model == "embed:latest" else ["completion", "tools"]}
        raise AssertionError("unexpected endpoint")


class ModelInventoryTests(unittest.TestCase):
    def test_strict_loopback(self):
        self.assertEqual(local_base("http://localhost:11434/"), "http://localhost:11434")
        self.assertEqual(local_base("http://127.0.0.1:11434"), "http://127.0.0.1:11434")
        for x in ("https://localhost:11434", "http://localhost:11434@evil.com",
                  "http://127.0.0.1:11434/x", "http://localhost:11434?x=1",
                  "http://example.com:11434", "http://localhost", "http://localhost:99999"):
            with self.subTest(x=x), self.assertRaises(InventoryError):
                local_base(x)

    def test_no_generation_endpoint(self):
        client = LocalInventoryClient("http://localhost:11434")
        for endpoint in ("/api/generate", "/api/chat", "/api/embed", "/api/pull", "/api/delete"):
            with self.assertRaises(InventoryError):
                client.request(endpoint, "chat")

    def test_latest_normalization(self):
        self.assertEqual(normalized("org/chat"), "org/chat:latest")
        self.assertEqual(normalized("chat:2b"), "chat:2b")

    def test_roles_and_deduplicated_show(self):
        c = FakeClient()
        report = audit_inventory(c, {"chat": "chat", "fast": "chat:latest", "vision": "chat",
                                     "embedding": "embed"})
        self.assertEqual(c.calls.count(("/api/show", "chat:latest")), 1)
        self.assertEqual([r["capability_match"] for r in report["roles"]], [True, True, False, True])

    def test_disk_and_vram_distinct(self):
        row = audit_inventory(FakeClient(), {"chat": "chat"})["roles"][0]
        self.assertEqual((row["disk_bytes"], row["loaded_bytes"], row["vram_bytes"]), (100, 120, 80))

    def test_other_resident_models_visible(self):
        report = audit_inventory(FakeClient(), {"chat": "chat"})
        self.assertEqual(len(report["resident_models"]), 2)

    def test_missing_model_never_show(self):
        c = FakeClient()
        row = audit_inventory(c, {"chat": "missing"})["roles"][0]
        self.assertEqual(row["status"], "not_listed")
        self.assertIsNone(row["capability_match"])
        self.assertNotIn(("/api/show", "missing:latest"), c.calls)

    def test_ps_error_unknown(self):
        report = audit_inventory(FakeClient(ps=False), {"chat": "chat"})
        self.assertIsNone(report["resident_models"])
        self.assertIsNone(report["roles"][0]["loaded"])

    def test_show_error_unknown(self):
        row = audit_inventory(FakeClient(show=False), {"chat": "chat"})["roles"][0]
        self.assertIsNone(row["capability_match"])

    def test_invalid_model_redacted(self):
        c = FakeClient()
        row = audit_inventory(c, {"chat": "secret\nforged"})["roles"][0]
        self.assertIsNone(row["model"])
        self.assertEqual(row["status"], "invalid_name")
        self.assertEqual(len(c.calls), 2)

    def test_untrusted_metadata_filtered(self):
        self.assertEqual(capability_list({"capabilities": ["vision", {}, "unknown", "vision"]}), ["vision"])
        self.assertIsNone(capability_list({}))
        self.assertIsNone(byte_count(True))
        self.assertIsNone(byte_count(-1))
        self.assertIsNone(byte_count("100"))

    def test_invalid_list_rejected(self):
        with self.assertRaises(InventoryError):
            rows({"models": "not a list"})

    def test_roles_only_no_secrets(self):
        s = SimpleNamespace(chat_model="a", fast_model="b", vision_model="c",
                            embed_model="d", gemini_key="secret")
        self.assertEqual(configured_roles(s), {"chat": "a", "fast": "b", "vision": "c", "embedding": "d"})


if __name__ == "__main__":
    unittest.main()
