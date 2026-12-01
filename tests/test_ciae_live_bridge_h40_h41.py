"""Runtime bridge tests: synthetic dispatch, temporary local settings only."""
import hashlib
import os
from pathlib import Path
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch, Mock

from satou.tools.agent_desktop_suite_catalog_h36 import (
    BROWSER_TOOL,BROWSER_VERSION,VERSION as SUITE_VERSION,classify_browser,request,
)
from satou.tools.capri_local_tool_consent_h36c7b import (
    MODE,TERMS,VERSION,GRANTS,ADAPTIVE_KEY,ADAPTIVE_VERSION,
    adaptive_granted,execute,live_preferences,
)
from satou.tools.ciae_browser_receipt_h41 import (
    KEYS,VERSION as RECEIPT_VERSION,persisted_receipt,resolve_approval,fingerprint,
)
from satou.tools.ciae_application_preview_h41 import app_candidate
from satou.voice.capri_local_tool_routing_h36c7b import runtime_intent, _worker
from satou.tools.agent_desktop_suite_adapter_h36 import execute as adapter_execute
from satou.tools.ciae_browser_delivery_h41 import Delivery
from satou.voice.capri_desktop_suite_voice_h36 import recognize,respond


class RuntimeBridgeTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.settings=SimpleNamespace(character_id="capri",assistant_enabled=True,
            capri_agent_desktop_tools_enabled=True,capri_local_tool_mode="auto",
            capri_local_tool_terms=VERSION,workspace=self.root,
            capri_suite_windows=SUITE_VERSION,capri_suite_voice=SUITE_VERSION,
            capri_suite_browser=BROWSER_VERSION,capri_adaptive_route=ADAPTIVE_VERSION)
        self.values={MODE:"auto",TERMS:VERSION,**{key:"false" for key,_ in GRANTS.values()},
            "SATOU_CAPRI_SUITE_WINDOWS":SUITE_VERSION,
            "SATOU_CAPRI_SUITE_VOICE":SUITE_VERSION,
            "SATOU_CAPRI_SUITE_BROWSER":BROWSER_VERSION,ADAPTIVE_KEY:ADAPTIVE_VERSION}
        self.browser_key,self.browser_attr=KEYS["firefox"]
        self.digest=RECEIPT_VERSION+":"+"a"*64
        self.browser=app_candidate("firefox.exe",r"C:\Apps\firefox.exe","hklm_app_paths")
        self.intent=request("agent_desktop_launch","calculator")
        self.browser_intent=classify_browser("Buka YouTube di Firefox")
        self.save()

    def save(self):
        (self.root/".env").write_text("\n".join(k+"="+v for k,v in self.values.items()),encoding="utf-8")

    def approve(self):
        setattr(self.settings,self.browser_attr,self.digest)
        self.values[self.browser_key]=self.digest
        self.save()

    def test_opt_in_expands_only_known_fast_commands(self):
        text="Bukain calkulator dong"
        self.settings.capri_adaptive_route="off"
        self.assertEqual(runtime_intent(self.settings,text),(None,False,False))
        self.settings.capri_adaptive_route=ADAPTIVE_VERSION
        self.assertEqual(runtime_intent(self.settings,text),(self.intent,False,True))
        self.assertEqual(runtime_intent(self.settings,"Buka kalkulator"),(self.intent,False,False))
        for text in ("Aku mau pakai kalkulator","Jangan bukain calkulator dong",
                     "Bukain calkulator jika siap","Bukain calkulator?","Buka aplikasi Discord"):
            self.assertIsNone(runtime_intent(self.settings,text)[0])
        self.settings.character_id="satou"
        self.assertEqual(runtime_intent(self.settings,"Bukain calkulator dong"),(None,False,False))

    def test_adaptive_startup_live_and_category_grant(self):
        self.assertTrue(adaptive_granted(self.settings,self.intent,root=self.root))
        self.assertFalse(adaptive_granted(self.settings,request("agent_desktop_clipboard_clear"),root=self.root))
        self.settings.capri_adaptive_route="off"
        self.assertFalse(adaptive_granted(self.settings,self.intent,root=self.root))
        self.settings.capri_adaptive_route=ADAPTIVE_VERSION
        self.values["SATOU_CAPRI_SUITE_WINDOWS"]="off"
        self.save()
        self.assertFalse(adaptive_granted(self.settings,self.intent,root=self.root))

    def test_adaptive_dispatch_live_revocation(self):
        with patch("satou.tools.capri_local_tool_consent_h36c7b.execute_suite") as run:
            def fake(intent,workspace,authorize):
                self.assertTrue(authorize())
                self.values[ADAPTIVE_KEY]="off"
                self.save()
                self.assertFalse(authorize())
                return {"ok":False,"reason":"cancelled","message":"Izin dicabut."}
            run.side_effect=fake
            self.assertEqual(execute(self.settings,self.intent.tool_id,root=self.root,
                    intent=self.intent,adaptive=True)["reason"],"cancelled")
            run.assert_called_once()
            with self.assertRaises(PermissionError):
                execute(self.settings,self.intent.tool_id,root=self.root,intent=self.intent,adaptive=True)
            run.assert_called_once()

    def test_voice_review_still_required(self):
        with patch("satou.voice.capri_desktop_suite_voice_h36.capability_answer",return_value=None):
            recognized=recognize(self.settings,"Bukain calkulator dong")
        self.assertEqual(recognized,("adaptive_run",self.intent))
        with patch("satou.voice.capri_desktop_suite_voice_h36.execute") as run:
            self.assertIsNone(respond(None,recognized,threading.Event(),confirmed=False,feed=None))
            run.assert_not_called()

    def test_chat_worker_propagates_expanded_scope(self):
        engine=SimpleNamespace(events=Mock())
        cancel=threading.Event()
        with patch("satou.voice.capri_local_tool_routing_h36c7b.execute",
                   return_value={"ok":True,"reason":"verified","message":"fixture"}) as run:
            _worker(engine,"chat-fixture",self.intent.tool_id,cancel,None,self.settings,
                    self.intent,True)
        self.assertIs(run.call_args.kwargs["adaptive"],True)
        self.assertEqual(run.call_args.kwargs["intent"],self.intent)
        self.assertEqual(engine.events.put.call_count,2)

    def test_confirmed_voice_propagates_expanded_scope(self):
        cancel=threading.Event()
        feed=SimpleNamespace(_closed=False)
        engine=SimpleNamespace(settings=self.settings,_cancel=cancel,_visual_feed=feed,
                               assistant=SimpleNamespace(memory=Mock()))
        with patch("satou.voice.capri_desktop_suite_voice_h36.group_granted",return_value=True), \
             patch("satou.voice.capri_desktop_suite_voice_h36.mode",return_value="auto"), \
             patch("satou.voice.capri_desktop_suite_voice_h36.can_run",return_value=True) as allowed, \
             patch("satou.voice.capri_desktop_suite_voice_h36._available",return_value=True), \
             patch("satou.voice.capri_desktop_suite_voice_h36.reserve_budget",return_value=True), \
             patch("satou.voice.capri_desktop_suite_voice_h36.execute",
                   return_value={"ok":True,"reason":"verified","message":"fixture"}) as run:
            out=respond(engine,("adaptive_run",self.intent),cancel,confirmed=True,feed=feed)
        self.assertEqual(out,("fixture","fixture"))
        self.assertIs(run.call_args.kwargs["adaptive"],True)
        self.assertTrue(all(call.kwargs.get("adaptive") is True for call in allowed.call_args_list))

    def test_explicit_browser_adapter_never_uses_default_sender(self):
        with patch("satou.tools.ciae_app_approval_h41.deliver_approved_browser",
                   return_value=Delivery("delivered_unverified","fixture")) as send, \
             patch("satou.tools.ciae_browser_delivery_h41.deliver") as fallback:
            out=adapter_execute(self.browser_intent,self.root,lambda:True,platform="win32",
                                browser_receipt="fixture")
        self.assertEqual(out["reason"],"unverified")
        self.assertEqual(send.call_args.kwargs["receipt"],"fixture")
        fallback.assert_not_called()

    def test_browser_receipt_optional_and_strict(self):
        self.assertIsNone(persisted_receipt(self.settings,"firefox",root=self.root))
        self.approve()
        self.assertEqual(persisted_receipt(self.settings,"firefox",root=self.root),self.digest)
        self.assertIsNone(persisted_receipt(self.settings,"chrome",root=self.root))
        self.values[self.browser_key]="h36-suite-v1"
        self.save()
        self.assertIsNone(live_preferences(self.root))

    def test_browser_identity_bound_to_persisted_receipt(self):
        self.approve()
        kw={"root":self.root,"authorize":lambda:True,"inventory":lambda:(self.browser,),
            "identity":lambda p:(self.digest,"identity"),"platform":"win32"}
        receipt=resolve_approval(self.settings,"firefox",**kw)
        self.assertIsNotNone(receipt)
        self.assertEqual(receipt.candidate,self.browser)
        self.assertIsNone(resolve_approval(self.settings,"firefox",
                **{**kw,"identity":lambda p:(RECEIPT_VERSION+":"+"b"*64,"identity")}))
        other=app_candidate("firefox.exe",r"D:\Apps\firefox.exe","hkcu_app_paths")
        self.assertIsNone(resolve_approval(self.settings,"firefox",**{**kw,"inventory":lambda:(self.browser,other)}))

    def test_browser_fingerprint_path_and_contents(self):
        p=self.root/"fixture.exe"
        p.write_bytes(b"synthetic only")
        value=fingerprint(str(p))
        expected=hashlib.sha256(os.path.abspath(str(p)).lower().encode("ascii")+b"\0"+b"synthetic only").hexdigest()
        self.assertEqual(value[0],RECEIPT_VERSION+":"+expected)
        p.write_bytes(b"changed")
        self.assertNotEqual(fingerprint(str(p))[0],value[0])

    def test_explicit_browser_gateway_uses_receipt_and_live_revoke(self):
        self.approve()
        with patch("satou.tools.ciae_browser_receipt_h41.resolve_approval",return_value="fixture") as resolve, \
             patch("satou.tools.capri_local_tool_consent_h36c7b.execute_suite") as run:
            def fake(intent,workspace,authorize,*,browser_receipt):
                self.assertEqual(browser_receipt,"fixture")
                self.assertTrue(authorize())
                self.values[self.browser_key]="off"
                self.save()
                self.assertFalse(authorize())
                return {"ok":False,"reason":"cancelled","message":"Izin dicabut."}
            run.side_effect=fake
            out=execute(self.settings,BROWSER_TOOL,root=self.root,intent=self.browser_intent)
            self.assertEqual(out["reason"],"cancelled")
            resolve.assert_called_once()
            run.assert_called_once()

    def test_browser_missing_receipt_never_resolves_or_falls_back(self):
        with patch("satou.tools.ciae_browser_receipt_h41.resolve_approval") as resolve, \
             patch("satou.tools.capri_local_tool_consent_h36c7b.execute_suite",
                   return_value={"ok":False,"reason":"unsupported_target","message":"Belum disetujui."}) as run:
            execute(self.settings,BROWSER_TOOL,root=self.root,intent=self.browser_intent)
            resolve.assert_not_called()
            self.assertEqual(run.call_args.args[0],self.browser_intent)
            self.assertNotIn("browser_receipt",run.call_args.kwargs)

    def test_browser_base_grant_required_before_identity(self):
        self.approve()
        self.values["SATOU_CAPRI_SUITE_BROWSER"]="off"
        self.save()
        with patch("satou.tools.ciae_browser_receipt_h41.resolve_approval") as resolve, \
             patch("satou.tools.capri_local_tool_consent_h36c7b.execute_suite") as run:
            with self.assertRaises(PermissionError):
                execute(self.settings,BROWSER_TOOL,root=self.root,intent=self.browser_intent)
            resolve.assert_not_called()
            run.assert_not_called()


if __name__=="__main__":
    unittest.main()
