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
            self.assertEqual(sfx.load_event(self.settings,"before-speech",root)[1],"capri_blip_2")
            base["groups"]["Voice"]=False
            p.write_text(json.dumps(base))
            self.assertIsNone(sfx.load_event(self.settings,"before-speech",root))
            self.assertIsNone(sfx.load_event(self.settings,"face-smile",root))
            base["groups"]["Voice"]=True
            base["events"]["before-speech"]["sound"]="../bad"
            p.write_text(json.dumps(base))
            self.assertIsNone(sfx.load_event(self.settings,"before-speech",root))

    def test_default_sfx_has_distinct_group_signatures(self):
        defaults=json.loads((ROOT/"config/capri-sfx.defaults.json").read_text())
        events=defaults["events"]
        group_events={
            "Transformation":[k for k in events if k in {
                "avatar-appear","avatar-vanish","teleport-appear","teleport-vanish",
                "mode-appear","mode-vanish","possession-appear","possession-vanish"}],
            "Body":["sit","lay","landing","hop","dance","sleep","wake","drag","drop"],
            "Floating Face":[k for k in events if k.startswith("face-")],
            "Interaction":["headpat-start","headpat-accept","headpat-reject","avatar-click","menu-open","menu-hover","chat-open","recommendation"],
            "Mischief":["glitch","clone-appear","clone-vanish","fake-cursor-appear","fake-cursor-vanish","peek","cursor-chase","explore"],
            "Voice":["before-speech","startup-speech","random-speech","mic-start","mic-end","confirmation"],
            "Task":["task-prepare","task-execute","task-step","task-complete","task-read","task-screenshot","task-ocr","task-find","gesture-start"],
        }
        signatures={}
        for group,ids in group_events.items():
            cues={events[event]["sound"] for event in ids}
            self.assertTrue(cues,group)
            if group=="Transformation":
                self.assertEqual(cues,{"capri_appear","capri_vanish"})
            else:
                self.assertEqual(len(cues),1,group)
                signatures[group]=next(iter(cues))
        self.assertEqual(len(set(signatures.values())),len(signatures))
        self.assertNotIn("random-blip",{event["sound"] for event in events.values()})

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

    def test_bolt_requires_verified_receipt(self):
        engine=SimpleNamespace(_cancel=self.cancel,settings=self.settings,_confirmation_worker=None)
        tool="agent_desktop_launch"
        with patch.object(sfx,"play_effect",return_value=True) as play:
            for data in (None, {"ok":True,"reason":"unverified","message":"sent"},
                         {"ok":False,"reason":"timeout","message":"failed"},
                         {"ok":True,"reason":"verified","message":"opened","extra":1}):
                sfx.task_result_cues(engine,self.settings,tool,data,self.cancel)
            play.assert_not_called()
            sfx.task_result_cues(engine,self.settings,tool,{"ok":True,"reason":"verified","message":"opened"},self.cancel)
            self.assertEqual([a.args[1] for a in play.call_args_list],["task-execute","task-complete"])
            self.cancel.set()
            sfx.task_result_cues(engine,self.settings,tool,{"ok":True,"reason":"verified","message":"opened"},self.cancel)
            self.assertEqual(play.call_count,2)
    def test_bolt_after_executor_returns(self):
        from satou.voice import capri_local_tool_routing_h36c7b as routing
        from unittest.mock import Mock
        seen=[]
        feed=Mock()
        engine=SimpleNamespace(_cancel=self.cancel,settings=self.settings,
                               _confirmation_worker=None,events=Mock())
        engine._speak_gui_answer=lambda *a,**k:seen.append("spoken start")
        def execute(*a,**k):
            seen.append("dispatch")
            self.assertEqual(seen,["task-prepare","spoken start","dispatch"])
            seen.append("window verified")
            return {"ok":True,"reason":"verified","message":"opened"}
        with patch.object(routing,"execute",side_effect=execute), \
             patch.object(routing,"_available",return_value=True), \
             patch.object(routing,"granted",return_value=True), \
             patch.object(sfx,"play_effect",side_effect=lambda settings,event,*a,**k:seen.append(event)):
            routing._worker(engine,"chat-x","agent_desktop_launch",self.cancel,feed,self.settings)
        self.assertEqual(seen,["task-prepare","spoken start","dispatch","window verified","task-execute","task-complete"])
    def test_read_success_and_unverified_browser(self):
        engine=SimpleNamespace(_cancel=self.cancel,settings=self.settings,_confirmation_worker=None)
        with patch.object(sfx,"play_effect",return_value=True) as play:
            sfx.task_result_cues(engine,self.settings,"agent_desktop_browser_navigate",
                                 {"ok":True,"reason":"unverified","message":"sent"},self.cancel)
            play.assert_not_called()
            sfx.task_result_cues(engine,self.settings,"system_status",
                                 {"os":"Windows","release":"11","architecture":"AMD64","python":"3.12.4"},self.cancel)
            self.assertEqual([a.args[1] for a in play.call_args_list],["task-execute"])

    def test_visible_window_cue_not_repeated_on_final_receipt(self):
        engine=SimpleNamespace(_cancel=self.cancel,settings=self.settings,_confirmation_worker=None)
        with patch.object(sfx,"play_effect",return_value=True) as play:
            appearance=sfx.LaunchAppearanceCue(engine,self.settings,self.cancel,lambda:True)
            appearance()
            appearance()
            sfx.task_result_cues(engine,self.settings,"agent_desktop_launch",
                {"ok":True,"reason":"verified","message":"opened"},self.cancel,appearance=appearance)
            self.assertEqual([a.args[1] for a in play.call_args_list],["task-execute","task-complete"])
    def test_builtin_observation_allowlist(self):
        from satou.tools.ciae_window_observation import builtin_image_matches
        def match(path):
            return builtin_image_matches("notepad",path,windows=r"C:\Windows",program_files=r"C:\Program Files")
        self.assertTrue(match(r"C:\Windows\System32\notepad.exe"))
        self.assertTrue(match(r"C:\Program Files\WindowsApps\Microsoft.WindowsNotepad_11.1.2.0_x64__8wekyb3d8bbwe\Notepad\Notepad.exe"))
        self.assertFalse(match(r"C:\Users\Public\notepad.exe"))
        self.assertFalse(match(r"C:\Program Files\WindowsApps\Other_11.1.2.0_x64__8wekyb3d8bbwe\Notepad.exe"))
    def test_early_observer_during_blocking_launch(self):
        from satou.tools.ciae_launch_sfx_observer import observe_launch
        seen=threading.Event()
        count=[0]
        def probe(app):
            count[0]+=1
            return count[0]>1
        with observe_launch("notepad",authorize=lambda:True,on_visible=seen.set,probe=probe):
            self.assertTrue(seen.wait(1))
        self.assertEqual(count[0],2)
    def test_observer_skips_existing_and_denied(self):
        from satou.tools.ciae_launch_sfx_observer import observe_launch
        for allowed,baseline in ((True,True),(False,False),(True,None)):
            seen=threading.Event()
            with observe_launch("notepad",authorize=lambda:allowed,on_visible=seen.set,probe=lambda app:baseline):
                pass
            self.assertFalse(seen.is_set())

    def test_specific_result_cue_replaces_generic_when_played(self):
        engine=SimpleNamespace(_cancel=self.cancel,settings=self.settings,_confirmation_worker=None)
        data={"ok":True,"reason":"ok","message":"capture"}
        with patch.object(sfx,"play_effect",return_value=True) as play:
            sfx.task_result_cues(engine,self.settings,"agent_desktop_screenshot",data,self.cancel)
            self.assertEqual([a.args[1] for a in play.call_args_list],["task-screenshot"])
        with patch.object(sfx,"play_effect",side_effect=[False,True]) as play:
            sfx.task_result_cues(engine,self.settings,"agent_desktop_screenshot",data,self.cancel)
            self.assertEqual([a.args[1] for a in play.call_args_list],["task-screenshot","task-execute"])
