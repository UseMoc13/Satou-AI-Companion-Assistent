"""Fixed action feedback and persistent audio routing, without native playback."""
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch

from satou.tools.ciae_action_feedback import (
    format_action,app_phrases,browser_phrases,CACHEABLE,varied,LINK_PHRASES,
)
from satou.tools.agent_desktop_suite_catalog_h36 import (
    REGISTERED_LAUNCH_TOOL,BROWSER_TOOL,classify_registered,classify_browser,
)
from satou.voice.ciae_action_audio import action_cache_path,speak_action


class ActionAudioTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.settings=SimpleNamespace(character_id="capri",tts_backend="supertonic",
                                      supertonic_steps=6,voice_studio_enabled=False)
        self.cancel=threading.Event()
        self.message=app_phrases("Discord","sent")[0]

    def test_no_consecutive_repeat(self):
        pool=app_phrases("Discord","sent")
        results=[varied(pool) for _ in range(40)]
        self.assertTrue(all(a!=b for a,b in zip(results,results[1:])))
        self.assertGreaterEqual(len(set(results)),2)

    def test_unverified_acknowledgements_do_not_claim_window_or_page(self):
        for tool,intent in (
            (REGISTERED_LAUNCH_TOOL,classify_registered("Buka Discord")),
            (BROWSER_TOOL,classify_browser("Cari private query di YouTube di Firefox"))):
            for index in range(4):
                result=format_action(tool,{"ok":True,"reason":"unverified","message":"fixture"},
                                     intent,choose=lambda items:items[index])
                self.assertIn(result,CACHEABLE)
                self.assertNotIn("Belum kucek",result)
                self.assertNotIn("sudah terbuka",result)
                self.assertNotIn("private query",result)

    def test_custom_alias_and_website_do_not_enter_cache(self):
        intent=classify_registered("Buka secret project")
        for detail in ("fixture","Link sudah dikirim ke browser. Halaman belum kucek."):
            result=format_action(REGISTERED_LAUNCH_TOOL,{"ok":True,"reason":"unverified","message":detail},
                                 intent,choose=lambda items:items[0])
            self.assertNotIn("secret project",result)
            self.assertIn(result,CACHEABLE)

    def test_path_stable_across_sessions_and_voice_config_changes_key(self):
        a=action_cache_path(REGISTERED_LAUNCH_TOOL,self.message,self.settings,root=self.root)
        b=action_cache_path(REGISTERED_LAUNCH_TOOL,self.message,self.settings,root=self.root)
        self.assertEqual(a,b)
        self.assertEqual(a.parent,self.root)
        self.settings.supertonic_steps=7
        self.assertNotEqual(a,action_cache_path(REGISTERED_LAUNCH_TOOL,self.message,self.settings,root=self.root))

    def test_no_arbitrary_text_other_tools_or_character(self):
        self.assertIsNone(action_cache_path(REGISTERED_LAUNCH_TOOL,"private user text",self.settings,root=self.root))
        self.assertIsNone(action_cache_path("agent_desktop_read_notepad",self.message,self.settings,root=self.root))
        self.settings.character_id="satou"
        self.assertIsNone(action_cache_path(REGISTERED_LAUNCH_TOOL,self.message,self.settings,root=self.root))

    def test_cache_route_passes_same_path_and_speaking_callback(self):
        path=self.root/"fixed.wav"
        ready=Mock()
        def fake(text,settings,cancel,on_speaking=None,*,cache_path=None):
            self.assertEqual(cache_path,path)
            self.assertEqual(text,self.message)
            on_speaking()
        with patch("satou.voice.ciae_action_audio.action_cache_path",return_value=path), \
             patch("satou.voice.tts.speak",side_effect=fake) as synth:
            for _ in range(2):
                self.assertTrue(speak_action(REGISTERED_LAUNCH_TOOL,self.message,self.settings,
                                             self.cancel,on_speaking=ready))
        self.assertEqual(synth.call_count,2)
        self.assertEqual(ready.call_count,2)

    def test_cancel_and_uncacheable_fallback(self):
        with patch("satou.voice.tts.speak") as synth:
            self.assertFalse(speak_action(REGISTERED_LAUNCH_TOOL,"private",self.settings,self.cancel))
            self.cancel.set()
            self.assertTrue(speak_action(REGISTERED_LAUNCH_TOOL,self.message,self.settings,self.cancel))
            synth.assert_not_called()


if __name__=="__main__":
    unittest.main()
