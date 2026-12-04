import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from threading import Event
from unittest.mock import patch

from satou.voice.aie_headpat_audio import (
    PHRASES, validate_packet, mode_allows, read_mode, cache_path, speak_reaction, reaction_settings,
)

class HeadPatAudioTests(unittest.TestCase):
    def packet(self, cue="reject-0"):
        return {"version": 1, "type": "avatar.headpat.voice",
                "request_id": "pat-" + "a"*32, "payload": {"cue": cue}}

    def test_fixed_packets(self):
        for cue in PHRASES:
            self.assertEqual(validate_packet(json.dumps(self.packet(cue))),
                             ("pat-" + "a"*32, cue))

    def test_no_arbitrary_text(self):
        for cue in ["delete", "warning-3", "reject-4", {}, None, ["reject-0"]]:
            self.assertIsNone(validate_packet(json.dumps(self.packet(cue))))

    def test_strict_shape(self):
        data = self.packet()
        for bad in [{**data, "version": True}, {**data, "extra": "x"},
                    {**data, "request_id": "chat-x"},
                    {**data, "payload": {"cue": "reject-0", "text": "x"}}]:
            self.assertIsNone(validate_packet(json.dumps(bad)))
        self.assertIsNone(validate_packet(json.dumps(data).replace('"version": 1', '"version": 1, "version": 1')))
        self.assertIsNone(validate_packet("x"*513))

    def test_mode(self):
        self.assertFalse(mode_allows("off", "reject-0"))
        self.assertTrue(mode_allows("reject", "reject-0"))
        self.assertFalse(mode_allows("reject", "warning-0"))
        self.assertTrue(mode_allows("all", "warning-0"))
        self.assertFalse(mode_allows("all", "arbitrary"))

    def test_local_preferences(self):
        with tempfile.TemporaryDirectory() as root:
            p = Path(root)/"workspace"/"avatar"/"capri-headpat-voice-v1.txt"
            self.assertEqual(read_mode(root), "off")
            p.parent.mkdir(parents=True)
            for data, expected in [(b"all", "all"), (b"reject", "reject"),
                                   (b"off", "off"), (b"all\n", "off"), (b"allxxxxxx", "off")]:
                p.write_bytes(data)
                self.assertEqual(read_mode(root), expected)

    def test_cache_finite_and_capri_only(self):
        settings = SimpleNamespace(character_id="capri", tts_backend="supertonic")
        with patch("satou.voice.runtime_style.preset_for", return_value=None):
            self.assertIsNone(cache_path("arbitrary", settings, root=Path("cache")))
            p = cache_path("reject-0", settings, root=Path("cache"))
            self.assertEqual(p, cache_path("reject-0", settings, root=Path("cache")))
            self.assertNotEqual(p, cache_path("reject-1", settings, root=Path("cache")))
            settings.supertonic_steps = 7
            self.assertNotEqual(p, cache_path("reject-0", settings, root=Path("cache")))
            settings.character_id = "satou"
            self.assertIsNone(cache_path("reject-0", settings, root=Path("cache")))

    def test_cancel_and_live_off(self):
        cancel = Event()
        cancel.set()
        with patch("satou.voice.aie_headpat_audio.read_mode", return_value="all") as read:
            self.assertFalse(speak_reaction("reject-0", None, cancel))
            read.assert_not_called()
        cancel.clear()
        with patch("satou.voice.aie_headpat_audio.read_mode", return_value="off"):
            self.assertFalse(speak_reaction("reject-0", None, cancel))

    def test_reaction_speed_is_local_and_bounded(self):
        settings = SimpleNamespace(character_id="capri", tts_backend="supertonic",
                                   supertonic_speed=1.0, capri_emotional_voice_mode="expressive")
        self.assertLess(reaction_settings("warning-0", settings).supertonic_speed, 1.0)
        self.assertLess(reaction_settings("warning-2", settings).supertonic_speed, 1.0)
        self.assertEqual(settings.supertonic_speed, 1.0)
        settings.supertonic_speed = 1.5
        self.assertEqual(reaction_settings("reject-2", settings).supertonic_speed, 1.5)
        settings.capri_emotional_voice_mode = "off"
        self.assertEqual(reaction_settings("warning-0", settings).supertonic_speed, 1.5)
        self.assertEqual(reaction_settings("warning-0", settings).headpat_tail_pad_ms, 250)

    def test_short_rejection_quality_override(self):
        settings = SimpleNamespace(character_id="capri", tts_backend="supertonic",
                                   supertonic_steps=6, supertonic_speed=1.0)
        tuned = reaction_settings("reject-1", settings)
        self.assertEqual(tuned.supertonic_steps, 7)
        self.assertLess(tuned.supertonic_speed, settings.supertonic_speed)
        self.assertEqual(settings.supertonic_steps, 6)
        self.assertEqual(reaction_settings("reject-0", settings).supertonic_steps, 6)
        settings.capri_supertonic_step_experiment = "6"
        self.assertEqual(reaction_settings("reject-1", settings).supertonic_steps, 6)

    def test_warning_quality_and_selective_cache_revision(self):
        cfg = SimpleNamespace(character_id="capri", tts_backend="supertonic",
                              supertonic_steps=6, supertonic_speed=1.0)
        tuned = reaction_settings("warning-2", cfg)
        self.assertEqual(tuned.supertonic_steps, 8)
        self.assertEqual(tuned.supertonic_speed, .94)
        self.assertEqual(cfg.supertonic_steps, 6)
        self.assertEqual(reaction_settings("reject-1", cfg).supertonic_steps, 7)
        self.assertEqual(reaction_settings("warning-0", cfg).supertonic_steps, 6)
        self.assertEqual(cache_path("warning-2", cfg).parent.name, "v4")
        self.assertEqual(cache_path("reject-1", cfg).parent.name, "v3")
        cfg.supertonic_steps = 8
        cfg.capri_supertonic_step_experiment = "6"
        self.assertEqual(reaction_settings("warning-2", cfg).capri_supertonic_step_experiment, "6")

    def test_padded_cached_audio_is_not_padded_twice_or_global(self):
        import wave
        from satou.voice.tts import speak
        cfg = SimpleNamespace(character_id="capri", tts_backend="supertonic",
                              supertonic_steps=6, supertonic_speed=1.0,
                              voice_studio_enabled=False, profile=False)
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            original = b"\x01\x00" * 1600
            def synth(text, cfg, cancel, *, on_speaking=None, player=None,
                      progressive_override=None):
                source = folder / "generated.wav"
                with wave.open(str(source), "wb") as output:
                    output.setnchannels(1)
                    output.setsampwidth(2)
                    output.setframerate(16000)
                    output.writeframes(original)
                player(source, cancel, on_speaking)
            played = []
            def play(path, *_):
                with wave.open(str(path), "rb") as audio:
                    played.append(audio.readframes(audio.getnframes()))
                return 0.0
            with patch("satou.voice.supertonic_backend.speak_supertonic", side_effect=synth) as worker, \
                 patch("satou.voice.tts._play_file", side_effect=play):
                reaction = reaction_settings("reject-1", cfg)
                path = folder / "reaction.wav"
                speak(PHRASES["reject-1"], reaction, Event(), cache_path=path)
                speak(PHRASES["reject-1"], reaction, Event(), cache_path=path)
                speak("Dialog biasa.", cfg, Event(), cache_path=folder / "normal.wav")
                self.assertEqual(worker.call_count, 2)
            self.assertEqual(played[0], original + bytes(8000))
            self.assertEqual(played[1], played[0])
            self.assertEqual(played[2], original)

    def test_cache_key_uses_effective_experiment_steps(self):
        cfg = SimpleNamespace(character_id="capri", tts_backend="supertonic",
                              supertonic_steps=8, capri_supertonic_step_experiment="off")
        root = Path("cache")
        baseline = cache_path("reject-0", cfg, root=root)
        cfg.capri_supertonic_step_experiment = "6"
        self.assertNotEqual(cache_path("reject-0", cfg, root=root), baseline)

    def test_mode_rechecked_before_speech(self):
        with patch("satou.voice.aie_headpat_audio.read_mode", side_effect=["all", "off"]), \
             patch("satou.voice.aie_headpat_audio.cache_path", return_value=Path("fixed.wav")), \
             patch("satou.voice.audio_cache_store.valid_wav", return_value=True), \
             patch("satou.voice.tts.speak") as speak:
            self.assertFalse(speak_reaction("reject-1", None, Event()))
            speak.assert_not_called()

    def test_speech_uses_fixed_text(self):
        with patch("satou.voice.aie_headpat_audio.read_mode", return_value="all"), \
             patch("satou.voice.aie_headpat_audio.cache_path", return_value=Path("fixed.wav")), \
             patch("satou.voice.audio_cache_store.valid_wav", return_value=True), \
             patch("satou.voice.tts.speak") as speak:
            cancel = Event()
            self.assertTrue(speak_reaction("reject-1", None, cancel))
            speak.assert_called_once_with(PHRASES["reject-1"], None, cancel,
                                          on_speaking=None, cache_path=Path("fixed.wav"))

