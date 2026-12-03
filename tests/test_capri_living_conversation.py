import json
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from satou.voice.capri_living_conversation import (
    validate_packet, completed_invitation, resolve, consume, cancel_owned,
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

    def test_consume_once_and_no_synthetic_history(self):
        e=SimpleNamespace(settings=SimpleNamespace(character_id="capri"),assistant=object(),
                          _living_invitation=completed_invitation(ID,"living-talk-a",False,"completed",10),
                          _publish_guided_options=lambda:None)
        with patch("satou.core.groq_chat_gateway_h39.clear_history_after_external_answer") as clear:
            self.assertIsNotNone(consume(e,"boleh",11))
            self.assertIsNone(consume(e,"boleh",12))
            clear.assert_called_once_with(e.assistant)
        self.assertIsNone(e._living_invitation)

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
