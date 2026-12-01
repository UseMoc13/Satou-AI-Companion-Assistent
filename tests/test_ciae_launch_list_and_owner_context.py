"""CIAE launch-list and actual owner-loop continuation regression."""
import json
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch

from satou.tools.ciae_launch_list import read_list,validated,select,execute_entry,active
from satou.tools.ciae_registered_launch import execute_registered
from satou.tools.ciae_application_preview_h41 import BrowserPlan,preview_browser
from satou.tools.ciae_working_context import Context,VERSION as CONTEXT_VERSION,clarification
from satou.tools.capri_local_tool_consent_h36c7b import MODE,TERMS,VERSION,GRANTS
from satou.tools.agent_desktop_suite_catalog_h36 import BROWSER_VERSION,APP_LAUNCH_VERSION
from satou.voice.capri_local_tool_routing_h36c7b import revoke


class ListTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        (self.root/"data").mkdir()
        self.path=self.root/"data"/"capri-launch-list.json"
        self.app={"name":"music","kind":"app","target":r"C:\Apps\musicplayer.exe",
                  "digest":"h41-explicit-v1:"+"a"*64}
        self.url={"name":"kampus","kind":"url","target":"https://example.org/portal","digest":""}
        self.settings=SimpleNamespace(character_id="capri",assistant_enabled=True,
            capri_agent_desktop_tools_enabled=True,capri_local_tool_mode="auto",
            capri_local_tool_terms=VERSION,capri_suite_app_launch=APP_LAUNCH_VERSION,
            capri_suite_browser=BROWSER_VERSION,capri_context_route=CONTEXT_VERSION,
            workspace=self.root)
        self.values={MODE:"auto",TERMS:VERSION,**{key:"false" for key,_ in GRANTS.values()},
                     "SATOU_CAPRI_SUITE_APP_LAUNCH":APP_LAUNCH_VERSION,
                     "SATOU_CAPRI_SUITE_BROWSER":BROWSER_VERSION,
                     "SATOU_CAPRI_CONTEXT_ROUTE":CONTEXT_VERSION}
        self.save_env()
        self.calls=[]

    def save_env(self):
        (self.root/".env").write_text("\n".join(k+"="+v for k,v in self.values.items()),encoding="utf-8")

    def write(self,rows):
        self.path.write_text(json.dumps(rows),encoding="utf-8")

    def approve(self,rows):
        self.write(rows)
        self.settings.capri_launch_list=read_list(self.root)

    def test_absent_legacy_and_invalid_file_distinguished(self):
        self.assertIsNone(read_list(self.root))
        self.assertFalse(active(self.settings,self.root))
        self.path.write_text("{",encoding="utf-8")
        self.assertEqual(read_list(self.root),())
        self.assertTrue(active(self.settings,self.root))

    def test_manual_path_alias_and_https(self):
        self.approve([self.app,self.url])
        self.assertEqual(select(self.settings,"music",root=self.root).target,self.app["target"])
        self.assertEqual(select(self.settings,"kampus",root=self.root).kind,"url")

    def test_bad_paths_schemes_credentials_and_protected_names(self):
        for row in ({**self.app,"target":r"\\server\share\music.exe"},
                    {**self.app,"target":r"C:\Apps\..\music.exe"},
                    {**self.app,"target":r"C:\Windows\cmd.exe"},
                    {**self.app,"target":r"C:\Apps\music.exe --flag"},
                    {**self.app,"name":"firefox"},
                    {**self.url,"target":"file:///C:/secret"},
                    {**self.url,"target":"javascript:alert(1)"},
                    {**self.url,"target":"https://user:pass@example.org"},
                    {**self.url,"name":"chrome"},
                    {**self.url,"name":"youtube"}):
            with self.subTest(row=row),self.assertRaises(ValueError):
                validated(row)

    def test_duplicate_name_and_duplicate_json_property_rejected(self):
        self.write([self.app,self.app])
        self.assertEqual(read_list(self.root),())
        self.path.write_text('[{"name":"a","name":"b","kind":"url","target":"https://example.org","digest":""}]',
                             encoding="utf-8")
        self.assertEqual(read_list(self.root),())

    def test_add_requires_restart_and_removal_is_live(self):
        self.approve([self.app])
        self.write([self.app,self.url])
        self.assertIsNone(select(self.settings,"kampus",root=self.root))
        self.write([self.url])
        self.assertIsNone(select(self.settings,"music",root=self.root))
        self.path.unlink()
        self.assertTrue(active(self.settings,self.root))

    def test_list_launch_once_and_hash_mismatch(self):
        self.approve([self.app])
        kw={"root":self.root,"authorize":lambda:True,"platform":"win32",
            "identity":lambda p:(self.app["digest"],"fixture"),
            "lock":lambda f:f(),"launch":self.calls.append}
        self.assertEqual(execute_registered(self.settings,"Buka music",**kw).status,"delivered_unverified")
        self.assertEqual(self.calls,[self.app["target"]])
        self.assertEqual(execute_registered(self.settings,"Buka music",
            **{**kw,"identity":lambda p:("changed",)}).status,"identity_mismatch")
        self.assertEqual(len(self.calls),1)

    def test_live_list_revoke_before_dispatch(self):
        self.approve([self.app])
        def revoked(f):
            self.write([])
            return f()
        outcome=execute_registered(self.settings,"Buka music",root=self.root,authorize=lambda:True,
            platform="win32",identity=lambda p:(self.app["digest"],),lock=revoked,launch=self.calls.append)
        self.assertEqual(outcome.status,"denied")
        self.assertFalse(self.calls)

    def test_url_needs_browser_grant_and_exact_saved_destination(self):
        self.approve([self.url])
        with patch("satou.tools.ciae_browser_delivery_h41._default_open",side_effect=self.calls.append):
            kw={"root":self.root,"authorize":lambda:True,"platform":"win32","lock":lambda f:f()}
            self.assertEqual(execute_registered(self.settings,"Buka kampus",**kw).status,"delivered_unverified")
            self.assertEqual(self.calls,[self.url["target"]])
            self.values["SATOU_CAPRI_SUITE_BROWSER"]="off"
            self.save_env()
            self.assertEqual(execute_registered(self.settings,"Buka kampus",**kw).status,"denied")
            self.assertEqual(len(self.calls),1)

    def test_combined_browser_homepage_without_sequence_dispatch(self):
        self.assertEqual(preview_browser("Buka Firefox, kemudian Buka YouTube."),
                         BrowserPlan("firefox","youtube"))
        self.assertIsNone(preview_browser("Buka Firefox, kemudian buka YouTube lalu kirim pesan"))
        self.assertIsNone(preview_browser("Jangan buka Firefox, kemudian buka YouTube"))

    def test_new_turn_preserves_only_completed_context(self):
        e=SimpleNamespace(_ciae_context=("fixture",))
        revoke(e,preserve_context=True)
        self.assertEqual(e._ciae_context,("fixture",))
        revoke(e)
        self.assertIsNone(e._ciae_context)

    def test_real_owner_chat_preserves_context_before_route(self):
        from satou.voice.engine import VoiceEngine,VoicePhase
        engine=object.__new__(VoiceEngine)
        engine.settings=self.settings
        feed=Mock()
        feed._closed=False
        engine._visual_feed=feed
        engine._phase=VoicePhase.IDLE
        engine._phase_listener=None
        engine._worker=None
        engine._revoke_pc_action=Mock()
        engine._publish_guided_options=Mock()
        engine._voice_ready=True
        engine._pc_session=SimpleNamespace(state="off")
        engine._workspace_idle=lambda:True
        engine.assistant=SimpleNamespace(memory=Mock())
        engine._ciae_context=(engine.settings,feed,Context("firefox","youtube",time.monotonic()+90))
        with patch("satou.settings.ROOT",self.root), \
             patch("satou.voice.capri_planner_gui_h36c6c.revoke_gui_planner"), \
             patch("satou.voice.capri_standing_auto_h36c6d.revoke_auto_read"), \
             patch("satou.tools.capri_tool_capability_h36c7a1.capability_answer",return_value=None), \
             patch("satou.voice.capri_local_tool_routing_h36c7b.mode",return_value="auto"), \
             patch("satou.voice.capri_local_tool_routing_h36c7b.granted",return_value=True), \
             patch("satou.voice.capri_local_tool_routing_h36c7b.threading.Thread") as worker, \
             patch("satou.core.groq_chat_gateway_h39.state") as groq:
            self.assertTrue(engine._handle("gui_chat",("chat-followup","Cari lagu mabagal",feed)))
        worker.return_value.start.assert_called_once()
        intent=worker.call_args.kwargs["args"][6]
        self.assertEqual(preview_browser(intent.args[0]),BrowserPlan("firefox","youtube","lagu mabagal"))
        self.assertIs(worker.call_args.kwargs["args"][-1],True)
        groq.assert_not_called()

    def test_missing_context_gets_local_clarification(self):
        self.assertIn("YouTube atau Google",clarification("Cari lagu mabagal"))
        self.assertIn("tanpa kutipan",clarification('Setelah YouTube, coba “Cari lagu mabagal”.'))
        self.assertIsNone(clarification("Jangan cari lagu mabagal"))
        self.assertIsNone(clarification("Cari definisi database"))


if __name__=="__main__":
    unittest.main()
