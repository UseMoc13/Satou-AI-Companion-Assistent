"""H39-B3.19 state machine feasibility tests: no tool or model side effects."""
import unittest

from satou.core.interaction_mode_state_h39 import (
    InteractionState, InteractionEvent, apply_interaction_event,
)


class PersistentInteractionModeTests(unittest.TestCase):
    def test_conversation_never_changes_mode(self):
        for current in ("assistant", "companion"):
            state = InteractionState(current)
            for source in ("user_explicit", "validated_router"):
                outcome = apply_interaction_event(
                    state, InteractionEvent("message", source)
                )
                self.assertEqual(outcome.state, state)
                self.assertFalse(outcome.mode_changed)

    def test_trusted_manual_mode_selection(self):
        state = InteractionState("companion")
        outcome = apply_interaction_event(
            state, InteractionEvent(
                "select_mode", "user_ui", target_mode="assistant"))
        self.assertEqual(outcome.state.active_mode, "assistant")
        self.assertTrue(outcome.mode_changed)
        self.assertFalse(outcome.tool_authorized)
        same = apply_interaction_event(
            outcome.state, InteractionEvent(
                "select_mode", "user_explicit", target_mode="assistant"))
        self.assertEqual(same.status, "unchanged")

    def test_model_cannot_select_mode(self):
        state = InteractionState()
        for source in ("validated_router", "runtime_receipt"):
            with self.subTest(source=source):
                outcome = apply_interaction_event(
                    state, InteractionEvent(
                        "select_mode", source, target_mode="assistant"))
                self.assertEqual(outcome.status, "rejected")
                self.assertEqual(outcome.state, state)

    def test_temporary_task_does_not_switch_mode(self):
        state = InteractionState("companion")
        pending = apply_interaction_event(
            state, InteractionEvent(
                "task_requested", "validated_router",
                task_id="req-1", task_kind="open_application"))
        self.assertEqual(pending.status, "task_pending")
        self.assertEqual(pending.state.active_mode, "companion")
        self.assertEqual(pending.state.task_id, "req-1")
        self.assertFalse(pending.task_executed)
        self.assertFalse(pending.tool_authorized)
        self.assertFalse(pending.mode_changed)

    def test_task_lock_and_verified_receipt(self):
        pending = InteractionState("assistant", "req-1", "screen_read")
        lock = apply_interaction_event(
            pending, InteractionEvent(
                "select_mode", "user_ui", target_mode="companion"))
        self.assertEqual(lock.status, "rejected")
        self.assertEqual(lock.reason, "task_lock")
        for source, verified, task_id in (
            ("runtime_receipt", False, "req-1"),
            ("user_explicit", True, "req-1"),
            ("runtime_receipt", True, "req-2"),
        ):
            with self.subTest(source=source, verified=verified, task_id=task_id):
                out = apply_interaction_event(
                    pending, InteractionEvent(
                        "task_completed", source,
                        task_id=task_id, receipt_verified=verified))
                self.assertEqual(out.status, "rejected")
                self.assertEqual(out.state, pending)
        done = apply_interaction_event(
            pending, InteractionEvent(
                "task_completed", "runtime_receipt",
                task_id="req-1", receipt_verified=True))
        self.assertEqual(done.status, "task_closed")
        self.assertEqual(done.state.active_mode, "assistant")
        self.assertFalse(done.state.task_active)

    def test_failed_and_cancelled_tasks_remain_in_same_mode(self):
        for kind in ("task_failed", "task_cancelled"):
            with self.subTest(kind=kind):
                state = InteractionState("companion", "req-2", "open_application")
                closed = apply_interaction_event(
                    state, InteractionEvent(
                        kind, "runtime_receipt", task_id="req-2",
                        receipt_verified=True))
                self.assertEqual(closed.status, "task_closed")
                self.assertEqual(closed.state.active_mode, "companion")

    def test_overlapping_task_rejected_without_mutation(self):
        pending = InteractionState("companion", "req-1", "open_application")
        attempted = apply_interaction_event(
            pending, InteractionEvent(
                "task_requested", "user_explicit",
                task_id="req-2", task_kind="screen_read"))
        self.assertEqual(attempted.status, "rejected")
        self.assertEqual(attempted.state, pending)

    def test_invalid_event_metadata_is_rejected(self):
        with self.assertRaises(ValueError):
            InteractionState("other")
        with self.assertRaises(ValueError):
            InteractionState("companion", "some-id", "")
        with self.assertRaises(ValueError):
            InteractionEvent("unknown", "user_ui")
        with self.assertRaises(TypeError):
            apply_interaction_event(None, InteractionEvent("message", "user_ui"))

    def test_tool_task_never_claims_completion_on_request(self):
        state = InteractionState()
        outcome = apply_interaction_event(
            state, InteractionEvent(
                "task_requested", "user_explicit",
                task_id="req-test", task_kind="open_application"))
        self.assertNotEqual(outcome.status, "task_closed")
        self.assertFalse(outcome.tool_authorized)
        self.assertFalse(outcome.task_executed)


if __name__ == "__main__":
    unittest.main()
