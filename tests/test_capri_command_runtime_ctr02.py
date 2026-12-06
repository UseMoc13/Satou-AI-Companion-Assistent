"""CTR-02D single-command pre-dispatch gate tests."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from satou.tools.capri_command_approval_ctr02 import (
    consume_approval,
    issue_approval,
)
from satou.tools.capri_command_permission_ctr02 import (
    CommandGrantEvidence,
    LegacyGrantEvidence,
    PermissionContext,
    ValidatedScope,
)
from satou.tools.capri_command_policy_ctr02 import policy_for
from satou.tools.capri_command_runtime_ctr02 import dispatch_authorized_command


class CapriCommandRuntimeCtr02Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.now = 10_000.0
        self.request_id = "chat-ctr02d-001"
        self.intent = SimpleNamespace(tool_id="agent_desktop_close_app")
        self.policy = policy_for(self.intent.tool_id)
        self.scope = ValidatedScope("registered_app", "app:calculator", True)

    def tearDown(self):
        self.temp.cleanup()

    def context(self, *, live=True, scope=None, request_id=None, source="text"):
        return PermissionContext(
            source=source,
            request_id=request_id or self.request_id,
            live=live,
            legacy_consent=LegacyGrantEvidence(
                True, self.policy.legacy_grant_group,
            ),
            command_grant=CommandGrantEvidence(
                True, self.policy.command_grant_key,
                self.policy.command_grant_version,
            ),
            scope=self.scope if scope is None else scope,
        )

    def handle(self):
        return issue_approval(
            tool_id=self.intent.tool_id,
            request_id=self.request_id,
            scope=self.scope,
            confirmed=True,
            root=self.root,
            now=self.now,
            ttl_seconds=30,
        )

    def test_one_shot_is_consumed_before_fresh_context_and_single_dispatch(self):
        handle = self.handle()
        self.assertIsNotNone(handle)
        calls = []

        def provide():
            # A second consume inside the context provider proves that the
            # gate durably consumed the handle before reading dispatch context.
            self.assertIsNone(consume_approval(
                handle, tool_id=self.intent.tool_id,
                request_id=self.request_id, scope=self.scope,
                root=self.root, now=self.now + 1,
            ))
            return self.context()

        receipt = dispatch_authorized_command(
            self.intent, request_id=self.request_id, source="text",
            scope=self.scope, context_provider=provide,
            dispatch=lambda intent: calls.append(intent.tool_id) or {"ok": True},
            root=self.root, approval_handle=handle,
            clock=lambda: self.now + 1,
        )
        self.assertEqual(receipt.status, "dispatched")
        self.assertEqual(receipt.reason, "dispatch_returned_unverified")
        self.assertEqual(calls, [self.intent.tool_id])
        self.assertEqual(receipt.result, {"ok": True})

    def test_revoked_live_consent_after_approval_blocks_dispatch(self):
        handle = self.handle()
        calls = []
        receipt = dispatch_authorized_command(
            self.intent, request_id=self.request_id, source="text",
            scope=self.scope,
            context_provider=lambda: self.context(live=False),
            dispatch=lambda intent: calls.append(intent),
            root=self.root, approval_handle=handle,
            clock=lambda: self.now + 1,
        )
        self.assertEqual(receipt.status, "denied")
        self.assertEqual(receipt.reason, "permission_denied:consent_revoked_or_not_live")
        self.assertEqual(calls, [])

    def test_command_grant_mismatch_blocks_dispatch(self):
        handle = self.handle()

        def provide():
            context = self.context()
            return PermissionContext(
                source=context.source, request_id=context.request_id,
                live=context.live, legacy_consent=context.legacy_consent,
                command_grant=CommandGrantEvidence(
                    True, "SATOU_CAPRI_COMMAND_WRONG", self.policy.command_grant_version,
                ),
                scope=context.scope,
            )

        calls = []
        receipt = dispatch_authorized_command(
            self.intent, request_id=self.request_id, source="text",
            scope=self.scope, context_provider=provide,
            dispatch=lambda intent: calls.append(intent),
            root=self.root, approval_handle=handle,
            clock=lambda: self.now + 1,
        )
        self.assertEqual(receipt.status, "denied")
        self.assertEqual(receipt.reason, "permission_denied:command_grant_missing_or_mismatched")
        self.assertEqual(calls, [])

    def test_missing_one_shot_handle_blocks_dispatch(self):
        calls = []
        receipt = dispatch_authorized_command(
            self.intent, request_id=self.request_id, source="text",
            scope=self.scope, context_provider=lambda: self.context(),
            dispatch=lambda intent: calls.append(intent),
            root=self.root, clock=lambda: self.now + 1,
        )
        self.assertEqual(receipt.reason, "approval_handle_required")
        self.assertEqual(calls, [])

    def test_wrong_scope_does_not_consume_rightful_handle(self):
        handle = self.handle()
        wrong_scope = ValidatedScope("registered_app", "app:notepad", True)
        receipt = dispatch_authorized_command(
            self.intent, request_id=self.request_id, source="text",
            scope=wrong_scope, context_provider=lambda: self.context(scope=wrong_scope),
            dispatch=lambda intent: self.fail("dispatch must not run"),
            root=self.root, approval_handle=handle,
            clock=lambda: self.now + 1,
        )
        self.assertEqual(receipt.reason, "approval_invalid_expired_or_replayed")
        evidence = consume_approval(
            handle, tool_id=self.intent.tool_id, request_id=self.request_id,
            scope=self.scope, root=self.root, now=self.now + 1,
        )
        self.assertIsNotNone(evidence)

    def test_context_binding_mismatch_blocks_dispatch(self):
        handle = self.handle()
        calls = []
        receipt = dispatch_authorized_command(
            self.intent, request_id=self.request_id, source="text",
            scope=self.scope,
            context_provider=lambda: self.context(request_id="chat-other"),
            dispatch=lambda intent: calls.append(intent),
            root=self.root, approval_handle=handle,
            clock=lambda: self.now + 1,
        )
        self.assertEqual(receipt.reason, "permission_context_binding_mismatch")
        self.assertEqual(calls, [])

    def test_plan_policy_is_rejected_until_workflow_executor_exists(self):
        intent = SimpleNamespace(tool_id="agent_desktop_task_plan")
        receipt = dispatch_authorized_command(
            intent, request_id=self.request_id, source="text",
            scope=ValidatedScope("bounded_workflow", "workflow:one", True),
            context_provider=lambda: self.fail("context must not be read"),
            dispatch=lambda item: self.fail("plan must not dispatch"),
            root=self.root,
        )
        self.assertEqual(receipt.reason, "plan_executor_required")

    def test_dispatch_exception_is_not_reported_as_success(self):
        handle = self.handle()

        def fail_dispatch(_intent):
            raise OSError("synthetic")

        receipt = dispatch_authorized_command(
            self.intent, request_id=self.request_id, source="text",
            scope=self.scope, context_provider=lambda: self.context(),
            dispatch=fail_dispatch, root=self.root,
            approval_handle=handle, clock=lambda: self.now + 1,
        )
        self.assertEqual(receipt.status, "failed")
        self.assertEqual(receipt.reason, "dispatch_exception")

    def test_invalid_context_provider_fails_closed(self):
        handle = self.handle()
        calls = []
        receipt = dispatch_authorized_command(
            self.intent, request_id=self.request_id, source="text",
            scope=self.scope, context_provider=lambda: object(),
            dispatch=lambda intent: calls.append(intent),
            root=self.root, approval_handle=handle,
            clock=lambda: self.now + 1,
        )
        self.assertEqual(receipt.reason, "invalid_permission_context")
        self.assertEqual(calls, [])


    def test_standing_grant_dispatches_without_one_shot_handle(self):
        intent = SimpleNamespace(tool_id="system_status")
        policy = policy_for(intent.tool_id)
        context = PermissionContext(
            source="text", request_id=self.request_id, live=True,
            legacy_consent=LegacyGrantEvidence(True, policy.legacy_grant_group),
            command_grant=CommandGrantEvidence(
                True, policy.command_grant_key, policy.command_grant_version,
            ),
            scope=None,
        )
        calls = []
        receipt = dispatch_authorized_command(
            intent, request_id=self.request_id, source="text", scope=None,
            context_provider=lambda: context,
            dispatch=lambda item: calls.append(item.tool_id),
            root=self.root, clock=lambda: self.now + 1,
        )
        self.assertEqual(receipt.status, "dispatched")
        self.assertEqual(calls, ["system_status"])

    def test_approval_expiry_is_rechecked_after_context_read(self):
        handle = self.handle()
        ticks = iter((self.now + 1, self.now + 31))
        calls = []
        receipt = dispatch_authorized_command(
            self.intent, request_id=self.request_id, source="text",
            scope=self.scope, context_provider=lambda: self.context(),
            dispatch=lambda item: calls.append(item),
            root=self.root, approval_handle=handle, clock=lambda: next(ticks),
        )
        self.assertEqual(receipt.reason, "permission_denied:approval_expired")
        self.assertEqual(calls, [])


if __name__ == "__main__":
    unittest.main()
