import json
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from satou.voice.capri_living_conversation import (
    validate_packet, completed_invitation, resolve, consume, cancel_owned, passive_reminder_event,
)

ID="acevoice-"+"a"*32
OTHER="acevoice-"+"b"*32

def packet(payload, ident=ID):
    return json.dumps(dict(version=1,type="living.voice.control",request_id=ident,payload=payload))

class LivingConversationTests(unittest.TestCase):
    def test_strict_wire(self):
        self.assertEqual(validate_packet(packet(dict(action="play",cue="living-talk-a",preview=False))),
                         (ID,"play","living-talk-a",False))
        self.assertEqual(validate_packet(packet(dict(action="cancel"))),(ID,"cancel","",False))
        for p in (dict(action="play",cue="close",preview=False),
                  dict(action="play",cue="living-talk-a",preview=0),
                  dict(action="play",cue="living-talk-a",preview=False,text="secret"),
                  dict(action="cancel",cue="living-talk-a")):
            self.assertIsNone(validate_packet(packet(p)))
        self.assertIsNone(validate_packet(packet(dict(action="cancel"),"other")))

    def test_completed_only_not_preview_or_startup(self):
        for cue,preview,outcome in (("living-talk-a",True,"completed"),
                                   ("living-start-a",False,"completed"),
                                   ("living-talk-a",False,"cancelled"),
                                   ("living-talk-a",False,"failed"),
                                   ("living-talk-a",False,"rejected")):
            self.assertIsNone(completed_invitation(ID,cue,preview,outcome,10))
        self.assertIsNotNone(completed_invitation(ID,"living-talk-a",False,"completed",10))

    def test_short_answers_and_expiry(self):
        inv=completed_invitation(ID,"living-talk-a",False,"completed",10)
        self.assertIn("?",resolve(inv,"Boleh, tentang apa?",11))
        self.assertIn("tenang",resolve(inv,"Nanti saja.",11))
        for text,now in (("Boleh buka Firefox",11),("ya\nklik",11),("ya",9),("ya",100),("ya",float("nan"))):
            self.assertIsNone(resolve(inv,text,now))

    def test_new_cues_keep_their_topic_after_an_acceptance(self):
        for cue, word in (("small-win", "kemenangan"), ("soundtrack", "lagu"),
                          ("odd-idea", "desktop"), ("plot-twist", "tak terduga"),
                          ("breather", "lega"), ("curiosity", "penasaran")):
            with self.subTest(cue=cue):
                wire_cue = "living-talk-" + cue
                self.assertEqual(
                    validate_packet(packet(dict(action="play", cue=wire_cue, preview=False))),
                    (ID, "play", wire_cue, False))
                self.assertIsNone(completed_invitation(ID, wire_cue, True, "completed", 10))
                inv = completed_invitation(ID, wire_cue, False, "completed", 10)
                self.assertIn(word, resolve(inv, "Yuk ngobrol.", 11).lower())
                self.assertIn("tenang", resolve(inv, "Nggak dulu.", 11))
                self.assertIsNone(resolve(inv, "Boleh buka Firefox", 11))

    def test_consume_once_and_no_synthetic_history(self):
        e=SimpleNamespace(settings=SimpleNamespace(character_id="capri"),assistant=object(),
                          _living_invitation=completed_invitation(ID,"living-talk-a",False,"completed",10),
                          _publish_guided_options=lambda:None)
        with patch("satou.core.groq_chat_gateway_h39.clear_history_after_external_answer") as clear:
            self.assertIsNotNone(consume(e,"boleh",11))
            self.assertIsNone(consume(e,"boleh",12))
            clear.assert_called_once_with(e.assistant)
        self.assertIsNone(e._living_invitation)

    def test_acceptance_then_followup_is_left_to_normal_chat(self):
        e=SimpleNamespace(settings=SimpleNamespace(character_id="capri"),assistant=object(),
                          _living_invitation=completed_invitation(
                              ID,"living-talk-odd-idea",False,"completed",10),
                          _publish_guided_options=lambda:None)
        with patch("satou.core.groq_chat_gateway_h39.clear_history_after_external_answer"):
            self.assertIn("desktop", consume(e,"Gas ngobrol!",11).lower())
            # The local invitation is one-shot. A real answer to Capri's
            # follow-up question proceeds through the ordinary chat route.
            self.assertIsNone(consume(e,"Aku mau tombol mute buat notifikasi.",12))
        self.assertIsNone(e._living_invitation)

    def test_living_control_policy_is_connected_to_settings_and_desktop(self):
        root = __import__("pathlib").Path(__file__).resolve().parents[1]
        policy = (root / "apps/satou-desktop/CapriLivingControlPolicy.cs").read_text(encoding="utf-8")
        runtime = (root / "apps/satou-desktop/AvatarForm.CapriLiving.cs").read_text(encoding="utf-8")
        settings = (root / "apps/satou-desktop/SettingsForm.CapriLiving.cs").read_text(encoding="utf-8")
        schedule = (root / "apps/satou-desktop/CapriLivingSchedule.cs").read_text(encoding="utf-8")
        self.assertIn("new(true, true, true, 3, 8, 30, 100)", schedule)
        self.assertIn("ChatterDueAt", schedule)
        self.assertIn("ConversationDueAt", schedule)
        self.assertIn("living-chatter", schedule)
        self.assertIn("v.Length is not (5 or 7)", schedule)
        self.assertIn("deferDue", schedule)
        self.assertIn("if (conversationDue)", schedule)
        self.assertIn("return CapriLivingEvent.Speech", schedule)
        self.assertIn("return CapriLivingEvent.Chatter", schedule)
        self.assertIn("living-pause", policy)
        self.assertIn("living-delay", policy)
        self.assertIn("living-resume", policy)
        self.assertIn("livingPauseUntil", runtime)
        self.assertIn("Default 3 menit", settings)
        self.assertIn("Default 8 menit", settings)
        self.assertIn("Default 30 detik", settings)
        self.assertIn("Default 100 detik", settings)
        self.assertIn("PREVIEW RANDOM IDLE CHATTER", settings)
        self.assertIn("chat langsung tetap aktif", settings)
        self.assertIn("DIAMKAN CAPRI SEMENTARA", settings)
        self.assertIn("IZINKAN CAPRI BERBICARA LAGI", settings)

    def test_unrelated_consumes_context(self):
        e=SimpleNamespace(settings=SimpleNamespace(character_id="capri"),
                          _living_invitation=completed_invitation(ID,"living-talk-a",False,"completed",10))
        self.assertIsNone(consume(e,"jelaskan Python",11))
        self.assertIsNone(e._living_invitation)

    def test_cancel_exact_owner_only(self):
        cancel=threading.Event()
        e=SimpleNamespace(_cancel=cancel,_living_voice_owner=(ID,"living-talk-a",False,cancel))
        self.assertFalse(cancel_owned(e,OTHER))
        self.assertFalse(cancel.is_set())
        self.assertTrue(cancel_owned(e,ID))
        self.assertTrue(cancel.is_set())
        e._cancel=threading.Event()
        self.assertFalse(cancel_owned(e,ID))
        self.assertFalse(e._cancel.is_set())

    def test_cancel_completed_invitation(self):
        inv=completed_invitation(ID,"living-talk-a",False,"completed",10)
        e=SimpleNamespace(_living_invitation=inv)
        cancel_owned(e,OTHER)
        self.assertIs(e._living_invitation,inv)
        cancel_owned(e,ID)
        self.assertIsNone(e._living_invitation)

    def test_passive_reminder_schema_and_feed(self):
        feed=object()
        ident="productivity-"+"a"*32
        for data in ({"action":"notification.poll"}, {"action":"notification.shown","ticket":"b"*32}):
            self.assertTrue(passive_reminder_event("workspace_change",(ident,data,feed),feed))
            self.assertFalse(passive_reminder_event("workspace_change",(ident,data,object()),feed))
        for data in ({"action":"notification.poll","extra":True},
                     {"action":"notification.shown","ticket":"bad"},
                     {"action":"confirm","token":"b"*32,"accepted":True}):
            self.assertFalse(passive_reminder_event("workspace_change",(ident,data,feed),feed))
        self.assertFalse(passive_reminder_event("workspace_change",("bad",{"action":"notification.poll"},feed),feed))

    def test_owner_loop_passive_reminder_does_not_cancel_living(self):
        from satou.voice.engine import VoiceEngine
        feed=object()
        cancel=threading.Event()
        delivered=[]
        inv=completed_invitation(ID,"living-talk-a",False,"completed",10)
        e=SimpleNamespace(_visual_feed=feed,_cancel=cancel,
                          _living_voice_owner=(ID,"living-start-a",False,cancel),
                          _living_invitation=inv,_handle_workspace_change=delivered.append)
        for data in ({"action":"notification.poll"}, {"action":"notification.shown","ticket":"b"*32}):
            payload=("productivity-"+"a"*32,data,feed)
            self.assertTrue(VoiceEngine._handle(e,"workspace_change",payload))
            self.assertEqual(delivered[-1],payload)
            self.assertFalse(cancel.is_set())
            self.assertIs(e._living_invitation,inv)
        self.assertEqual(len(delivered),2)

    def test_scoped_cancel_still_interrupts(self):
        cancel=threading.Event()
        e=SimpleNamespace(_cancel=cancel,_living_voice_owner=(ID,"living-start-a",False,cancel))
        self.assertTrue(cancel_owned(e,ID,reason="desktop_scoped"))
        self.assertTrue(cancel.is_set())
