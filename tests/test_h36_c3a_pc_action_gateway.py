"""H36-C3A synthetic tests: PC action preview ≠ execution grant."""
from __future__ import annotations

import unittest
from concurrent.futures import ThreadPoolExecutor

from satou.control.agent_desktop_window_focus_h36c import Outcome, Window
from satou.control.pc_action_gateway_h36c3a import (
    PcActionGateway, PcActionProposal,
)
from satou.desktop_bridge.pc_session_h36c2 import PcSessionEvent, PcSessionOwner

SID = "a" * 32


def e(action, gen, seq, *, session=SID):
    return PcSessionEvent(action, session, gen, "pc-" + f"{seq:032x}",
                          action in {"start", "resume"}, seq)


class _Harness:
    def __init__(self):
        self.owner = PcSessionOwner()
        self.now = 10.0
        self.connected = True
        self.gesture = False
        self.idle = True
        self.preview_count = 0
        self.focus_count = 0
        self.preview_result = Outcome(
            True, "ready", Window("win-private", 100, "process-private"), "2.6")
        self.focus_result = Outcome(True, "focus_verified")
        self.focus_callback = None

    def start(self):
        assert self.owner.accept(e("start", 1, 1), now=self.now)

    def preview(self):
        self.preview_count += 1
        return self.preview_result

    def focus(self, value, *, confirmed):
        assert type(value) is Outcome and confirmed is True
        self.focus_count += 1
        if self.focus_callback is not None:
            self.focus_callback()
        return self.focus_result

    def gate(self):
        return PcActionGateway(
            self.owner, connected=lambda: self.connected,
            gesture_running=lambda: self.gesture,
            owner_idle=lambda: self.idle, preview=self.preview,
            focus=self.focus, clock=lambda: self.now)


