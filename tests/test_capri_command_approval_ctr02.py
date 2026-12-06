"""CTR-02C3 durable one-time approval ledger tests."""
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from satou.tools.agent_desktop_suite_catalog_h36 import request
from satou.tools.capri_command_permission_ctr02 import ValidatedScope, evaluate_permission
from satou.tools.capri_command_policy_ctr02 import POLICY_VERSION
from satou.tools.capri_command_approval_ctr02 import (
    ApprovalHandle, ApprovalStoreError, consume_approval, issue_approval,
    revoke_approval,
)
from tests.test_capri_command_permission_ctr02 import context

NOW = 10_000.0


class CapriCommandApprovalCtr02Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.intent = request("agent_desktop_close_app", "calculator")
        self.scope = ValidatedScope("registered_app", "app:calculator", True)

    def tearDown(self):
        self.temp.cleanup()

    def issue(self, **kwargs):
        values = dict(tool_id=self.intent.tool_id, request_id="req-123",
                      scope=self.scope, confirmed=True, root=self.root,
                      now=NOW, ttl_seconds=30)
        values.update(kwargs)
        return issue_approval(**values)

    def test_confirmation_must_be_literal_true(self):
        for value in (False, 1, "yes", None):
            self.assertIsNone(self.issue(confirmed=value))
        self.assertFalse((self.root / "data" / "capri-command-approvals.sqlite3").exists())

    def test_handle_is_opaque_and_receipt_is_not_returned_until_consumed(self):
        handle = self.issue()
        self.assertIsInstance(handle, ApprovalHandle)
        self.assertNotIn(handle.token, repr(handle))
        self.assertFalse(hasattr(handle, "accepted"))

    def test_approval_survives_store_reopen_and_consumes_once(self):
        handle = self.issue()
        evidence = consume_approval(handle, tool_id=self.intent.tool_id,
            request_id="req-123", scope=self.scope, root=self.root, now=NOW + 1)
        self.assertIsNotNone(evidence)
        decision = evaluate_permission(self.intent, context(
            self.intent, scope=self.scope, approval=evidence), now=NOW + 1)
        self.assertTrue(decision.allowed)
        self.assertIsNone(consume_approval(handle, tool_id=self.intent.tool_id,
            request_id="req-123", scope=self.scope, root=self.root, now=NOW + 2))

    def test_wrong_request_tool_or_scope_cannot_consume(self):
        handle = self.issue()
        self.assertIsNone(consume_approval(handle, tool_id=self.intent.tool_id,
            request_id="req-other", scope=self.scope, root=self.root, now=NOW + 1))
        self.assertIsNone(consume_approval(handle, tool_id="agent_desktop_minimize",
            request_id="req-123", scope=self.scope, root=self.root, now=NOW + 1))
        other = ValidatedScope("registered_app", "app:notepad", True)
        self.assertIsNone(consume_approval(handle, tool_id=self.intent.tool_id,
            request_id="req-123", scope=other, root=self.root, now=NOW + 1))
        self.assertIsNotNone(consume_approval(handle, tool_id=self.intent.tool_id,
            request_id="req-123", scope=self.scope, root=self.root, now=NOW + 1))

    def test_expired_approval_is_rejected(self):
        handle = self.issue(ttl_seconds=5)
        self.assertIsNone(consume_approval(handle, tool_id=self.intent.tool_id,
            request_id="req-123", scope=self.scope, root=self.root, now=NOW + 5))

    def test_cancelled_handle_can_be_revoked(self):
        handle = self.issue()
        self.assertTrue(revoke_approval(handle, root=self.root))
        self.assertFalse(revoke_approval(handle, root=self.root))
        self.assertIsNone(consume_approval(handle, tool_id=self.intent.tool_id,
            request_id="req-123", scope=self.scope, root=self.root, now=NOW + 1))

    def test_unknown_standing_grant_tool_cannot_mint_approval(self):
        self.assertIsNone(issue_approval(tool_id="system_status",
            request_id="req-123", scope=ValidatedScope("none", "x", True),
            confirmed=True, root=self.root, now=NOW))

    def test_scope_must_be_trusted_and_match_catalog(self):
        self.assertIsNone(self.issue(scope=ValidatedScope(
            "registered_app", "app:calculator", False)))
        self.assertIsNone(self.issue(scope=ValidatedScope(
            "clipboard_text", "app:calculator", True)))
        self.assertIsNone(self.issue(scope=ValidatedScope(
            "registered_app", "app:../calculator", True)))

    def test_request_and_ttl_are_bounded(self):
        self.assertIsNone(self.issue(request_id="../bad"))
        for ttl in (0, -1, 121, True, float("inf")):
            self.assertIsNone(self.issue(ttl_seconds=ttl))

    def test_clock_must_be_finite(self):
        self.assertIsNone(self.issue(now=float("nan")))
        self.assertIsNone(self.issue(now=10 ** 10000))

    def test_corrupt_or_symlink_store_fails_closed(self):
        data = self.root / "data"
        data.mkdir()
        store = data / "capri-command-approvals.sqlite3"
        store.write_text("not a sqlite database", encoding="utf-8")
        with self.assertRaises(ApprovalStoreError):
            self.issue()
        other = self.root / "other"
        other.write_text("x", encoding="utf-8")
        store.unlink()
        try:
            store.symlink_to(other)
        except (OSError, NotImplementedError):
            self.skipTest("symlink creation unavailable on this Windows account")
        with self.assertRaises(ApprovalStoreError):
            self.issue()

    def test_plan_approval_mode_is_stored_exactly(self):
        plan = request("agent_desktop_task_plan",
                       "Buka Firefox lalu maximize Firefox")
        scope = ValidatedScope("bounded_workflow", "plan:abc123", True)
        handle = issue_approval(tool_id=plan.tool_id, request_id="plan-123",
            scope=scope, confirmed=True, root=self.root, now=NOW)
        evidence = consume_approval(handle, tool_id=plan.tool_id,
            request_id="plan-123", scope=scope, root=self.root, now=NOW + 1)
        self.assertEqual(evidence.approval_mode, "plan")
        self.assertEqual(evidence.policy_version, POLICY_VERSION)

    def test_concurrent_consumers_cannot_replay_the_same_handle(self):
        handle = self.issue()
        def consume():
            return consume_approval(handle, tool_id=self.intent.tool_id,
                request_id="req-123", scope=self.scope, root=self.root, now=NOW + 1)
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: consume(), range(2)))
        self.assertEqual(sum(item is not None for item in results), 1)

    def test_invalid_handle_is_rejected(self):
        self.assertIsNone(consume_approval(ApprovalHandle("short"),
            tool_id=self.intent.tool_id, request_id="req-123",
            scope=self.scope, root=self.root, now=NOW))


if __name__ == "__main__":
    unittest.main()
