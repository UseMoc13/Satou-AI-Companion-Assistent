"""CIAE-06 scoped window actions, injected native adapter, no OS mutation."""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch

from satou.tools.ciae_registered_window import Window,parse,execute,MESSAGES
from satou.tools.ciae_launch_list import read_list,validated,execute_entry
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

    def test_owner_reported_synonyms_route_locally(self):
        for text,op,name in (("fokuskan ke firefox","focus","firefox"),
                             ("fokuskan ke discord","focus","discord"),
                             ("perbesar discord","maximize","discord"),
                             ("perkecil discord","minimize","discord")):
            self.assertEqual(parse(text),(op,name))
            self.assertEqual(runtime_intent(self.settings,text)[0].tool_id,REGISTERED_WINDOW_TOOL)
        for text in ("jangan fokuskan ke firefox","perbesar discord?",
                     "fokuskan ke firefox lalu buka youtube"):
            self.assertIsNone(parse(text))

    def test_window_path_requires_explicit_same_basename_approval(self):
        for extra in ({"windowTarget":r"C:\App\firefox.exe"},
                      {"windowTarget":r"C:\App\other.exe","windowDigest":self.row["digest"]},
                      {"windowTarget":r"\\server\share\firefox.exe","windowDigest":self.row["digest"]}):
            with self.assertRaises(ValueError):
                validated({**self.row,**extra})
        entry=validated(self.row)
        self.assertEqual(entry.windowTarget,"")
        self.assertEqual(entry.windowDigest,"")

    def approve_runtime(self):
        self.row.update(windowTarget=r"C:\Apps\app-2\firefox.exe",
                        windowDigest="h41-explicit-v1:"+"b"*64)
        self.path.write_text(json.dumps([self.row]),encoding="utf-8")
        self.settings.capri_launch_list=read_list(self.root)

    def test_control_uses_separate_window_path(self):
        self.approve_runtime()
        identity=Mock(return_value=(self.row["windowDigest"],1))
        result=self.run_window(identity=identity)
        self.assertEqual(result.status,"verified")
        self.native.assert_called_once_with(self.row["windowTarget"])
        self.assertTrue(all(args.args==(self.row["windowTarget"],) for args in identity.call_args_list))

    def test_runtime_path_revoked_live(self):
        self.approve_runtime()
        self.path.write_text(json.dumps([{k:v for k,v in self.row.items() if not k.startswith("window")}]),encoding="utf-8")
        self.assertEqual(self.run_window().status,"unsupported_target")
        self.native.assert_not_called()

    def test_launch_observes_runtime_path_not_launcher(self):
        self.approve_runtime()
        entry=validated(self.row)
        observe=Mock(return_value=True)
        launch=Mock()
        result=execute_entry(entry,authorize=lambda:True,observe_authorize=lambda:True,
            identity=lambda p:(entry.digest,1),window_identity=lambda p:(entry.windowDigest,2),
            platform="win32",lock=lambda f:f(),observe=observe,launch=launch)
        self.assertEqual(result.status,"already_open_verified")
        observe.assert_called_once_with(entry.windowTarget)
        launch.assert_not_called()

    def test_runtime_hash_mismatch_cannot_verify_launcher(self):
        self.approve_runtime()
        entry=validated(self.row)
        observe=Mock(return_value=True)
        launch=Mock()
        result=execute_entry(entry,authorize=lambda:True,observe_authorize=lambda:True,
            identity=lambda p:(entry.digest,1),window_identity=lambda p:("changed",2),
            platform="win32",lock=lambda f:f(),observe=observe,launch=launch)
        self.assertEqual(result.status,"delivered_unverified")
        observe.assert_not_called()
        launch.assert_called_once_with(entry.target)

    def test_restore_minimized_maximized_window_checks_unminimize(self):
        self.api.state.side_effect=[True,False,True]
        result=self.run_window("Restore Firefox")
        self.assertEqual(result.status,"verified")
        self.assertEqual(result.message,MESSAGES["unminimize"])
        self.api.send.assert_called_once_with(self.w,"restore")
        self.assertEqual([x.args[1] for x in self.api.state.call_args_list],
                         ["minimize","unminimize","unminimize"])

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
