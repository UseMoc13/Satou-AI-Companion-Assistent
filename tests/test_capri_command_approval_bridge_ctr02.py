"""CTR-02C3 owner-side UI bridge tests."""
import tempfile
import unittest
from pathlib import Path

from satou.desktop_bridge.capri_command_approval_wire_ctr02 import ApprovalDecision
from satou.tools.agent_desktop_suite_catalog_h36 import request
from satou.tools.capri_command_approval_bridge_ctr02 import CapriCommandApprovalBridge
from satou.tools.capri_command_approval_ctr02 import consume_approval
from satou.tools.capri_command_permission_ctr02 import ValidatedScope


class FakeFeed:
    def __init__(self):
        self.prompts = []
        self.results = []
        self.accept_publish = True

    def publish_command_approval_prompt(self, prompt):
        if not self.accept_publish:
            return False
        self.prompts.append(prompt)
        return True

    def publish_command_approval_result(self, approval_id, status):
        self.results.append((approval_id, status))
        return True


class Clock:
    def __init__(self):
        self.mono = 100.0
        self.wall = 10_000.0

    def monotonic(self):
        return self.mono

    def wall_time(self):
        return self.wall


class CapriCommandApprovalBridgeCtr02Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.feed = FakeFeed()
        self.clock = Clock()
        self.available = True
        self.bridge = CapriCommandApprovalBridge(
            root=self.root, feed=self.feed,
            available=lambda: self.available,
            monotonic=self.clock.monotonic,
            wall_time=self.clock.wall_time,
        )
        self.intent = request("agent_desktop_close_app", "calculator")
        self.scope = ValidatedScope("registered_app", "app:calculator", True)

    def tearDown(self):
        self.bridge.clear()
        self.temp.cleanup()

    def begin(self, **kwargs):
        values = dict(request_id="cmd-123", tool_id=self.intent.tool_id,
                      scope=self.scope, ttl_seconds=30)
        values.update(kwargs)
        return self.bridge.begin(**values)

    def test_begin_publishes_one_bounded_prompt(self):
        approval_id = self.begin()
        self.assertIsNotNone(approval_id)
        self.assertEqual(len(self.feed.prompts), 1)
        prompt = self.feed.prompts[0]
        self.assertEqual(prompt.approval_id, approval_id)
        self.assertEqual(prompt.request_id, "cmd-123")
        self.assertEqual(prompt.tool_id, "agent_desktop_close_app")
        self.assertEqual(prompt.scope_key, "app:calculator")
        self.assertEqual(prompt.approval_mode, "one_shot")

    def test_accepted_local_decision_mints_handle_but_does_not_consume_it(self):
        approval_id = self.begin()
        prompt = self.feed.prompts[-1]
        decision = ApprovalDecision(approval_id, prompt.token, True)
        self.assertEqual(self.bridge.decide(decision, feed=self.feed), "recorded")
        handle = self.bridge.take_handle("cmd-123")
        self.assertIsNotNone(handle)
        self.assertIsNone(self.bridge.take_handle("cmd-123"))
        evidence = consume_approval(
            handle, tool_id=self.intent.tool_id, request_id="cmd-123",
            scope=self.scope, root=self.root, now=self.clock.wall + 1,
        )
        self.assertIsNotNone(evidence)
        self.assertEqual(self.feed.results[-1], (approval_id, "recorded"))

    def test_wrong_token_does_not_consume_pending_request(self):
        approval_id = self.begin()
        prompt = self.feed.prompts[-1]
        wrong = ApprovalDecision(approval_id, "f" * 32, True)
        self.assertEqual(self.bridge.decide(wrong, feed=self.feed), "unavailable")
        correct = ApprovalDecision(approval_id, prompt.token, True)
        self.assertEqual(self.bridge.decide(correct, feed=self.feed), "recorded")

    def test_denial_never_mints_handle(self):
        approval_id = self.begin()
        prompt = self.feed.prompts[-1]
        self.assertEqual(self.bridge.decide(
            ApprovalDecision(approval_id, prompt.token, False), feed=self.feed), "denied")
        self.assertIsNone(self.bridge.take_handle("cmd-123"))

    def test_decision_from_different_feed_is_rejected(self):
        approval_id = self.begin()
        prompt = self.feed.prompts[-1]
        self.assertEqual(self.bridge.decide(
            ApprovalDecision(approval_id, prompt.token, True), feed=FakeFeed()), "unavailable")
        self.assertEqual(self.bridge.decide(
            ApprovalDecision(approval_id, prompt.token, True), feed=self.feed), "recorded")

    def test_expired_or_unavailable_request_fails_closed(self):
        approval_id = self.begin(ttl_seconds=2)
        prompt = self.feed.prompts[-1]
        self.clock.mono += 2
        self.assertEqual(self.bridge.decide(
            ApprovalDecision(approval_id, prompt.token, True), feed=self.feed), "expired")
        self.assertIsNone(self.bridge.take_handle("cmd-123"))

    def test_live_availability_is_rechecked_at_decision(self):
        approval_id = self.begin()
        prompt = self.feed.prompts[-1]
        self.available = False
        self.assertEqual(self.bridge.decide(
            ApprovalDecision(approval_id, prompt.token, True), feed=self.feed), "unavailable")
        self.assertIsNone(self.bridge.take_handle("cmd-123"))

    def test_standing_grant_tool_and_scope_mismatch_cannot_prompt(self):
        self.assertIsNone(self.begin(tool_id="system_status",
            scope=ValidatedScope("local_inventory", "inventory:local", True)))
        self.assertIsNone(self.begin(scope=ValidatedScope(
            "clipboard_text", "clipboard:selection", True)))
        self.assertEqual(self.feed.prompts, [])

    def test_invalid_request_ttl_and_untrusted_scope_are_rejected(self):
        self.assertIsNone(self.begin(request_id="../bad"))
        self.assertIsNone(self.begin(ttl_seconds=True))
        self.assertIsNone(self.begin(ttl_seconds=121))
        self.assertIsNone(self.begin(scope=ValidatedScope(
            "registered_app", "app:calculator", False)))
        self.assertEqual(self.feed.prompts, [])

    def test_cancel_pending_prompt_and_cancel_minted_handle(self):
        approval_id = self.begin()
        self.assertTrue(self.bridge.cancel("cmd-123"))
        self.assertEqual(self.feed.results[-1], (approval_id, "cancelled"))
        self.assertIsNone(self.bridge.take_handle("cmd-123"))

        approval_id = self.begin()
        prompt = self.feed.prompts[-1]
        self.assertEqual(self.bridge.decide(
            ApprovalDecision(approval_id, prompt.token, True), feed=self.feed), "recorded")
        self.assertTrue(self.bridge.cancel("cmd-123"))
        self.assertIsNone(self.bridge.take_handle("cmd-123"))

    def test_failed_prompt_delivery_does_not_create_pending_state(self):
        self.feed.accept_publish = False
        self.assertIsNone(self.begin())
        self.assertEqual(self.feed.prompts, [])


if __name__ == "__main__":
    unittest.main()
