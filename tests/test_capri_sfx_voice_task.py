import json
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from satou.voice import capri_sfx as sfx

ROOT=Path(__file__).resolve().parents[1]

class VoiceTaskSfxTests(unittest.TestCase):
    def setUp(self):
        self.settings=SimpleNamespace(character_id="capri",companion_enabled=True)
        self.cancel=threading.Event()
    def test_disabled_defaults_and_live_file(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            (root/"config").mkdir()
            (root/"workspace/avatar").mkdir(parents=True)
            base=json.loads((ROOT/"config/capri-sfx.defaults.json").read_text())
            (root/"config/capri-sfx.defaults.json").write_text(json.dumps(base))
            self.assertIsNone(sfx.load_event(self.settings,"before-speech",root))
            base["enabled"]=True
            p=root/"workspace/avatar/capri-sfx.json"
            p.write_text(json.dumps(base))
            self.assertEqual(sfx.load_event(self.settings,"before-speech",root)[1],"random-blip")
            base["groups"]["Voice"]=False
            p.write_text(json.dumps(base))
            self.assertIsNone(sfx.load_event(self.settings,"before-speech",root))
            self.assertIsNone(sfx.load_event(self.settings,"face-smile",root))
            base["groups"]["Voice"]=True
            base["events"]["before-speech"]["sound"]="../bad"
            p.write_text(json.dumps(base))
            self.assertIsNone(sfx.load_event(self.settings,"before-speech",root))
    def test_one_preroll_before_first_chunk(self):
        seen=[]
        def player(path,cancel,on_speaking):
            seen.append(path)
            if on_speaking: on_speaking()
            return 1
        with patch.object(sfx,"play_effect",side_effect=lambda *a,**k:seen.append("blip")):
            play=sfx.speech_player(player,self.settings)
            play("first",self.cancel,lambda:seen.append("callback"))
            play("second",self.cancel)
        self.assertEqual(seen,["blip","first","callback","second"])
    def test_cancel_during_preroll_does_not_start_speech(self):
        with patch.object(sfx,"play_effect",side_effect=lambda *a,**k:self.cancel.set()):
            play=sfx.speech_player(lambda *a:self.fail("speech started"),self.settings)
            self.assertEqual(play("first",self.cancel),0)
    def test_task_cue_rechecks_owner(self):
        engine=SimpleNamespace(_cancel=self.cancel,settings=self.settings,_confirmation_worker=None)
        with patch.object(sfx,"play_effect",return_value=True) as play:
            self.assertFalse(sfx.task_cue(engine,self.settings,"task-execute",self.cancel,lambda:False))
            play.assert_not_called()
            self.assertTrue(sfx.task_cue(engine,self.settings,"task-execute",self.cancel))
            self.cancel.set()
            self.assertFalse(sfx.task_cue(engine,self.settings,"task-complete",self.cancel))
            self.assertEqual(play.call_count,1)
    def test_task_cue_skips_active_confirmation(self):
        engine=SimpleNamespace(_cancel=self.cancel,settings=self.settings,
                               _confirmation_worker=SimpleNamespace(is_alive=lambda:True))
        with patch.object(sfx,"play_effect") as play:
            self.assertFalse(sfx.task_cue(engine,self.settings,"task-prepare",self.cancel))
            play.assert_not_called()