class PcActionGatewayTests(unittest.TestCase):
    def test_read_only_session_is_not_approval_and_gate_is_new(self):
        h = _Harness(); h.start()
        gate = h.gate()
        self.assertEqual(gate.state, "new")
        self.assertEqual(h.focus_count, 0)
        self.assertEqual(h.preview_count, 0)

    def test_exact_one_notepad_preview_and_approved_execution(self):
        h = _Harness(); h.start()
        gate = h.gate()
        proposal, result = gate.prepare(action="focus_notepad", arguments={})
        self.assertIsInstance(proposal, PcActionProposal)
        self.assertEqual(result.public(), {"ok": True, "reason": "preview_ready"})
        self.assertEqual(proposal.public()["action"], "focus_notepad")
        self.assertNotIn("win-private", repr(proposal))
        self.assertNotIn(proposal.token, repr(proposal))
        self.assertEqual(h.preview_count, 1)
        self.assertEqual(h.focus_count, 0)
        self.assertTrue(gate.decide(proposal, token=proposal.token, accepted=True).ok)
        self.assertEqual(gate.execute(proposal).public(),
                         {"ok": True, "reason": "focus_verified"})
        self.assertEqual(h.focus_count, 1)
        self.assertFalse(gate.execute(proposal).ok)
        self.assertEqual(h.focus_count, 1)

    def test_unrecognized_action_cannot_see_or_focus_any_window(self):
        h = _Harness(); h.start()
        gate = h.gate()
        for action, args in [("open_app", {}), ("focus_notepad", {"app": "explorer"}),
                             ("focus_notepad", {"path": "secrets"}),
                             ("/focus_notepad", {}), ("focus_notepad", []),
                             ("focus_notepad", {"": ""})]:
            with self.subTest(action=action, args=args):
                self.assertEqual(gate.prepare(action=action, arguments=args)[1].reason,
                                 "invalid_action")
        self.assertEqual((h.preview_count, h.focus_count), (0, 0))

    def test_off_paused_and_expired_session_prevents_preflight(self):
        for state in ("off", "paused", "expired"):
            h = _Harness()
            if state != "off":
                h.start()
            if state == "paused":
                h.owner.accept(e("pause", 2, 2), now=10.1)
            if state == "expired":
                h.now = 15.0
            gate = h.gate()
            preview, result = gate.prepare(action="focus_notepad", arguments={})
            self.assertIsNone(preview)
            self.assertEqual(result.reason, "pc_session_unavailable")
            self.assertEqual(h.preview_count, 0)

    def test_gesture_running_and_process_disconnected_blocks(self):
        for field in ("connected", "gesture", "idle"):
            h = _Harness(); h.start()
            setattr(h, field, False if field != "gesture" else True)
            gate = h.gate()
            self.assertEqual(gate.prepare(
                action="focus_notepad", arguments={})[1].reason,
                "pc_session_unavailable")
            self.assertEqual(h.preview_count, 0)

    def test_notepad_missing_or_multiple_fails_closed(self):
        for reason in ("notepad_missing", "ambiguous_notepad", "stale_target"):
            h = _Harness(); h.start()
            h.preview_result = Outcome(False, reason)
            gate = h.gate()
            result = gate.prepare(action="focus_notepad", arguments={})[1]
            self.assertIn(result.reason, {"notepad_missing", "ambiguous_notepad",
                                          "preflight_failed"})
            self.assertEqual(h.focus_count, 0)
            self.assertEqual(gate.state, "closed")

    def test_invalid_preflight_success_without_target_rejected(self):
        h = _Harness(); h.start()
        h.preview_result = Outcome(True, "ready")
        gate = h.gate()
        self.assertEqual(gate.prepare(
            action="focus_notepad", arguments={})[1].reason, "preflight_failed")

    def test_wrong_token_burns_approval_without_action(self):
        h = _Harness(); h.start()
        gate = h.gate()
        p, _ = gate.prepare(action="focus_notepad", arguments={})
        self.assertFalse(gate.decide(p, token="not-the-token", accepted=True).ok)
        self.assertFalse(gate.decide(p, token=p.token, accepted=True).ok)
        self.assertFalse(gate.execute(p).ok)
        self.assertEqual(h.focus_count, 0)

    def test_explicit_false_and_truthy_one_cannot_approve(self):
        for accepted in (False, 1, "true", None):
            h = _Harness(); h.start()
            gate = h.gate()
            p, _ = gate.prepare(action="focus_notepad", arguments={})
            self.assertFalse(gate.decide(p, token=p.token, accepted=accepted).ok)
            self.assertFalse(gate.execute(p).ok)

    def test_resume_does_not_reuse_old_preview_even_same_window(self):
        h = _Harness(); h.start()
        gate = h.gate()
        p, _ = gate.prepare(action="focus_notepad", arguments={})
        h.owner.accept(e("pause", 2, 2), now=10.1)
        h.owner.accept(e("resume", 3, 3), now=10.2)
        self.assertFalse(gate.decide(p, token=p.token, accepted=True).ok)
        self.assertEqual(h.focus_count, 0)

    def test_stop_after_approval_blocks_execution(self):
        h = _Harness(); h.start()
        gate = h.gate()
        p, _ = gate.prepare(action="focus_notepad", arguments={})
        self.assertTrue(gate.decide(p, token=p.token, accepted=True).ok)
        h.owner.accept(e("stop", 2, 2), now=10.1)
        self.assertEqual(gate.execute(p).reason, "session_revoked")
        self.assertEqual(h.focus_count, 0)

    def test_expiry_between_approval_and_execution_denies(self):
        h = _Harness(); h.start()
        gate = h.gate()
        p, _ = gate.prepare(action="focus_notepad", arguments={})
        self.assertTrue(gate.decide(p, token=p.token, accepted=True).ok)
        h.now += 31
        self.assertEqual(gate.execute(p).reason, "session_revoked")
        self.assertEqual(h.focus_count, 0)

    def test_preview_too_old_to_approve_even_with_heartbeat(self):
        h = _Harness(); h.start()
        gate = h.gate()
        p, _ = gate.prepare(action="focus_notepad", arguments={})
        h.now = 40.1
        h.owner.accept(e("heartbeat", 1, 2), now=40.1)  # expires, rejected
        self.assertFalse(gate.decide(p, token=p.token, accepted=True).ok)
        self.assertEqual(h.focus_count, 0)

    def test_cancel_burns_preview_and_prevents_rearm(self):
        h = _Harness(); h.start()
        gate = h.gate()
        p, _ = gate.prepare(action="focus_notepad", arguments={})
        gate.cancel()
        self.assertEqual(gate.state, "closed")
        self.assertFalse(gate.decide(p, token=p.token, accepted=True).ok)
        self.assertFalse(gate.execute(p).ok)

    def test_stop_during_delivered_action_cannot_report_success(self):
        h = _Harness(); h.start()
        gate = h.gate()
        p, _ = gate.prepare(action="focus_notepad", arguments={})
        self.assertTrue(gate.decide(p, token=p.token, accepted=True).ok)
        h.focus_callback = h.owner.revoke
        self.assertEqual(gate.execute(p).reason, "session_revoked_during_action")
        self.assertEqual(h.focus_count, 1)
        self.assertFalse(gate.execute(p).ok)

    def test_malicious_failure_string_does_not_escape_to_cloud_ui(self):
        h = _Harness(); h.start()
        h.focus_result = Outcome(False, "C:\\secret\\private.txt")
        gate = h.gate()
        p, _ = gate.prepare(action="focus_notepad", arguments={})
        gate.decide(p, token=p.token, accepted=True)
        self.assertEqual(gate.execute(p).reason, "operation_failed")

    def test_stale_target_returns_fixed_code_with_no_retry(self):
        h = _Harness(); h.start()
        h.focus_result = Outcome(False, "stale_target")
        gate = h.gate()
        p, _ = gate.prepare(action="focus_notepad", arguments={})
        gate.decide(p, token=p.token, accepted=True)
        self.assertEqual(gate.execute(p).reason, "stale_target")
        self.assertEqual(h.focus_count, 1)

    def test_focus_exception_is_bounded_and_consumed(self):
        h = _Harness(); h.start()
        def broken():
            raise OSError("private-user-document")
        h.focus_callback = broken
        gate = h.gate()
        p, _ = gate.prepare(action="focus_notepad", arguments={})
        gate.decide(p, token=p.token, accepted=True)
        self.assertEqual(gate.execute(p).reason, "operation_failed")
        self.assertEqual(h.focus_count, 1)

    def test_concurrent_attempts_do_not_double_execute(self):
        h = _Harness(); h.start()
        gate = h.gate()
        p, _ = gate.prepare(action="focus_notepad", arguments={})
        gate.decide(p, token=p.token, accepted=True)
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(gate.execute, [p, p]))
        self.assertEqual(h.focus_count, 1)
        self.assertEqual(sum(r.ok for r in results), 1)


if __name__ == "__main__":
    unittest.main()
