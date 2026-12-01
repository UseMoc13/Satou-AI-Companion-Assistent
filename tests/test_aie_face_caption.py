import json
import unittest
from threading import Event
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.desktop_bridge.voice_feed import VisualVoiceFeed
from satou.voice.engine import VoiceEngine


class FaceCaptionTests(unittest.TestCase):
    def feed(self):
        feed = SimpleNamespace(_closed=False, _process=Mock(), _enqueue=Mock())
        feed._process.poll.return_value = None
        return feed

    def test_local_caption_packet_is_not_chat(self):
        feed = self.feed()
        VisualVoiceFeed.publish_face_caption(feed, "Halo!")
        packet = json.loads(feed._enqueue.call_args.args[0])
        self.assertEqual(packet, {"version": 1, "type": "voice.face.caption",
                                  "request_id": "face-caption", "payload": {"text": "Halo!"}})

    def test_caption_bounded_and_closed_feed(self):
        feed = self.feed()
        VisualVoiceFeed.publish_face_caption(feed, "a" * 13000)
        self.assertEqual(len(json.loads(feed._enqueue.call_args.args[0])["payload"]["text"]), 12000)
        feed._enqueue.reset_mock()
        feed._closed = True
        VisualVoiceFeed.publish_face_caption(feed, "Halo")
        feed._enqueue.assert_not_called()

    def test_invalid_text_and_exited_process(self):
        feed = self.feed()
        for value in (None, 1, "", ["text"]):
            VisualVoiceFeed.publish_face_caption(feed, value)
        feed._process.poll.return_value = 0
        VisualVoiceFeed.publish_face_caption(feed, "Halo")
        feed._enqueue.assert_not_called()

    def test_nonstream_caption_only_on_playback_once(self):
        engine = SimpleNamespace(settings=SimpleNamespace(character_id="capri"),
                                 _visual=Mock(), events=Mock())
        cancel = Event()
        def play(text, settings, cancelled, callback):
            engine._visual.assert_not_called()
            callback()
            callback()
            return "supertonic"
        with patch("satou.voice.tts.speak", side_effect=play):
            VoiceEngine._speak(engine, "**Halo!**", cancel)
        engine._visual.assert_called_once_with("publish_face_caption", "Halo!")

    def test_cancelled_and_non_capri_do_not_caption(self):
        for character, cancelled in (("capri", True), ("satou", False)):
            engine = SimpleNamespace(settings=SimpleNamespace(character_id=character),
                                     _visual=Mock(), events=Mock())
            cancel = Event()
            if cancelled:
                cancel.set()
            def play(text, settings, stopped, callback):
                callback()
                return "supertonic"
            with patch("satou.voice.tts.speak", side_effect=play):
                VoiceEngine._speak(engine, "Halo", cancel)
            engine._visual.assert_not_called()


if __name__ == "__main__":
    unittest.main()
