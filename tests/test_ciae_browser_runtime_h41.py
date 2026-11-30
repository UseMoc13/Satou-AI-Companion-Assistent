"""H41 runtime gateway regression; no browser or model actually launched."""
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from satou.tools.agent_desktop_suite_catalog_h36 import (
    BROWSER_TOOL, BROWSER_VERSION, VERSION as SUITE_VERSION, classify, classify_browser, request,
)
from satou.tools.agent_desktop_suite_adapter_h36 import execute, validate_intent, validated_result
from satou.tools.capri_local_tool_consent_h36c7b import (
    MODE, TERMS, VERSION, GRANTS, granted, request_granted, execute as authorized_execute,
)
from satou.tools.ciae_browser_delivery_h41 import Delivery
from satou.voice.capri_local_tool_routing_h36c7b import route_intent
from satou.voice.capri_desktop_suite_voice_h36 import recognize, respond


class BrowserGatewayTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.settings=SimpleNamespace(character_id="capri", assistant_enabled=True,
            capri_agent_desktop_tools_enabled=True, capri_local_tool_mode="auto",
            capri_local_tool_terms=VERSION, workspace=self.root,
            capri_suite_browser=BROWSER_VERSION, capri_suite_windows=SUITE_VERSION,
            capri_suite_voice=SUITE_VERSION)
        self.values={MODE:"auto",TERMS:VERSION,**{key:"false" for key,_ in GRANTS.values()},
                     "SATOU_CAPRI_SUITE_WINDOWS":SUITE_VERSION,
                     "SATOU_CAPRI_SUITE_VOICE":SUITE_VERSION}
        self.intent=classify_browser("Buka YouTube di browser")
        self.save()

    def save(self):
        (self.root/".env").write_text("\n".join(k+"="+v for k,v in self.values.items()),encoding="utf-8")

    def test_browser_requires_separate_receipt_startup_and_live(self):
        self.assertTrue(granted(self.settings,"agent_desktop_launch",root=self.root))
        self.assertFalse(granted(self.settings,BROWSER_TOOL,root=self.root))
        self.values["SATOU_CAPRI_SUITE_BROWSER"]=BROWSER_VERSION
        self.save()
        self.assertTrue(request_granted(self.settings,self.intent,root=self.root))
        self.settings.capri_suite_browser="off"
        self.assertFalse(granted(self.settings,BROWSER_TOOL,root=self.root))
        self.settings.capri_suite_browser=BROWSER_VERSION
        self.values["SATOU_CAPRI_SUITE_BROWSER"]="off"
        self.save()
        self.assertFalse(granted(self.settings,BROWSER_TOOL,root=self.root))

    def test_legacy_receipt_not_browser_permission(self):
        self.values["SATOU_CAPRI_SUITE_BROWSER"]=SUITE_VERSION
        self.save()
        self.assertFalse(granted(self.settings,BROWSER_TOOL,root=self.root))

    def test_denial_precedes_execution_and_live_callback(self):
        with patch("satou.tools.capri_local_tool_consent_h36c7b.execute_suite") as dispatch:
            with self.assertRaises(PermissionError):
                authorized_execute(self.settings,BROWSER_TOOL,root=self.root,intent=self.intent)
            dispatch.assert_not_called()
            self.values["SATOU_CAPRI_SUITE_BROWSER"]=BROWSER_VERSION
            self.save()
            def fake(intent,workspace,authorize):
                self.assertTrue(authorize())
                self.values["SATOU_CAPRI_SUITE_BROWSER"]="off"
                self.save()
                self.assertFalse(authorize())
                return {"ok":False,"reason":"cancelled","message":"Izin dicabut."}
            dispatch.side_effect=fake
            out=authorized_execute(self.settings,BROWSER_TOOL,root=self.root,intent=self.intent)
            self.assertEqual(out["reason"],"cancelled")
            dispatch.assert_called_once()

    def test_default_delivery_no_cli_and_unverified(self):
        def forbidden(*args,**kwargs):
            self.fail("legacy CLI invoked")
        with patch("satou.tools.ciae_browser_delivery_h41.deliver",
                   return_value=Delivery("delivered_unverified","Permintaan dikirim; halaman belum terverifikasi.")) as send:
            out=execute(self.intent,self.root,lambda:True,platform="win32",locate=forbidden,runner=forbidden)
        self.assertEqual(out["reason"],"unverified")
        self.assertTrue(out["ok"])
        self.assertIsNotNone(validated_result(out))
        send.assert_called_once()
        self.assertEqual(send.call_args.args[1].browser,"default")

    def test_explicit_browser_never_silently_falls_back(self):
        intent=classify_browser("Buka YouTube di Firefox")
        self.assertTrue(validate_intent(intent))
        with patch("satou.tools.ciae_browser_delivery_h41.deliver") as send:
            out=execute(intent,self.root,lambda:True,platform="win32")
        self.assertFalse(out["ok"])
        self.assertEqual(out["reason"],"unsupported_target")
        send.assert_not_called()

    def test_browser_not_raw_model_or_sequence(self):
        self.assertIsNone(classify("Buka YouTube di browser"))
        self.assertFalse(validate_intent(request(BROWSER_TOOL,"https://example.com")))
        self.assertFalse(validate_intent(request(BROWSER_TOOL,"Jangan buka YouTube")))
        self.assertFalse(validate_intent(request("agent_desktop_sequence",self.intent,
                                                  request("agent_desktop_wait",2))))
        for text in ("Buka YouTube di browser","Buka yotube di browser","Buka beranda YouTube-ku"):
            item,suggestion=route_intent(text)
            self.assertEqual(item.tool_id,BROWSER_TOOL)
            self.assertFalse(suggestion)
        self.assertIsNone(route_intent("Jangan buka YouTube")[0])

    def test_suggestion_and_voice_require_review(self):
        item,suggest=route_intent("Tool apa yang cocok untuk membuka YouTube di browser")
        self.assertEqual(item.tool_id,BROWSER_TOOL)
        self.assertTrue(suggest)
        recognized=recognize(self.settings,"Buka YouTube di browser")
        self.assertEqual(recognized[0],"run")
        self.assertEqual(recognized[1].tool_id,BROWSER_TOOL)
        with patch("satou.voice.capri_desktop_suite_voice_h36.execute") as send:
            self.assertIsNone(respond(None,recognized,threading.Event(),confirmed=False,feed=None))
        send.assert_not_called()


if __name__=="__main__":
    unittest.main()
