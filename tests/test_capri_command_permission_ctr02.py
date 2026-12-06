"""CTR-02C2 scoped permission evaluator tests."""
import unittest

from satou.tools.agent_desktop_suite_catalog_h36 import request
from satou.tools.capri_command_policy_ctr02 import policy_for
from satou.tools.capri_command_permission_ctr02 import (
    ApprovalEvidence, CommandGrantEvidence, LegacyGrantEvidence,
    PermissionContext, ValidatedScope, evaluate_permission,
)
from satou.tools.capri_command_policy_ctr02 import POLICY_VERSION


NOW = 1000.0


def context(intent, *, source="text", request_id="req-123", live=True,
            legacy=True, command=True, legacy_group=None, command_key=None,
            command_version=None, scope=None, approval=None):
    policy = policy_for(intent.tool_id)
    return PermissionContext(
        source=source, request_id=request_id, live=live,
        legacy_consent=LegacyGrantEvidence(
            granted=legacy, group=legacy_group or policy.legacy_grant_group
        ),
        command_grant=CommandGrantEvidence(
            granted=command, key=command_key or policy.command_grant_key,
            version=command_version or policy.command_grant_version
        ),
        scope=scope, approval=approval,
    )


def approved(intent, *, scope_key, request_id="req-123", mode="one_shot",
              expires_at=NOW + 30, accepted=True, policy_version=POLICY_VERSION):
    return ApprovalEvidence(
        accepted=accepted, request_id=request_id, tool_id=intent.tool_id,
        scope_key=scope_key, policy_version=policy_version,
        approval_mode=mode, expires_at=expires_at,
    )


