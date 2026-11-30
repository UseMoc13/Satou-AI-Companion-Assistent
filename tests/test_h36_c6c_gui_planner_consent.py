"""H36-C6C: adversarial GUI review, owner consent, cloud and tool isolation."""
from __future__ import annotations

import json
from pathlib import Path
import queue
import tempfile
import threading
import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from satou.desktop_bridge.planner_gui_h36c6c import (
    PlannerPacket, OwnerReview, _TTL_SECONDS,
    validate_planner_gui_request, safe_review_packet, safe_proposal_packet,
)
from satou.tools.capri_reviewed_intent_h36c6b import (
    ReviewedIntent, reviewed_messages,
)
from satou.voice.capri_planner_gui_h36c6c import (
    handle_gui_planner, finish_gui_planner,
    deliver_gui_planner, revoke_gui_planner,
)
from satou.voice.engine import VoiceEngine, VoicePhase
from satou.desktop_bridge.voice_feed import VisualVoiceFeed
from satou.tools.registry import SafeToolRegistry


IDENT = "plan-" + "a" * 32
TOKEN = "b" * 32


def wire(kind, payload, request_id=IDENT):
    return json.dumps({"version": 1, "type": kind,
                       "request_id": request_id, "payload": payload},
                      separators=(",", ":"))


def model(tool="system_status"):
    return {"choices": [{
        "finish_reason": "tool_calls",
        "message": {"tool_calls": [{
            "type": "function",
            "function": {
                "name": "suggest_capri_local_tool",
                "arguments": json.dumps({"tool_id": tool}),
            },
        }]},
    }]}


