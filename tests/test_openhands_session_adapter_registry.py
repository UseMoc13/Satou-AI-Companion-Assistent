import unittest

from satou.agent.openhands.session_adapter_registry import (
    SessionAdapterRegistry, UnknownSessionToken,
)


class SessionAdapterRegistryTests(unittest.TestCase):
    def test_tokens_isolate_adapters(self):
        registry = SessionAdapterRegistry()
        first, second = object(), object()
        token_a = registry.register(first)
        token_b = registry.register(second)
        self.assertNotEqual(token_a, token_b)
        with registry.acquire(token_a) as_unused if False else self.subTest("resolve"):
            lease_a = registry.acquire(token_a)
            lease_b = registry.acquire(token_b)
            self.assertIs(lease_a.adapter, first)
            self.assertIs(lease_b.adapter, second)
            lease_a.close()
            lease_b.close()

    def test_closed_session_rejects_new_and_existing_leases(self):
        registry = SessionAdapterRegistry()
        token = registry.register(object())
        lease = registry.acquire(token)
        registry.close_session(token)
        with self.assertRaises(UnknownSessionToken):
            registry.acquire(token)
        with self.assertRaises(UnknownSessionToken):
            _ = lease.adapter
        lease.close()
        self.assertEqual(len(registry), 0)

    def test_closing_one_session_does_not_affect_another(self):
        registry = SessionAdapterRegistry()
        adapter_a, adapter_b = object(), object()
        token_a, token_b = registry.register(adapter_a), registry.register(adapter_b)
        lease_b = registry.acquire(token_b)
        registry.close_session(token_a)
        self.assertIs(lease_b.adapter, adapter_b)
        lease_b.close()

    def test_lease_close_is_idempotent(self):
        registry = SessionAdapterRegistry()
        token = registry.register(object())
        lease = registry.acquire(token)
        lease.close()
        lease.close()
        with self.assertRaises(UnknownSessionToken):
            _ = lease.adapter

    def test_unknown_token_fails_closed(self):
        registry = SessionAdapterRegistry()
        with self.assertRaises(UnknownSessionToken):
            registry.acquire("not-a-valid-session-token")


if __name__ == "__main__":
    unittest.main()