class CapriCommandPermissionCtr02Tests(unittest.TestCase):
    def test_standing_grant_requires_live_legacy_and_command_grants(self):
        intent = request("agent_desktop_minimize", "notepad")
        scope = ValidatedScope("registered_app", "app:notepad", True)
        result = evaluate_permission(intent, context(intent, scope=scope), now=NOW)
        self.assertTrue(result.allowed)
        self.assertEqual(result.reason, "permission_evaluated")

    def test_sensitive_action_requires_request_bound_approval(self):
        intent = request("agent_desktop_close_app", "calculator")
        scope = ValidatedScope("registered_app", "app:calculator", True)
        result = evaluate_permission(intent, context(intent, scope=scope), now=NOW)
        self.assertFalse(result.allowed)
        self.assertEqual(result.reason, "approval_required")
        result = evaluate_permission(
            intent, context(intent, scope=scope,
                            approval=approved(intent, scope_key=scope.key)), now=NOW
        )
        self.assertTrue(result.allowed)

    def test_approval_cannot_be_reused_for_another_request_or_target(self):
        intent = request("agent_desktop_close_app", "calculator")
        scope = ValidatedScope("registered_app", "app:calculator", True)
        receipt = approved(intent, scope_key=scope.key)
        for kwargs, reason in (
            ({"request_id": "req-other"}, "approval_request_mismatch"),
            ({"scope": ValidatedScope("registered_app", "app:notepad", True)}, "approval_scope_mismatch"),
        ):
            with self.subTest(reason=reason):
                values = {"scope": scope, "approval": receipt}
                values.update(kwargs)
                result = evaluate_permission(intent, context(intent, **values), now=NOW)
                self.assertFalse(result.allowed)
                self.assertEqual(result.reason, reason)

    def test_expired_or_stale_approval_is_rejected(self):
        intent = request("agent_desktop_close_app", "calculator")
        scope = ValidatedScope("registered_app", "app:calculator", True)
        expired = approved(intent, scope_key=scope.key, expires_at=NOW)
        result = evaluate_permission(intent, context(intent, scope=scope, approval=expired), now=NOW)
        self.assertEqual(result.reason, "approval_expired")
        stale = approved(intent, scope_key=scope.key, policy_version="old-policy")
        result = evaluate_permission(intent, context(intent, scope=scope, approval=stale), now=NOW)
        self.assertEqual(result.reason, "approval_policy_stale")
        malformed = approved(intent, scope_key=scope.key, expires_at=10 ** 10000)
        result = evaluate_permission(intent, context(intent, scope=scope, approval=malformed), now=NOW)
        self.assertEqual(result.reason, "approval_expiry_invalid")

    def test_revocation_is_checked_before_approval(self):
        intent = request("agent_desktop_minimize", "notepad")
        scope = ValidatedScope("registered_app", "app:notepad", True)
        result = evaluate_permission(intent, context(intent, scope=scope, live=False), now=NOW)
        self.assertEqual(result.reason, "consent_revoked_or_not_live")

    def test_missing_legacy_or_command_grant_fails_closed(self):
        intent = request("agent_desktop_minimize", "notepad")
        scope = ValidatedScope("registered_app", "app:notepad", True)
        self.assertEqual(evaluate_permission(
            intent, context(intent, scope=scope, legacy=False), now=NOW
        ).reason, "legacy_consent_missing_or_mismatched")
        self.assertEqual(evaluate_permission(
            intent, context(intent, scope=scope, command=False), now=NOW
        ).reason, "command_grant_missing_or_mismatched")
        self.assertEqual(evaluate_permission(
            intent, context(intent, scope=scope, command_key="SATOU_CAPRI_COMMAND_AGENT_DESKTOP_CLOSE_APP"), now=NOW
        ).reason, "command_grant_missing_or_mismatched")
        self.assertEqual(evaluate_permission(
            intent, context(intent, scope=scope, command_version="old-version"), now=NOW
        ).reason, "command_grant_missing_or_mismatched")
        self.assertEqual(evaluate_permission(
            intent, context(intent, scope=scope, legacy_group="clipboard"), now=NOW
        ).reason, "legacy_consent_missing_or_mismatched")

    def test_scope_must_be_validated_and_match_policy(self):
        intent = request("agent_desktop_minimize", "notepad")
        for scope, reason in (
            (None, "validated_scope_required"),
            (ValidatedScope("registered_app", "app:notepad", False), "scope_not_validated"),
            (ValidatedScope("clipboard_text", "app:notepad", True), "scope_kind_mismatch"),
            (ValidatedScope("registered_app", "../notepad", True), "invalid_scope_key"),
            (ValidatedScope("registered_app", "app:../notepad", True), "invalid_scope_key"),
        ):
            with self.subTest(reason=reason):
                result = evaluate_permission(intent, context(intent, scope=scope), now=NOW)
                self.assertEqual(result.reason, reason)

    def test_source_and_boolean_evidence_are_strict(self):
        intent = request("agent_desktop_minimize", "notepad")
        scope = ValidatedScope("registered_app", "app:notepad", True)
        self.assertEqual(evaluate_permission(
            intent, context(intent, source="gesture", scope=scope), now=NOW
        ).reason, "source_not_allowed")
        self.assertEqual(evaluate_permission(
            intent, context(intent, live=1, scope=scope), now=NOW
        ).reason, "consent_revoked_or_not_live")
        self.assertEqual(evaluate_permission(
            intent, context(intent, scope=scope), now=10 ** 10000
        ).reason, "invalid_clock")

    def test_read_only_scope_can_be_evaluated_without_target_app(self):
        intent = request("agent_desktop_list_apps")
        scope = ValidatedScope("local_inventory", "desktop:local-inventory", True)
        result = evaluate_permission(intent, context(intent, scope=scope), now=NOW)
        self.assertTrue(result.allowed)

    def test_no_scope_policy_rejects_unexpected_target(self):
        # A synthetic no-scope intent uses the existing local read command.
        class StatusIntent:
            tool_id = "system_status"
        result = evaluate_permission(StatusIntent(), context(StatusIntent()), now=NOW)
        self.assertTrue(result.allowed)
        result = evaluate_permission(
            StatusIntent(), context(StatusIntent(), scope=ValidatedScope("x", "x", True)), now=NOW
        )
        self.assertEqual(result.reason, "scope_mismatch")

    def test_plan_approval_mode_is_not_interchangeable_with_one_shot(self):
        intent = request("agent_desktop_task_plan", "Buka Firefox lalu maximize Firefox")
        scope = ValidatedScope("bounded_workflow", "plan:abc123", True)
        wrong = approved(intent, scope_key=scope.key, mode="one_shot")
        result = evaluate_permission(intent, context(intent, scope=scope, approval=wrong), now=NOW)
        self.assertEqual(result.reason, "approval_mode_mismatch")
        right = approved(intent, scope_key=scope.key, mode="plan")
        self.assertTrue(evaluate_permission(
            intent, context(intent, scope=scope, approval=right), now=NOW
        ).allowed)


if __name__ == "__main__":
    unittest.main()