class PacketContractTests(unittest.TestCase):
    def test_review_accepts_only_a_known_intent_no_user_text(self):
        for intent in ("system", "agent", "notepad", "pc_settings"):
            p = validate_planner_gui_request(wire(
                "planner.review", {"character": "capri", "intent": intent}))
            self.assertEqual(p, PlannerPacket("review", IDENT, intent=intent))

    def test_decision_requires_strict_token_and_true_boolean(self):
        p = validate_planner_gui_request(wire(
            "planner.decision", {"token": TOKEN, "accepted": False}))
        self.assertEqual(p, PlannerPacket(
            "decision", IDENT, token=TOKEN, accepted=False))
        self.assertIsNone(validate_planner_gui_request(wire(
            "planner.decision", {"token": TOKEN, "accepted": "true"})))

    def test_spoofed_or_extra_private_payload_is_rejected(self):
        cases = [
            wire("planner.review", {"character":"satou", "intent":"system"}),
            wire("planner.review", {"character":"capri", "intent":"execute"}),
            wire("planner.review", {"character":"capri", "intent":"system",
                                    "window_title":"private"}),
            wire("planner.review", {"character":"capri", "intent":"system",
                                    "text":"screenshot"}),
            wire("planner.decision", {"token":TOKEN, "accepted":True,
                                      "tool":"focus_notepad"}),
            wire("planner.decision", {"token":"A"*32, "accepted":True}),
            wire("planner.decision", {"token":TOKEN, "accepted":1}),
            wire("planner.review", {"character":"capri","intent":"system"},
                 request_id="chat-"+ "a"*32),
            wire("planner.review", {"character":"capri","intent":"system"},
                 request_id=IDENT+"\n"),
            wire("chat.submit", {"character":"capri","intent":"system"}),
            wire("planner.review", {"character":"capri","intent":"system"}).replace(
                '"version":1', '"version":true'),
            "{" + "x" * 513 + "}",
            "not-json",
        ]
        for value in cases:
            with self.subTest(value=value[:40]):
                self.assertIsNone(validate_planner_gui_request(value))

    def test_duplicate_json_keys_fail_closed(self):
        for bad in (
            '{"version":1,"version":1,"type":"planner.review","request_id":"'+
            IDENT+'","payload":{"character":"capri","intent":"system"}}',
            '{"version":1,"type":"planner.review","request_id":"'+IDENT+
            '","payload":{"character":"capri","intent":"system","intent":"agent"}}',
        ):
            self.assertIsNone(validate_planner_gui_request(bad))

    def test_review_packet_is_fixed_exact_canonical(self):
        for intent in ("system", "agent", "notepad", "pc_settings"):
            known = reviewed_messages(ReviewedIntent(
                "ready", intent, "closed_grammar"))[-1]["content"]
            body = safe_review_packet(
                IDENT, "ready", intent=intent, token=TOKEN,
                canonical=known)
            self.assertEqual(body["payload"]["canonical"], known)
            self.assertEqual(set(body["payload"]),
                             {"state", "intent", "token", "canonical"})
            self.assertIsNone(safe_review_packet(
                IDENT, "ready", intent=intent, token=TOKEN,
                canonical=known + " private text"))

    def test_review_denial_cannot_embed_tool_or_context(self):
        for state in ("off", "busy", "invalid"):
            self.assertEqual(safe_review_packet(
                IDENT, state)["payload"]["canonical"], "")
            self.assertIsNone(safe_review_packet(
                IDENT, state, intent="system"))

    def test_planner_proposal_never_encodes_execution_state(self):
        self.assertIsNotNone(safe_proposal_packet(
            IDENT, "suggested", "system_status"))
        self.assertIsNotNone(safe_proposal_packet(
            IDENT, "suggested", "pc_control"))
        for code in ("execute", "approved", "pc.action", "open"):
            self.assertIsNone(safe_proposal_packet(IDENT, code))
        for tool in ("focus_notepad", "powershell", "read_workspace_file",
                     "shell", "agent_desktop_click", "C:\\private"):
            self.assertIsNone(safe_proposal_packet(
                IDENT, "suggested", tool))
        for code in ("rejected", "no_proposal", "error", "cancelled"):
            self.assertIsNone(safe_proposal_packet(
                IDENT, code, "system_status"))

    def test_tokens_replay_and_expiry(self):
        token = OwnerReview(IDENT, TOKEN, "system", 130.0)
        self.assertTrue(token.valid(now=100.0,
                                    request_id=IDENT, token=TOKEN))
        self.assertFalse(token.valid(now=130.0,
                                     request_id=IDENT, token=TOKEN))
        self.assertFalse(token.valid(now=100.0,
                                     request_id=IDENT, token="c"*32))
        self.assertEqual(_TTL_SECONDS, 30.0)

    def test_queue_preserves_permission_related_messages(self):
        feed = object.__new__(VisualVoiceFeed)
        feed._closed = False
        feed._process = SimpleNamespace(poll=lambda: None)
        packets = []
        feed._enqueue = lambda item: packets.append(item)
        self.assertTrue(feed.publish_planner_review(
            IDENT, "ready", intent="system", token=TOKEN,
            canonical=reviewed_messages(ReviewedIntent(
                "ready", "system", "closed_grammar"))[-1]["content"]))
        self.assertTrue(feed.publish_planner_proposal(
            IDENT, "suggested", "system_status"))
        self.assertEqual(json.loads(packets[0])["type"],
                         "planner.review.result")
        self.assertEqual(json.loads(packets[1])["type"],
                         "planner.proposal")


class RecordingFeed:
    _closed = False

    def __init__(self):
        self.review = []
        self.proposal = []

    def publish_planner_review(self, ident, stage, **kwargs):
        self.review.append((ident, stage, kwargs))
        return True

    def publish_planner_proposal(self, ident, stage, tool_id=""):
        self.proposal.append((ident, stage, tool_id))
        return True


