"""CIAE registered launch and task context tests: no real PC/browser actions."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from satou.tools.agent_desktop_suite_catalog_h36 import (
    APP_LAUNCH_VERSION,REGISTERED_LAUNCH_TOOL,BROWSER_TOOL,BROWSER_VERSION,
    classify_registered,classify_browser,request,
)
from satou.tools.agent_desktop_suite_adapter_h36 import validate_intent
from satou.tools.capri_local_tool_consent_h36c7b import (
    MODE,TERMS,VERSION,GRANTS,execute,granted,live_preferences,
)
from satou.tools.ciae_registered_launch import (
    SLOTS,launch_target,parse_slot,selected_slot,execute_registered,
)
from satou.tools.ciae_application_preview_h41 import app_candidate,preview_browser,BrowserPlan
from satou.tools.ciae_working_context import (
    KEY,VERSION as CONTEXT_VERSION,Context,context_enabled,followup,remember,current,
)
from satou.tools.ciae_action_feedback import format_action
from satou.voice.capri_local_tool_routing_h36c7b import runtime_intent,runtime_with_context
from satou.voice.capri_desktop_suite_voice_h36 import recognize


class AgentContinuityTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.settings=SimpleNamespace(character_id="capri",assistant_enabled=True,
            capri_agent_desktop_tools_enabled=True,capri_local_tool_mode="auto",
            capri_local_tool_terms=VERSION,workspace=self.root,
            capri_suite_browser=BROWSER_VERSION,capri_suite_app_launch=APP_LAUNCH_VERSION,
            capri_context_route=CONTEXT_VERSION)
        self.values={MODE:"auto",TERMS:VERSION,**{key:"false" for key,_ in GRANTS.values()},
            "SATOU_CAPRI_SUITE_BROWSER":BROWSER_VERSION,
            "SATOU_CAPRI_SUITE_APP_LAUNCH":APP_LAUNCH_VERSION,KEY:CONTEXT_VERSION}
        self.digest="a"*64
        self.browser=app_candidate("firefox.exe",r"C:\Apps\firefox.exe","hklm_app_paths")
        self.app=app_candidate("musicplayer.exe",r"C:\Apps\musicplayer.exe","hklm_app_paths")
        self.calls=[]
        self.ok={"ok":True,"reason":"unverified","message":"fixture"}
        self.save()

    def save(self):
        (self.root/".env").write_text("\n".join(k+"="+v for k,v in self.values.items()),encoding="utf-8")

    def approve(self,name="firefox",slot=1):
        val=APP_LAUNCH_VERSION+":"+name+":"+self.digest
        setattr(self.settings,"capri_app_slot_"+str(slot),val)
        self.values[SLOTS[slot-1]]=val
        self.save()

    def deliver(self,text,**kwargs):
        args={"root":self.root,"authorize":lambda:granted(self.settings,REGISTERED_LAUNCH_TOOL,root=self.root),
              "inventory":lambda:(self.browser,self.app),"identity":lambda p:("h41-explicit-v1:"+self.digest,"fixture"),
              "platform":"win32","lock":lambda f:f(),"launch":self.calls.append}
        return execute_registered(self.settings,text,**{**args,**kwargs})

    def test_bare_app_and_full_browser_names(self):
        for text,name in (("Buka Firefox","firefox"),("Buka Google Chrome","chrome"),
                         ("Coba buka Microsoft Edge","msedge"),("Bukain musicplayer!","musicplayer")):
            self.assertEqual(launch_target(text),name)
            intent,_,adaptive=runtime_intent(self.settings,text)
            self.assertEqual(intent,classify_registered(text))
            self.assertFalse(adaptive)
            self.assertTrue(validate_intent(intent))

    def test_no_app_action_for_question_condition_path_or_shell(self):
        for text in ("Buka Firefox?","Jangan buka Firefox","Buka Firefox jika siap",
                     "Buka Firefox lalu Chrome","Buka cmd","Buka powershell",
                     r"Buka C:\Apps\firefox.exe","Buka aplikasi itu","Buka YouTube"):
            self.assertIsNone(launch_target(text),text)

    def test_app_scope_disabled_and_separate_from_browser(self):
        self.settings.capri_suite_app_launch="off"
        self.assertIsNone(runtime_intent(self.settings,"Buka Firefox")[0])
        self.assertFalse(granted(self.settings,REGISTERED_LAUNCH_TOOL,root=self.root))
        self.assertTrue(granted(self.settings,BROWSER_TOOL,root=self.root))
        self.assertEqual(self.deliver("Buka Firefox").status,"denied")
        self.assertFalse(self.calls)

    def test_approved_app_launch_once_without_args(self):
        self.approve()
        self.assertEqual(self.deliver("Buka Firefox").status,"delivered_unverified")
        self.assertEqual(self.calls,[self.browser.executable])

    def test_generic_app_launch_not_hardcoded_to_browser(self):
        self.approve("musicplayer")
        self.assertEqual(self.deliver("Buka musicplayer").status,"delivered_unverified")
        self.assertEqual(self.calls,[self.app.executable])

    def test_no_receipt_duplicate_or_revoked_slot(self):
        self.assertEqual(self.deliver("Buka Firefox").status,"approval_required")
        self.approve(slot=1)
        self.approve(slot=2)
        self.assertIsNone(selected_slot(self.settings,"firefox",root=self.root))
        self.assertEqual(self.deliver("Buka Firefox").status,"approval_required")
        self.values[SLOTS[0]]=self.values[SLOTS[1]]="off"
        self.save()
        self.assertEqual(self.deliver("Buka Firefox").status,"approval_required")
        self.assertFalse(self.calls)

    def test_identity_mismatch_and_revocation_during_lock(self):
        self.approve()
        self.assertNotEqual(self.deliver("Buka Firefox",identity=lambda p:("other",)).status,"delivered_unverified")
        def revoke(f):
            self.values[SLOTS[0]]="off"
            self.save()
            return f()
        self.assertEqual(self.deliver("Buka Firefox",lock=revoke).status,"denied")
        self.assertFalse(self.calls)

    def test_slot_format_and_legacy_sequence_never_launches(self):
        self.assertIsNone(parse_slot(APP_LAUNCH_VERSION+":cmd:"+self.digest))
        self.assertIsNone(parse_slot(APP_LAUNCH_VERSION+":edge:"+self.digest))
        self.values[SLOTS[0]]=APP_LAUNCH_VERSION+":firefox:invalid"
        self.save()
        self.assertIsNone(live_preferences(self.root))
        self.assertFalse(validate_intent(request("agent_desktop_sequence",
            classify_registered("Buka Firefox"),request("agent_desktop_wait",1))))

    def test_gateway_uses_local_registered_adapter(self):
        intent=classify_registered("Buka Firefox")
        with patch("satou.tools.ciae_registered_launch.execute_registered") as run:
            from satou.tools.ciae_browser_delivery_h41 import Delivery
            run.return_value=Delivery("delivered_unverified","fixture")
            out=execute(self.settings,REGISTERED_LAUNCH_TOOL,root=self.root,intent=intent)
            self.assertEqual(out,self.ok)
            self.assertTrue(run.call_args.kwargs["authorize"]())
            self.values["SATOU_CAPRI_SUITE_APP_LAUNCH"]="off"
            self.save()
            self.assertFalse(run.call_args.kwargs["authorize"]())

    def test_site_first_and_full_browser_name(self):
        self.assertEqual(preview_browser("Di YouTube, cari lagu mabagal"),BrowserPlan("default","youtube","lagu mabagal"))
        self.assertEqual(preview_browser("Cari musik instrumental di YouTube melalui Mozilla Firefox"),
                         BrowserPlan("firefox","youtube","musik instrumental"))

    def test_contextual_search_and_site_switch(self):
        ctx=Context("firefox","youtube",100)
        for text,expected in (("Cari lagu mabagal",BrowserPlan("firefox","youtube","lagu mabagal")),
            ("Coba pencarian musik instrumental melalui firefox",BrowserPlan("firefox","youtube","musik instrumental")),
            ("Buka Google",BrowserPlan("firefox","google")),
            ("Di YouTube, cari lagu mabagal",BrowserPlan("firefox","youtube","lagu mabagal"))):
            with self.subTest(text=text):
                item,_,_,contextual=runtime_with_context(self.settings,text,ctx)
                self.assertTrue(contextual)
                self.assertEqual(preview_browser(item.args[0]),expected)
        self.assertEqual(preview_browser(followup("Buka YouTube",Context("msedge",None,100)).args[0]),
                         BrowserPlan("msedge","youtube"))

    def test_context_does_not_guess_site_or_page_elements(self):
        for text in ("Putar yang pertama","Klik yang itu","Cari lagu di website lain",
                     "Jangan cari lagu","Cari lagu jika siap","Cari lagu lalu klik video",
                     "Cari lagu?"):
            self.assertIsNone(followup(text,Context("firefox","youtube",100)),text)
        self.assertIsNone(followup("Cari musik",Context("firefox",None,100)))
        self.assertIsNone(followup("Buka YouTube di browser",Context("firefox","youtube",100)))
        self.assertIsNone(followup("Buka YouTube di Chrome",Context("firefox","youtube",100)))

    def test_context_lifetime_and_no_query_retention(self):
        e=SimpleNamespace(settings=self.settings,_visual_feed=object())
        intent=classify_browser("Cari private test di YouTube di Firefox")
        with patch("satou.settings.ROOT",self.root):
            remember(e,intent,self.ok,now=10)
            self.assertEqual(current(e,now=11),Context("firefox","youtube",100))
            self.assertNotIn("private test",repr(e._ciae_context[2]))
            self.assertIsNone(current(e,now=100))
            remember(e,intent,self.ok,now=20)
            self.values[KEY]="off"
            self.save()
            self.assertIsNone(current(e,now=21))

    def test_context_gateway_requires_live_optin(self):
        self.assertTrue(context_enabled(self.settings,root=self.root))
        self.values[KEY]="off"
        self.save()
        with patch("satou.tools.capri_local_tool_consent_h36c7b.execute_suite") as run:
            with self.assertRaises(PermissionError):
                execute(self.settings,BROWSER_TOOL,root=self.root,
                        intent=classify_browser("Buka YouTube"),contextual=True)
            run.assert_not_called()

    def test_voice_context_recognized_for_review(self):
        with patch("satou.voice.capri_desktop_suite_voice_h36.capability_answer",return_value=None):
            kind,item=recognize(self.settings,"Cari musik instrumental",context=Context("firefox","youtube",100))
        self.assertEqual(kind,"context_run")
        self.assertEqual(preview_browser(item.args[0]),BrowserPlan("firefox","youtube","musik instrumental"))

    def test_natural_feedback_variants_preserve_uncertainty(self):
        intent=classify_browser("Cari private query di YouTube di Firefox")
        messages=[format_action(BROWSER_TOOL,self.ok,intent,choose=lambda items:items[i]) for i in range(3)]
        self.assertEqual(len(set(messages)),3)
        self.assertTrue(all("Firefox" in m and "Belum kucek" not in m and "private query" not in m for m in messages))
        failed={"ok":False,"reason":"unsupported_target","message":"Belum disetujui."}
        self.assertEqual(format_action(BROWSER_TOOL,failed,intent),"Belum disetujui.")


if __name__=="__main__":
    unittest.main()
