"""Consolidated H36 suite: deterministic mocked CLI, consent and catalog QA."""
import json
import os
from pathlib import Path
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from satou.tools.agent_desktop_suite_catalog_h36 import SPECS, GROUPS, VERSION as SUITE_VERSION, PREFIX, classify, request, explanation
from satou.tools.agent_desktop_suite_adapter_h36 import Adapter, dispatch, validate_intent, execute, Failure, validated_result
from satou.tools.capri_local_tool_consent_h36c7b import MODE, TERMS, VERSION, GRANTS, granted, request_granted
from satou.voice.capri_local_tool_routing_h36c7b import route_intent
from satou.voice.capri_desktop_suite_voice_h36 import respond
from satou.memory.store import MemoryStore


class CatalogTests(unittest.TestCase):
    def test_all_catalog_examples_parse_and_validate(self):
        self.assertEqual(len(SPECS), 46)
        for tool, spec in SPECS.items():
            with self.subTest(tool=tool):
                intent = classify(spec.example)
                self.assertIsNotNone(intent)
                self.assertEqual(intent.tool_id, tool)
                self.assertTrue(validate_intent(intent))
                self.assertIn(tool, explanation(tool))
                self.assertIn(spec.group, GROUPS)

    def test_negative_and_unknown_commands(self):
        for text in ("jangan buka kalkulator", "hapus semua file", "buka cmd.exe",
                     "buka kalkulator lalu hapus file", "tekan alt+f4 di Notepad"):
            self.assertIsNone(classify(text), text)

    def test_recommendation_is_not_execution(self):
        intent, suggestion = route_intent("Tool apa yang cocok untuk membaca isi Notepad?")
        self.assertEqual(intent.tool_id, "agent_desktop_read_notepad")
        self.assertTrue(suggestion)

    def test_unreviewed_voice_no_execution(self):
        with patch("satou.voice.capri_desktop_suite_voice_h36.execute") as run:
            self.assertIsNone(respond(None, ("run", classify("Buka kalkulator")), threading.Event(), confirmed=False, feed=None))
        run.assert_not_called()


class ConsentTests(unittest.TestCase):
    def test_independent_grants_live_revoke_and_sequence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            settings = SimpleNamespace(character_id="capri", assistant_enabled=True,
                capri_agent_desktop_tools_enabled=True, capri_local_tool_mode="auto",
                capri_local_tool_terms=VERSION, capri_local_tool_system=True, workspace=root,
                **{"capri_suite_"+g: SUITE_VERSION for g in GROUPS})
            values = {MODE:"auto", TERMS:VERSION, **{k:"true" for k,_ in GRANTS.values()}}
            def save():
                (root/".env").write_text("\n".join(k+"="+v for k,v in values.items()), encoding="utf-8")
            save()
            self.assertTrue(granted(settings,"system_status",root=root))
            self.assertFalse(granted(settings,"agent_desktop_list_apps",root=root))
            for group in GROUPS:
                values[PREFIX+GROUPS[group][0]] = SUITE_VERSION
            save()
            for tool in SPECS:
                self.assertTrue(granted(settings,tool,root=root),tool)
            seq = classify("Buka kalkulator lalu lihat UI kalkulator")
            self.assertTrue(request_granted(settings,seq,root=root))
            values[PREFIX+"OBSERVE"]="off"
            save()
            self.assertFalse(request_granted(settings,seq,root=root))
            self.assertTrue(granted(settings,"agent_desktop_launch",root=root))

    def test_real_sqlite_audit_all_fixed_ids(self):
        with tempfile.TemporaryDirectory() as tmp:
            store=MemoryStore(Path(tmp)/"audit.sqlite",character_id="capri")
            for tool in (*SPECS,"agent_desktop_inventory"):
                store.audit_tool(tool,"approved")
            with store.connect() as db:
                self.assertEqual(db.execute("SELECT count(*) FROM tool_audit").fetchone()[0],47)


