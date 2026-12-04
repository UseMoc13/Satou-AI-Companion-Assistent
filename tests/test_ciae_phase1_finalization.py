"""Phase 1 finalization: review is not execution; status is session-local."""
import json
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch

from satou.voice import ciae_intent_review_runtime as review
from satou.voice import ciae_task_status as status
from satou.voice.capri_desktop_suite_voice_h36 import recognize,respond
from satou.voice.capri_local_tool_routing_h36c7b import runtime_intent,finish,revoke
from satou.tools.ciae_task_plan import classify_plan
from satou.tools.capri_local_tool_consent_h36c7b import MODE,TERMS,VERSION,GRANTS

TEXT="Munculin Firefox dong."
RAW=json.dumps({"steps":[{"action":"launch","app":"firefox"}]})
VERIFIED={"ok":True,"reason":"verified","message":"fixture"}
UNVERIFIED={"ok":True,"reason":"unverified","message":"fixture"}


class ReviewTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.settings=SimpleNamespace(character_id="capri",assistant_enabled=True,
            capri_agent_desktop_tools_enabled=True,capri_local_tool_mode="auto",
            capri_local_tool_terms=VERSION,capri_intent_review=review.VERSION)
        self.values={MODE:"auto",TERMS:VERSION,review.KEY:review.VERSION,
                     **{key:"false" for key,_ in GRANTS.values()}}
        self.save()

    def save(self):
        (self.root/".env").write_text("\n".join(k+"="+v for k,v in self.values.items()),encoding="utf-8")

    def test_default_off_and_live_receipt(self):
        self.assertTrue(review.enabled(self.settings,root=self.root))
        self.values[review.KEY]="off"
        self.save()
        self.assertFalse(review.enabled(self.settings,root=self.root))
        self.values[review.KEY]=review.VERSION
        self.save()
        self.settings.capri_intent_review="off"
        self.assertFalse(review.enabled(self.settings,root=self.root))

    def test_candidate_bounded_not_ordinary_chat(self):
        self.assertTrue(review.candidate(self.settings,TEXT))
        for text in ("Hari ini aku capek","Buat puisi","Jangan buka Firefox",
                     "Buka Firefox jika siap","Buka Firefox atau Chrome","Buka aplikasi yang tadi",
                     "Buka Firefox?","Kirim password lewat Firefox","Buka C:/firefox.exe"):
            self.assertFalse(review.candidate(self.settings,text),text)

    def test_review_never_calls_provider_without_live_permission(self):
        self.values[review.KEY]="off"
        self.save()
        send=Mock(return_value=RAW)
        self.assertEqual(review.review_text(self.settings,TEXT,allowed=lambda:True,
                         propose_fn=send,root=self.root),review.CANCELLED)
        send.assert_not_called()

    def test_canonical_review_only(self):
        send=Mock(return_value=RAW)
        message=review.review_text(self.settings,TEXT,allowed=lambda:True,
                                  propose_fn=send,root=self.root)
        self.assertIn("Buka firefox",message)
        self.assertIn("Belum aku jalankan",message)
        send.assert_called_once_with(TEXT,opt_in=True,profile="no-think-256",timeout=30)

    def test_revocation_after_inference_discards_proposal(self):
        def send(*args,**kwargs):
            self.values[review.KEY]="off"
            self.save()
            return RAW
        self.assertEqual(review.review_text(self.settings,TEXT,allowed=lambda:True,
                         propose_fn=send,root=self.root),review.CANCELLED)

    def test_cancel_after_inference_discards_proposal(self):
        cancelled=threading.Event()
        def send(*args,**kwargs):
            cancelled.set()
            return RAW
        self.assertEqual(review.review_text(self.settings,TEXT,allowed=lambda:not cancelled.is_set(),
                         propose_fn=send,root=self.root),review.CANCELLED)

    def test_invalid_model_or_timeout_has_no_action(self):
        for send in (Mock(return_value='{"steps":[{"action":"launch","app":"cmd"}]}'),
                     Mock(side_effect=ValueError("provider_timeout"))):
            self.assertEqual(review.review_text(self.settings,TEXT,allowed=lambda:True,
                             propose_fn=send,root=self.root),review.FAIL)

    def test_voice_recognition_and_fast_path_precedence(self):
        self.settings.capri_suite_app_launch="ciae-app-v1"
        with patch("satou.voice.capri_desktop_suite_voice_h36.capability_answer",return_value=None):
            self.assertEqual(recognize(self.settings,TEXT),("intent_review",TEXT))
            fast=recognize(self.settings,"Buka Firefox")
            self.assertEqual(fast[0],"run")
            self.assertEqual(fast[1],runtime_intent(self.settings,"Buka Firefox")[0])

    def test_voice_unconfirmed_never_calls_model(self):
        with patch("satou.voice.ciae_intent_review_runtime.review_text") as send:
            self.assertIsNone(respond(None,("intent_review",TEXT),threading.Event(),
                                      confirmed=False,feed=None))
            send.assert_not_called()

    def test_confirmed_voice_only_review_not_execute(self):
        feed=SimpleNamespace(_closed=False)
        cancel=threading.Event()
        engine=SimpleNamespace(settings=self.settings,_cancel=cancel,_visual_feed=feed)
        with patch("satou.voice.capri_desktop_suite_voice_h36._available",return_value=True), \
             patch("satou.voice.capri_desktop_suite_voice_h36.group_granted",return_value=True), \
             patch("satou.voice.ciae_intent_review_runtime.review_text",return_value="fixture") as send, \
             patch("satou.voice.capri_desktop_suite_voice_h36.execute") as dispatch:
            result=respond(engine,("intent_review",TEXT),cancel,confirmed=True,feed=feed)
            self.assertEqual(result[0],"fixture")
            send.assert_called_once()
            dispatch.assert_not_called()

    def test_review_completion_uses_same_pending_token(self):
        feed=Mock(_closed=False)
        cancel=threading.Event()
        payload=("chat-review",review.TOOL,cancel,feed,self.settings,"fixture")
        engine=SimpleNamespace(settings=self.settings,_cancel=cancel,_visual_feed=feed,
                               _capri_local_tool_pending=payload[:5])
        with patch("satou.voice.capri_local_tool_routing_h36c7b._available",return_value=True), \
             patch("satou.voice.ciae_intent_review_runtime.enabled",return_value=True), \
             patch("satou.voice.capri_local_tool_routing_h36c7b.execute") as dispatch:
            finish(engine,payload)
            finish(engine,payload)
            feed.publish_result.assert_called_once_with("chat-review","fixture",error=False)
            dispatch.assert_not_called()

    def test_revoked_review_drops_late_completion(self):
        feed=Mock(_closed=False)
        cancel=threading.Event()
        payload=("chat-review",review.TOOL,cancel,feed,self.settings,"stale")
        engine=SimpleNamespace(settings=self.settings,_cancel=cancel,_visual_feed=feed,
                               _capri_local_tool_pending=payload[:5])
        revoke(engine)
        self.assertTrue(cancel.is_set())
        finish(engine,payload)
        feed.publish_result.assert_called_once_with("chat-review",review.CANCELLED,error=True)


