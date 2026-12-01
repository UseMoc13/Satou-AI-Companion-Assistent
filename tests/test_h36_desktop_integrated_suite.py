"""Consolidated H36 suite: deterministic mocked CLI, consent and catalog QA."""
import json
import io
from contextlib import redirect_stdout
import os
import subprocess
from pathlib import Path
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from satou.tools.agent_desktop_suite_catalog_h36 import SPECS, GROUPS, VERSION as SUITE_VERSION, PREFIX, classify, classify_browser, classify_registered, classify_registered_window, BROWSER_TOOL, REGISTERED_LAUNCH_TOOL, REGISTERED_WINDOW_TOOL, group_version, request, explanation
from satou.tools.agent_desktop_suite_adapter_h36 import Adapter, dispatch, validate_intent, execute, Failure, validated_result
from satou.tools.capri_local_tool_consent_h36c7b import MODE, TERMS, VERSION, GRANTS, granted, request_granted
from satou.voice.capri_local_tool_routing_h36c7b import route_intent, spoken_result
from satou.voice.capri_desktop_suite_voice_h36 import respond
from satou.memory.store import MemoryStore


class CatalogTests(unittest.TestCase):
    def test_all_catalog_examples_parse_and_validate(self):
        from satou.tools.ciae_task_plan import classify_plan, TOOL
        self.assertEqual(len(SPECS), 50)
        for tool, spec in SPECS.items():
            with self.subTest(tool=tool):
                intent = (classify_browser(spec.example) if tool == BROWSER_TOOL else
                          classify_registered(spec.example) if tool == REGISTERED_LAUNCH_TOOL else
                          classify_registered_window(spec.example) if tool == REGISTERED_WINDOW_TOOL else
                          classify_plan(spec.example) if tool == TOOL else classify(spec.example))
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
                **{"capri_suite_"+g: group_version(g) for g in GROUPS})
            values = {MODE:"auto", TERMS:VERSION, **{k:"true" for k,_ in GRANTS.values()}}
            def save():
                (root/".env").write_text("\n".join(k+"="+v for k,v in values.items()), encoding="utf-8")
            save()
            self.assertTrue(granted(settings,"system_status",root=root))
            self.assertFalse(granted(settings,"agent_desktop_list_apps",root=root))
            for group in GROUPS:
                values[PREFIX+GROUPS[group][0]] = group_version(group)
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
                self.assertEqual(db.execute("SELECT count(*) FROM tool_audit").fetchone()[0],51)


