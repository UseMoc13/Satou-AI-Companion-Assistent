"""CIAE-06 scoped window actions, injected native adapter, no OS mutation."""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch

from satou.tools.ciae_registered_window import Window,parse,execute,MESSAGES
from satou.tools.ciae_launch_list import read_list
from satou.tools.agent_desktop_suite_catalog_h36 import (
    REGISTERED_WINDOW_TOOL,classify_registered_window,request,GROUPS,PREFIX,group_version,
)
from satou.tools.agent_desktop_suite_adapter_h36 import validate_intent
from satou.tools.capri_local_tool_consent_h36c7b import MODE,TERMS,VERSION,GRANTS,request_granted
from satou.voice.capri_local_tool_routing_h36c7b import runtime_intent
from satou.tools.ciae_action_feedback import format_action,CACHEABLE


class RegisteredWindowTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root=Path(t.name)
        (self.root/"data").mkdir()
        self.path=self.root/"data"/"capri-launch-list.json"
        self.row={"name":"firefox","kind":"app","target":r"C:\Apps\firefox.exe",
                  "digest":"h41-explicit-v1:"+"a"*64}
        self.path.write_text(json.dumps([self.row]),encoding="utf-8")
        self.settings=SimpleNamespace(character_id="capri",assistant_enabled=True,
            capri_agent_desktop_tools_enabled=True,capri_local_tool_mode="auto",
            capri_local_tool_terms=VERSION,capri_launch_list=read_list(self.root),
            **{"capri_suite_"+g:group_version(g) for g in GROUPS})
        self.values={MODE:"auto",TERMS:VERSION,**{key:"false" for key,_ in GRANTS.values()},
                     **{PREFIX+v[0]:group_version(g) for g,v in GROUPS.items()}}
        self.save()
        self.w=Window(1,2,3)
        self.api=Mock()
        self.api.windows.return_value=(self.w,)
        self.api.state.side_effect=[False,True]
        self.api.send.return_value=True
        self.native=Mock(return_value=self.api)
        self.allowed=True
        self.kw=dict(root=self.root,authorize=lambda:self.allowed,platform="win32",
                     identity=lambda p:(self.row["digest"],1),native=self.native,
                     lock=lambda f:f(),sleep=Mock())

    def save(self):
        (self.root/".env").write_text("\n".join(k+"="+v for k,v in self.values.items()),encoding="utf-8")

    def run_window(self,text="Minimize Firefox",**kwargs):
        return execute(self.settings,text,**{**self.kw,**kwargs})

    def test_explicit_alias_and_natural_commands(self):
        for text,op,name in (("Fokus ke Firefox","focus","firefox"),
            ("Kecilkan jendela Discord","minimize","discord"),
            ("Besarkan Google Chrome","maximize","chrome"),
            ("Kembalikan jendela Microsoft Edge","restore","msedge")):
            self.assertEqual(parse(text),(op,name))
            intent=classify_registered_window(text)
            self.assertTrue(validate_intent(intent))
            self.assertEqual(runtime_intent(self.settings,text)[0],intent)

    def test_negative_questions_paths_and_conditions_not_parsed(self):
        for text in ("Jangan minimize Firefox","Minimize Firefox?",
                     "Minimize Firefox lalu buka Chrome","Fokus ke cmd",
                     "Kecilkan jendela itu","Minimize Firefox jika siap",
                     r"Fokus ke C:\Apps\firefox.exe","Minimize Notepad"):
            self.assertIsNone(parse(text),text)

    def test_separate_scope_and_each_dependency(self):
        intent=classify_registered_window("Minimize Firefox")
        self.assertTrue(request_granted(self.settings,intent,root=self.root))
        for g in ("registered_window","app_launch","windows","discovery"):
            key=PREFIX+GROUPS[g][0]
            old=self.values[key]
            self.values[key]="off"
            self.save()
            self.assertFalse(request_granted(self.settings,intent,root=self.root),g)
            self.values[key]=old
            self.save()

    def test_legacy_sequence_cannot_contain_new_window_tool(self):
        self.assertFalse(validate_intent(request("agent_desktop_sequence",
            classify_registered_window("Minimize Firefox"),request("agent_desktop_wait",1))))

    def test_one_dispatch_and_verified_readback(self):
        self.assertEqual(self.run_window().status,"verified")
        self.api.send.assert_called_once_with(self.w,"minimize")

    def test_already_in_state_does_not_dispatch(self):
        self.api.state.side_effect=None
        self.api.state.return_value=True
        self.assertEqual(self.run_window().status,"verified")
        self.api.send.assert_not_called()

    def test_denied_or_missing_approval_before_native(self):
        self.allowed=False
        self.assertEqual(self.run_window().status,"cancelled")
        self.allowed=True
        self.path.write_text("[]",encoding="utf-8")
        self.assertEqual(self.run_window().status,"unsupported_target")
        self.native.assert_not_called()

    def test_url_shortcut_never_window_target(self):
        row={"name":"kampus","kind":"url","target":"https://example.org","digest":""}
        self.path.write_text(json.dumps([row]),encoding="utf-8")
        self.settings.capri_launch_list=read_list(self.root)
        self.assertEqual(self.run_window("Minimize kampus").status,"unsupported_target")
        self.native.assert_not_called()

    def test_missing_ambiguous_incomplete_refuse(self):
        for rows,status in (((),"missing"),((self.w,Window(4,5,6)),"ambiguous"),(None,"incomplete")):
            self.api.windows.return_value=rows
            self.assertEqual(self.run_window().status,status)
        self.api.send.assert_not_called()

    def test_replaced_target_before_dispatch(self):
        self.api.windows.side_effect=[(self.w,),(Window(1,2,99),)]
        self.assertEqual(self.run_window().status,"cancelled")
        self.api.send.assert_not_called()

    def test_changed_executable_refuses(self):
        self.assertEqual(self.run_window(identity=lambda p:("different",)).status,"unsupported_target")
        self.native.assert_not_called()

    def test_revoke_after_dispatch_never_verified(self):
        def revoke(row,op):
            self.allowed=False
            return True
        self.api.send.side_effect=revoke
        self.assertEqual(self.run_window().status,"cancelled")
        self.api.send.assert_called_once()

    def test_no_readback_no_retry(self):
        self.api.state.side_effect=None
        self.api.state.return_value=False
        self.assertEqual(self.run_window().status,"unverified")
        self.api.send.assert_called_once()
        self.assertEqual(self.kw["sleep"].call_count,8)

    def test_focus_denied_by_windows_no_bypass(self):
        self.api.send.return_value=False
        self.assertEqual(self.run_window("Fokus ke Firefox").status,"execution_failed")
        self.api.send.assert_called_once_with(self.w,"focus")

    def test_result_feedback_cached_and_truthful(self):
        intent=classify_registered_window("Minimize Firefox")
        for reason,message in (("verified",MESSAGES["minimize"]),("unverified","Perintah jendela sudah dikirim.")):
            result=format_action(REGISTERED_WINDOW_TOOL,{"ok":True,"reason":reason,"message":message},intent,
                                 choose=lambda pool:pool[0])
            self.assertIn(result,CACHEABLE)
            if reason=="unverified":
                self.assertNotIn("kecilkan",result)


if __name__=="__main__":
    unittest.main()