class StatusTests(unittest.TestCase):
    def setUp(self):
        self.engine=SimpleNamespace(settings=object(),_visual_feed=object())
        self.grant=patch("satou.tools.capri_local_tool_consent_h36c7b.granted",return_value=True)
        self.grant.start()
        self.addCleanup(self.grant.stop)

    def test_fixed_progress_only(self):
        self.assertIn("Langkah 1/2",status.progress_message(1,2,"agent_desktop_registered_launch"))
        self.assertIsNone(status.progress_message(0,2,"agent_desktop_registered_launch"))
        self.assertIsNone(status.progress_message(1,5,"agent_desktop_registered_launch"))
        self.assertIsNone(status.progress_message(1,2,"private/path"))

    def test_last_task_outcome_and_final_app(self):
        intent=classify_plan("Buka Firefox lalu besarkan jendelanya")
        status.remember(self.engine,status.PLAN,VERIFIED,intent=intent)
        answer=status.last_answer(self.engine)
        self.assertIn("terverifikasi",answer)
        self.assertIn("maximize firefox",answer)

    def test_navigation_does_not_store_query_or_claim_page(self):
        intent=classify_plan("Buka Firefox lalu cari private fixture di YouTube di Firefox")
        self.assertIsNotNone(intent)
        status.remember(self.engine,status.PLAN,UNVERIFIED,intent=intent)
        answer=status.last_answer(self.engine)
        self.assertIn("belum terverifikasi",answer)
        self.assertNotIn("private fixture",repr(self.engine._ciae_last_task))
        self.assertIn("youtube",answer)

    def test_expiry_and_revocation(self):
        status.remember(self.engine,status.PLAN,VERIFIED)
        with patch("satou.voice.ciae_task_status.time.monotonic",return_value=self.engine._ciae_last_task[2]+1):
            self.assertIn("belum punya",status.last_answer(self.engine))
        status.remember(self.engine,status.PLAN,VERIFIED)
        with patch("satou.tools.capri_local_tool_consent_h36c7b.granted",return_value=False):
            self.assertIn("belum punya",status.last_answer(self.engine))

    def test_stop_and_status_exact_not_conversation(self):
        self.assertTrue(status.is_stop("Hentikan tugas!"))
        self.assertFalse(status.is_stop("Apa arti hentikan tugas?"))
        self.assertTrue(status.is_query("Apa hasil tugas terakhir?"))
        self.assertFalse(status.is_query("Ceritakan hasil tugas terakhir dan buka Chrome"))


if __name__=="__main__":
    unittest.main()