class FakeCLI:
    def __init__(self):
        self.calls=[]
        self.app="notepad.exe"
        self.delivery="delivered_verified"
        self.ambiguous=False
        self.wrong_ref=False
        self.apps_bad=False
        self.scoped_apps_missing=False
        self.inventory_missing=False
        self.surface_timeout=False
        self.surface_visible=False
        self.close_lands=True
        self.digit_lands=True
        self.calc_display="0"
        self.inventory_pid=9
        self.launch_timeout=False
        self.opened=True
        self.clipboard="Synthetic clipboard"

    def __call__(self, argv, **kwargs):
        self.calls.append((argv,kwargs))
        cmd=argv[2] if argv[1]=="--headed" else argv[1]
        row={"id":"w-9","app_name":self.app,"pid":9,"title":"Synthetic",
             "is_focused":True,"is_minimized":False,"is_maximized":True,
             "bounds":{"x":100,"y":100,"width":800,"height":600}}
        nodes=[{"ref_id":"@s:e1","role":"edit","name":"Text Editor"},
               {"ref_id":"@s:e2","role":"button","name":"One"},
               {"ref_id":"@s:e3","role":"checkbox","name":"Word Wrap"},
               {"ref_id":"@s:e4","role":"button","name":"Close Calculator"},
               {"ref_id":"@s:e5","role":"statictext","name":"Display is "+self.calc_display}]
        data={"disposition":{"delivery":self.delivery}}
        if cmd=="list-windows":
            data=([row,row] if self.ambiguous else [row]) if self.opened else []
        elif cmd=="list-apps":
            data={"unexpected": []} if self.apps_bad else {
                "apps":[{"name":self.app,"pid":self.inventory_pid}]
                if self.opened and not self.inventory_missing and not (self.scoped_apps_missing and "--app" in argv) else []}
        elif cmd=="list-displays":
            data=[{"id":"display-1"}]
        elif cmd=="snapshot":
            if "--surface" in argv and not self.surface_visible:
                return SimpleNamespace(returncode=1,stdout=json.dumps({"version":"2.6","command":cmd,"ok":False,"error":{"code":"WINDOW_NOT_FOUND"}}))
            data={"complete":True,"window":{"id":"w-9"},"tree":{"children":nodes}}
        elif cmd=="get":
            data={"ref":"@s:e9" if self.wrong_ref else "@s:e1","property":argv[-1],"value":"Synthetic text"}
        elif cmd=="clipboard-get":
            data={"type":"text","found":self.clipboard is not None,"text":self.clipboard} if self.clipboard is not None else {"type":"text","found":False}
        elif cmd=="clipboard-set":
            self.clipboard=kwargs["input"]
        elif cmd=="clipboard-clear":
            self.clipboard=None
        elif cmd=="list-notifications":
            data={"count":1,"notifications":[{"index":1,"app_name":"Calculator","title":"Test","body":"Synthetic"}]}
        elif cmd=="open-system-surface":
            if self.surface_timeout:
                return SimpleNamespace(returncode=1,stdout=json.dumps({"version":"2.6","command":cmd,"ok":False,"error":{"code":"TIMEOUT","details":{"kind":"shell_surface_not_opened"}}}))
            data={"surface":argv[-1],"window":{"id":"w-9"}}
        elif cmd=="launch":
            self.app="calc.exe"
            self.opened=True
            if self.launch_timeout:
                raise subprocess.TimeoutExpired(argv, 15)
            data={"app":"calculator","pid":10}
        elif cmd=="close-app":
            self.opened=False
        elif cmd=="click":
            if argv[-1]=="@s:e4" and self.close_lands:
                self.opened=False
            elif argv[-1]=="@s:e2" and self.digit_lands:
                self.calc_display="1"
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

    def test_cli_owns_private_state_initialization(self):
        state = self.root / "agent-state"
        self.assertFalse(state.exists())
        self.run_intent("Baca isi Notepad")
        for _, kwargs in self.fake.calls:
            self.assertEqual(Path(kwargs["env"]["AGENT_DESKTOP_HOME"]), state)
        # The adapter never precreates the private CLI root.
        self.assertFalse(state.exists())

    def test_error_diagnostic_never_prints_raw_message_or_details(self):
        def deny(argv, **kwargs):
            return SimpleNamespace(returncode=1,stdout=json.dumps({
                "version":"2.6","command":"snapshot","ok":False,
                "error":{"code":"INTERNAL","message":"private file DACL grants an untrusted principal SECRET_PATH",
                         "details":{"kind":"SECRET_CONTENT"}}}))
        self.adapter.runner=deny
        with redirect_stdout(io.StringIO()) as log:
            with self.assertRaises(Failure) as ctx:
                self.adapter.call("snapshot")
        self.assertEqual(ctx.exception.reason,"INTERNAL")
        self.assertIn("category=private_state",log.getvalue())
        self.assertIn("kind=other",log.getvalue())
        self.assertNotIn("SECRET",log.getvalue())

    def test_scoped_inventory_recovers_only_same_process(self):
        self.fake.app="calc.exe"
        self.fake.scoped_apps_missing=True
        self.fake.inventory_pid=10
        with self.assertRaises(Failure):
            self.run_intent("Tutup kalkulator")
        self.assertFalse(any("close-app" in argv for argv,_ in self.fake.calls))
        self.fake.inventory_pid=9
        self.assertEqual(self.run_intent("Tutup kalkulator")["reason"],"verified")
        self.assertEqual(sum("close-app" in argv for argv,_ in self.fake.calls),1)

    def test_scoped_snapshot_and_value_readback(self):
        self.assertIn("Synthetic text", self.run_intent("Baca isi Notepad")["message"])
        commands=[argv[1:] for argv,_ in self.fake.calls]
        self.assertIn(["snapshot","--app","notepad.exe","-i","--compact","--window-id","w-9"],commands)
        self.assertIn(["get","@s:e1","--property","value"],commands)

    def test_launch_timeout_observed_once(self):
        self.fake.opened=False
        self.fake.launch_timeout=True
        self.assertEqual(self.run_intent("Buka kalkulator")["reason"],"verified")
        self.assertEqual(sum(argv[1]=="launch" for argv,_ in self.fake.calls),1)
        self.assertEqual(self.run_intent("Buka kalkulator")["reason"],"verified")
        self.assertEqual(sum(argv[1]=="launch" for argv,_ in self.fake.calls),1)

    def test_launch_timeout_sequence_continues_after_verification(self):
        self.fake.opened=False
        self.fake.launch_timeout=True
        seq=classify("Buka kalkulator lalu lihat UI kalkulator")
        with patch("satou.control.desktop_input_lock_g7.run_with_input_lock",side_effect=lambda f:f()):
            out=execute(seq,self.root,lambda:True,locate=lambda _: "fake-cli",runner=self.fake,platform="win32")
        self.assertTrue(out["ok"])
        self.assertTrue(any("snapshot" in argv for argv,_ in self.fake.calls))
        self.assertEqual(sum("launch" in argv for argv,_ in self.fake.calls),1)

    def test_discovery_fallback_truthful(self):
        self.fake.apps_bad=True
        out=self.run_intent("Aplikasi apa saja yang terbuka?")
        self.assertTrue(out["ok"])
        self.assertIn("notepad.exe",out["message"])
        self.assertIn("bukan seluruh aplikasi GUI",out["message"])

    def test_clipboard_text_verified_history_not_deleted(self):
        self.assertEqual(self.run_intent('Isi clipboard: "Halo Capri"')["reason"],"verified")
        out=self.run_intent("Kosongkan clipboard")
        self.assertEqual(out["reason"],"verified")
        self.assertIn("Win+V",out["message"])
        self.assertIn("tidak dihapus",out["message"])

    def test_close_observes_window_disappearance(self):
        self.fake.app="calc.exe"
        self.assertEqual(self.run_intent("Tutup kalkulator")["reason"],"verified")
        self.assertFalse(self.fake.opened)

    def test_packaged_calculator_close_missing_inventory(self):
        self.fake.app="calc.exe"
        self.fake.inventory_missing=True
        self.fake.delivery="delivered_unverified"
        self.assertEqual(self.run_intent("Tutup kalkulator")["reason"],"verified")
        self.assertFalse(self.fake.opened)
        self.assertEqual(sum(argv[1]=="click" for argv,_ in self.fake.calls),1)
        self.assertFalse(any("close-app" in argv or "--force" in argv for argv,_ in self.fake.calls))

    def test_calculator_close_no_retry_or_false_success(self):
        self.fake.app="calc.exe"
        self.fake.inventory_missing=True
        self.fake.close_lands=False
        self.fake.delivery="delivered_unverified"
        with patch("satou.tools.agent_desktop_suite_adapter_h36.time.sleep"):
            self.assertEqual(self.run_intent("Tutup kalkulator")["reason"],"unverified")
        self.assertEqual(sum(argv[1]=="click" for argv,_ in self.fake.calls),1)
        self.fake.ambiguous=True
        with self.assertRaises(Failure):
            self.run_intent("Tutup kalkulator")
        self.assertEqual(sum(argv[1]=="click" for argv,_ in self.fake.calls),1)

    def test_calc_digit_readback_without_repeat(self):
        self.fake.app="calc.exe"
        self.fake.delivery="delivered_unverified"
        self.assertEqual(self.run_intent('Klik tombol "One" di kalkulator')["reason"],"verified")
        self.assertEqual(sum(argv[1]=="click" for argv,_ in self.fake.calls),1)
        self.fake.calc_display="0"
        self.fake.digit_lands=False
        with patch("satou.tools.agent_desktop_suite_adapter_h36.time.sleep"):
            self.assertEqual(self.run_intent('Klik tombol "One" di kalkulator')["reason"],"unverified")
        self.assertEqual(sum(argv[1]=="click" for argv,_ in self.fake.calls),2)

    def test_surface_timeout_readback_without_toggle_retry(self):
        self.fake.surface_timeout=True
        self.fake.surface_visible=True
        self.assertEqual(self.run_intent("Buka Action Center")["reason"],"verified")
        self.fake.surface_visible=False
        out=self.run_intent("Buka Action Center")
        self.assertFalse(out["ok"])
        self.assertIn("Win+N",out["message"])
        self.assertEqual(sum("open-system-surface" in argv for argv,_ in self.fake.calls),2)

    def test_open_surface_receipt_and_notification_envelope(self):
        self.assertEqual(self.run_intent("Buka Action Center")["reason"],"verified")
        self.assertIn("Synthetic",self.run_intent("Baca notifikasi")["message"])

    def test_speech_redacts_private_output(self):
        for tool in ("agent_desktop_read_notepad","agent_desktop_clipboard_get","agent_desktop_ocr","agent_desktop_list_windows","agent_desktop_sequence"):
            self.assertNotIn("SECRET",spoken_result(tool,"SECRET"))
        self.assertEqual(spoken_result("agent_desktop_launch","Sudah kubuka."),"Sudah kubuka.")
        failed=spoken_result("agent_desktop_read_notepad","SECRET",ok=False,reason="INTERNAL")
        self.assertIn("belum berhasil",failed)
        self.assertNotIn("SECRET",failed)
        self.assertIn("belum selesai",spoken_result("agent_desktop_sequence","SECRET",ok=False,reason="sequence_stopped"))
        self.assertIn("belum bisa",spoken_result("agent_desktop_launch","SECRET",reason="unverified"))
        self.assertIn("Riwayat Windows",spoken_result("agent_desktop_clipboard_clear","SECRET",reason="verified"))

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