class OwnerLoopTests(unittest.TestCase):
    def make_engine(self, *, gui_on=True, c6a_on=True,
                    c6b_on=True, agent=False, character="capri"):
        engine = object.__new__(VoiceEngine)
        engine.settings = SimpleNamespace(
            character_id=character,
            assistant_enabled=True,
            capri_groq_planner_shadow_enabled=c6a_on,
            capri_groq_reviewed_shadow_enabled=c6b_on,
            capri_groq_gui_planner_enabled=gui_on,
            capri_agent_desktop_tools_enabled=agent,
            workspace=Path(tempfile.gettempdir()),
        )
        engine._visual_feed = RecordingFeed()
        engine._voice_ready = True
        engine._phase = VoicePhase.IDLE
        engine._phase_listener = None
        engine._terminal_editing = False
        engine._pending_transcript = None
        engine._pending_correction = None
        engine._worker = None
        engine._confirmation_worker = None
        engine._managed_gesture_session = SimpleNamespace(session_id=None)
        engine._pc_action_preparing = None
        engine._pc_action_pending = None
        engine._pc_action_running = None
        engine._avatar_tool = None
        engine._planner_gui_review = None
        engine._planner_gui_running = None
        engine._planner_gui_delivery = None
        engine._cancel = threading.Event()
        engine.events = queue.Queue()
        return engine

    def review(self, engine, intent="system", ident=IDENT):
        handle_gui_planner(engine, (
            PlannerPacket("review", ident, intent=intent),
            engine._visual_feed))
        return engine._planner_gui_review

    def decide(self, engine, *, approve=True, token=None, ident=IDENT):
        saved = engine._planner_gui_review
        token = token if token is not None else saved[0].token
        handle_gui_planner(engine, (
            PlannerPacket("decision", ident, token=token, accepted=approve),
            engine._visual_feed))

    def test_only_owner_with_enabled_settings_can_review(self):
        for kwargs in ({"gui_on": False}, {"c6a_on": False},
                       {"c6b_on": False}, {"character": "satou"}):
            engine = self.make_engine(**kwargs)
            self.assertIsNone(self.review(engine))
            self.assertEqual(engine._visual_feed.review[-1][1], "off")

    def test_review_stores_only_fixed_intent_and_random_token(self):
        engine = self.make_engine()
        pending = self.review(engine)
        self.assertIsNotNone(pending)
        rev, feed, owner_settings = pending
        self.assertEqual(rev.intent, "system")
        self.assertIs(feed, engine._visual_feed)
        self.assertIs(owner_settings, engine.settings)
        self.assertTrue(rev.token.isascii())
        self.assertEqual(len(rev.token), 32)
        self.assertEqual(engine._visual_feed.review[-1][1], "ready")
        self.assertEqual(engine._visual_feed.proposal, [])

    def test_second_review_while_pending_is_busy(self):
        engine = self.make_engine()
        self.review(engine)
        self.review(engine, ident="plan-"+"c"*32)
        self.assertEqual(engine._visual_feed.review[-1][1], "busy")

    def test_agent_requires_separate_optin(self):
        engine = self.make_engine(agent=False)
        self.assertIsNone(self.review(engine, intent="agent"))
        self.assertEqual(engine._visual_feed.review[-1][1], "off")
        engine = self.make_engine(agent=True)
        self.assertIsNotNone(self.review(engine, intent="agent"))

    def test_reject_mismatched_token_no_worker(self):
        engine = self.make_engine()
        self.review(engine)
        self.decide(engine, token="d" * 32)
        self.assertIsNone(engine._planner_gui_review)
        self.assertIsNone(engine._worker)
        self.assertEqual(engine._visual_feed.proposal[-1][1], "rejected")

    def test_deny_cloud_consent_no_provider_or_worker(self):
        engine = self.make_engine()
        self.review(engine)
        self.decide(engine, approve=False)
        self.assertIsNone(engine._worker)
        self.assertEqual(engine._visual_feed.proposal[-1][1], "cancelled")

    def test_expired_one_time_review_cannot_start(self):
        engine = self.make_engine()
        self.review(engine)
        rv, feed, settings = engine._planner_gui_review
        engine._planner_gui_review = (
            OwnerReview(rv.request_id, rv.token, rv.intent, 0.0),
            feed, settings)
        self.decide(engine)
        self.assertEqual(engine._visual_feed.proposal[-1][1], "rejected")
        self.assertIsNone(engine._planner_gui_running)

    def test_permissions_revoked_before_consent(self):
        engine = self.make_engine()
        self.review(engine)
        engine.settings.capri_groq_gui_planner_enabled = False
        self.decide(engine)
        self.assertEqual(engine._visual_feed.proposal[-1][1], "rejected")

    def test_session_busy_or_gesture_blocks_new_review(self):
        engine = self.make_engine()
        engine._managed_gesture_session.session_id = "gesture"
        self.assertIsNone(self.review(engine))
        self.assertEqual(engine._visual_feed.review[-1][1], "busy")

    def test_valid_consent_delivers_only_model_enum_after_idle(self):
        engine = self.make_engine()
        self.review(engine)
        def fake_provider(review, allowed, **kwargs):
            self.assertEqual(review.intent, "system")
            self.assertEqual(allowed, ("system_status",))
            self.assertNotIn("user_text", kwargs)
            return model()
        with patch("satou.providers.groq_reviewed_shadow_h36c6b.request_reviewed_shadow",
                   side_effect=fake_provider), patch.object(
                       SafeToolRegistry, "execute",
                       side_effect=AssertionError("no tool execution")):
            self.decide(engine)
            self.assertIsNotNone(engine._worker)
            engine._worker.join(2)
            self.assertFalse(engine._worker.is_alive())
            finish = engine.events.get_nowait()
            done = engine.events.get_nowait()
            self.assertEqual(finish[0], "gui_planner_complete")
            self.assertEqual(done[0], "done")
            self.assertEqual(engine._visual_feed.proposal, [])
            finish_gui_planner(engine, finish[1])
            engine.phase = VoicePhase.IDLE
            deliver_gui_planner(engine)
        self.assertEqual(engine._visual_feed.proposal,
                         [(IDENT, "suggested", "system_status")])

    def test_wrong_tool_from_groq_never_reaches_gui(self):
        engine = self.make_engine()
        self.review(engine)
        with patch("satou.providers.groq_reviewed_shadow_h36c6b.request_reviewed_shadow",
                   return_value=model("agent_desktop_status")):
            self.decide(engine)
            engine._worker.join(2)
        finish = engine.events.get_nowait()
        finish_gui_planner(engine, finish[1])
        engine.phase = VoicePhase.IDLE
        deliver_gui_planner(engine)
        self.assertEqual(engine._visual_feed.proposal,
                         [(IDENT, "rejected", "")])

    def test_revoke_during_cloud_call_burns_suggestion(self):
        engine = self.make_engine()
        self.review(engine)
        started, release = threading.Event(), threading.Event()
        def slow(*a, **kw):
            started.set()
            release.wait(1)
            return model()
        with patch("satou.providers.groq_reviewed_shadow_h36c6b.request_reviewed_shadow",
                   side_effect=slow):
            self.decide(engine)
            self.assertTrue(started.wait(2))
            revoke_gui_planner(engine)
            release.set()
            engine._worker.join(2)
        while not engine.events.empty():
            action, payload = engine.events.get_nowait()
            if action == "gui_planner_complete":
                finish_gui_planner(engine, payload)
        engine.phase = VoicePhase.IDLE
        deliver_gui_planner(engine)
        self.assertEqual(engine._visual_feed.proposal,
                         [(IDENT, "cancelled", "")])

    def test_review_cancelled_on_owner_lifecycle(self):
        engine = self.make_engine()
        self.review(engine)
        revoke_gui_planner(engine)
        self.assertIsNone(engine._planner_gui_review)
        self.assertEqual(engine._visual_feed.proposal[-1][1], "cancelled")

    def test_stale_completion_replay_is_ignored(self):
        engine = self.make_engine()
        fake = (IDENT, "system", "suggested", "system_status",
                engine._visual_feed, engine.settings, threading.Event())
        finish_gui_planner(engine, fake)
        engine.phase = VoicePhase.IDLE
        deliver_gui_planner(engine)
        self.assertEqual(engine._visual_feed.proposal, [])


if __name__ == "__main__":
    unittest.main()