class FakeCLI:
    def __init__(self):
        self.calls=[]
        self.app="notepad.exe"
        self.delivery="delivered_verified"
        self.ambiguous=False
        self.wrong_ref=False

    def __call__(self, argv, **kwargs):
        self.calls.append((argv,kwargs))
        cmd=argv[2] if argv[1]=="--headed" else argv[1]
        row={"id":"w-9","app_name":self.app,"pid":9,"title":"Synthetic",
             "is_focused":True,"is_minimized":False,"is_maximized":True,
             "bounds":{"x":100,"y":100,"width":800,"height":600}}
        nodes=[{"ref_id":"@s:e1","role":"edit","name":"Text Editor"},
               {"ref_id":"@s:e2","role":"button","name":"One"},
               {"ref_id":"@s:e3","role":"checkbox","name":"Word Wrap"}]
        data={"disposition":{"delivery":self.delivery}}
        if cmd=="list-windows":
            data=[row,row] if self.ambiguous else [row]
        elif cmd=="list-apps":
            data=[{"name":self.app,"pid":9}]
        elif cmd=="list-displays":
            data=[{"id":"display-1"}]
        elif cmd=="snapshot":
            data={"complete":True,"window":{"id":"w-9"},"tree":{"children":nodes}}
        elif cmd=="get":
            data={"ref":"@s:e9" if self.wrong_ref else "@s:e1","property":"text","value":"Synthetic text"}
        elif cmd=="clipboard-get":
            data={"type":"text","found":True,"text":"Synthetic clipboard"}
        elif cmd=="list-notifications":
            data=[{"index":1,"app_name":"Calculator","title":"Test","body":"Synthetic"}]
        elif cmd=="launch":
            data={"app":"calculator","pid":10}
        elif cmd=="version":
            data={"version":"1.3.1"}
        elif cmd=="permissions":
            data={"accessibility":{"state":"granted"}}
        elif cmd=="screenshot":
            Path(argv[-1]).write_bytes(b"\x89PNG\r\n\x1a\n")
        return SimpleNamespace(returncode=0,stdout=json.dumps(
            {"version":"2.6","command":cmd,"ok":True,"data":data}))


class AdapterTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.fake=FakeCLI()
        self.adapter=Adapter("fake-agent-desktop",self.root,lambda:True,self.fake)

    def run_intent(self,text):
        return dispatch(self.adapter,classify(text),self.root)

    def test_discovery_observation_and_identity(self):
        self.assertIn("notepad.exe",self.run_intent("Aplikasi apa saja yang terbuka?")["message"])
        self.assertIn("Synthetic",self.run_intent("Jendela apa yang aktif?")["message"])
        self.assertIn("Synthetic text",self.run_intent("Baca isi Notepad")["message"])
        self.fake.wrong_ref=True
        with self.assertRaises(Failure):
            self.run_intent("Baca isi Notepad")
        self.fake.ambiguous=True
        with self.assertRaises(Failure):
            self.run_intent("Fokus ke Notepad")

    def test_action_verified_and_uncertain(self):
        self.assertEqual(self.run_intent('Tulis di Notepad: "Halo Capri"')["reason"],"verified")
        self.assertEqual(self.run_intent("Fokus ke Notepad")["reason"],"verified")
        self.fake.delivery="delivered_unverified"
        self.assertEqual(self.run_intent('Tulis di Notepad: "Halo Capri"')["reason"],"unverified")

    def test_physical_input_guard(self):
        self.fake.app="calc.exe"
        with patch("satou.tools.agent_desktop_suite_adapter_h36.physical_state",side_effect=[(42,False),(43,False)]):
            with self.assertRaises(Failure) as ctx:
                self.run_intent('Klik ganda "One" di kalkulator')
        self.assertEqual(ctx.exception.reason,"user_input")
        self.assertFalse(any("double-click" in argv for argv,_ in self.fake.calls))

    def test_clipboard_notifications_capture_and_environment(self):
        with patch.dict(os.environ,{"GROQ_API_KEY":"synthetic-secret"}):
            self.assertIn("Synthetic clipboard",self.run_intent("Baca clipboard")["message"])
        self.assertIn("Synthetic",self.run_intent("Baca notifikasi")["message"])
        self.assertTrue(self.run_intent("Screenshot Notepad")["ok"])
        self.assertEqual(len(list((self.root/"capri-captures").glob("*.png"))),1)
        for _,kwargs in self.fake.calls:
            self.assertFalse(kwargs["shell"])
            self.assertNotIn("GROQ_API_KEY",kwargs["env"])

    def test_sequence_stops_on_uncertain_action(self):
        self.fake.delivery="delivered_unverified"
        seq=classify('Tulis di Notepad: "Halo" lalu baca isi Notepad')
        with patch("satou.control.desktop_input_lock_g7.run_with_input_lock",side_effect=lambda f:f()):
            out=execute(seq,self.root,lambda:True,locate=lambda _: "fake-cli",runner=self.fake,platform="win32")
        self.assertFalse(out["ok"])
        self.assertEqual(out["reason"],"sequence_stopped")
        self.assertFalse(any("get" in argv for argv,_ in self.fake.calls))
        self.assertIsNotNone(validated_result(out))


if __name__=="__main__":
    unittest.main()