class HeadPatOwnerGateTests(unittest.TestCase):
    def fake(self):
        from satou.voice.engine import VoicePhase
        import queue
        feed = SimpleNamespace(_closed=False)
        return SimpleNamespace(
            _visual_feed=feed, _voice_ready=True, _workspace_idle=lambda: True,
            settings=SimpleNamespace(character_id="capri", tts_backend="supertonic", companion_enabled=True),
            _managed_gesture_session=SimpleNamespace(session_id=None),
            _gesture_mic_adapter=SimpleNamespace(owner=None),
            _pc_session=SimpleNamespace(state="off"),
            phase=VoicePhase.IDLE, events=queue.Queue(),
        )
    def start(self, engine, cue="reject-0", age=0.1, ident="pat-"+"a"*32, feed=None):
        import time
        from satou.voice.engine import VoiceEngine
        return VoiceEngine._start_headpat_voice(engine, (
            ident, cue, time.monotonic()-age, engine._visual_feed if feed is None else feed))

    def test_owner_starts_one_worker(self):
        from satou.voice.engine import VoicePhase
        engine = self.fake()
        with patch("satou.voice.aie_headpat_audio.read_mode", return_value="reject"), \
             patch("satou.voice.engine.threading.Thread") as thread:
            self.start(engine)
            self.assertEqual(engine.phase, VoicePhase.PROCESSING)
            self.assertIs(engine._cancel, engine._headpat_voice_cancel)
            thread.return_value.start.assert_called_once()
            self.start(engine)
            thread.assert_called_once()

    def test_owner_drops_busy_stale_untrusted_and_disabled(self):
        with patch("satou.voice.aie_headpat_audio.read_mode", return_value="reject"), \
             patch("satou.voice.engine.threading.Thread") as thread:
            engine = self.fake()
            self.start(engine, age=2)
            self.start(engine, ident="bad")
            self.start(engine, cue="warning-0")
            self.start(engine, feed=SimpleNamespace(_closed=False))
            engine._workspace_idle = lambda: False
            self.start(engine)
            engine._workspace_idle = lambda: True
            engine._pc_session.state = "read_only"
            self.start(engine)
            engine._pc_session.state = "off"
            engine._managed_gesture_session.session_id = "active"
            self.start(engine)
            engine._managed_gesture_session.session_id = None
            engine._capri_local_tool_pending = object()
            self.start(engine)
            thread.assert_not_called()

    def test_owner_rejects_satou(self):
        engine = self.fake()
        engine.settings.character_id = "satou"
        with patch("satou.voice.aie_headpat_audio.read_mode", return_value="all"), \
             patch("satou.voice.engine.threading.Thread") as thread:
            self.start(engine)
            thread.assert_not_called()

if __name__ == "__main__":
    unittest.main()
