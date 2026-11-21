"""S11: one-way visual event observer; never changes voice/tool permissions."""
from __future__ import annotations

import json
import queue
from types import SimpleNamespace
import unittest

from satou.voice.engine import VoiceEngine, VoicePhase
from satou.desktop_bridge.voice_feed import VisualVoiceFeed


class VoicePhaseObserverTests(unittest.TestCase):
    def test_new_observer_receives_initial_and_each_actual_transition(self):
        phases = []
        engine = VoiceEngine(SimpleNamespace(settings=SimpleNamespace()),
                             phase_listener=phases.append)
        self.assertEqual(phases, [VoicePhase.IDLE])
        engine.phase = VoicePhase.RECORDING
        engine.phase = VoicePhase.RECORDING
        engine.phase = VoicePhase.PROCESSING
        engine.phase = VoicePhase.CONFIRMING
        engine.phase = VoicePhase.SPEAKING
        engine.phase = VoicePhase.IDLE
        self.assertEqual(phases, [
            VoicePhase.IDLE, VoicePhase.RECORDING, VoicePhase.PROCESSING,
            VoicePhase.CONFIRMING, VoicePhase.SPEAKING, VoicePhase.IDLE,
        ])

    def test_real_handle_speaking_and_done_emits_idle(self):
        phases = []
        engine = VoiceEngine(SimpleNamespace(settings=SimpleNamespace()),
                             phase_listener=phases.append)
        engine.phase = VoicePhase.PROCESSING
        self.assertTrue(engine._handle("speaking"))
        self.assertEqual(engine.phase, VoicePhase.SPEAKING)
        self.assertTrue(engine._handle("done", engine._cancel))
        self.assertEqual(engine.phase, VoicePhase.IDLE)
        self.assertEqual(phases[-3:], [
            VoicePhase.PROCESSING, VoicePhase.SPEAKING, VoicePhase.IDLE,
        ])

    def test_broken_display_listener_cannot_stop_voice(self):
        def disconnected(_phase):
            raise OSError("UI disconnected")
        engine = VoiceEngine(SimpleNamespace(settings=SimpleNamespace()),
                             phase_listener=disconnected)
        engine.phase = VoicePhase.RECORDING
        engine.phase = VoicePhase.IDLE
        self.assertEqual(engine.phase, VoicePhase.IDLE)

    def test_default_voice_path_has_no_visual_observer(self):
        engine = VoiceEngine(SimpleNamespace(settings=SimpleNamespace()))
        self.assertIsNone(engine._phase_listener)
        engine.phase = VoicePhase.PROCESSING
        self.assertEqual(engine.phase, VoicePhase.PROCESSING)


class VisualFeedTests(unittest.TestCase):
    def make_feed(self):
        """Use fake process; no .NET, network, display or microphone required."""
        feed = VisualVoiceFeed.__new__(VisualVoiceFeed)
        feed._closed = False
        feed._sequence = 0
        feed._messages = queue.Queue(maxsize=16)
        feed._process = SimpleNamespace(poll=lambda: None)
        return feed

    def test_events_contain_only_phase_and_correlation_id(self):
        feed = self.make_feed()
        feed.publish(VoicePhase.RECORDING)
        feed.publish("speaking")
        rows = [json.loads(feed._messages.get_nowait()) for _ in range(2)]
        self.assertEqual([r["payload"]["phase"] for r in rows],
                         ["recording", "speaking"])
        self.assertEqual([r["type"] for r in rows],
                         ["voice.phase", "voice.phase"])
        self.assertEqual([r["request_id"] for r in rows],
                         ["voice-1", "voice-2"])
        self.assertEqual(set(rows[0]), {"version", "type", "request_id", "payload"})
        self.assertEqual(set(rows[0]["payload"]), {"phase"})
        self.assertNotIn("transcript", json.dumps(rows))

    def test_invalid_states_do_not_reach_gui(self):
        feed = self.make_feed()
        for value in (None, {"phase": "recording"}, "tool.execute",
                      "camera.read", "delete", True, "recording\nhello"):
            feed.publish(value)
        self.assertTrue(feed._messages.empty())

    def test_queue_is_bounded_and_keeps_most_recent_status(self):
        feed = self.make_feed()
        for i in range(40):
            feed.publish("recording" if i % 2 else "idle")
        self.assertLessEqual(feed._messages.qsize(), 16)
        rows = [json.loads(feed._messages.get_nowait())
                for _ in range(feed._messages.qsize())]
        self.assertEqual(rows[-1]["request_id"], "voice-40")
        self.assertEqual(rows[-1]["payload"]["phase"], "recording")

    def test_closed_or_terminated_child_gets_no_messages(self):
        feed = self.make_feed()
        feed._closed = True
        feed.publish("recording")
        self.assertTrue(feed._messages.empty())
        feed._closed = False
        feed._process = SimpleNamespace(poll=lambda: 0)
        feed.publish("speaking")
        self.assertTrue(feed._messages.empty())


if __name__ == "__main__":
    unittest.main()
