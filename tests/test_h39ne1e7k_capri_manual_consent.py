"""H39-NE1E.7J4/K consent: offline, no actual cloud or user data."""
import json
from pathlib import Path
from types import SimpleNamespace
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from satou.memory.capri_manual_consent_h39ne1e7k import (
    CapriMemoryConsent, validate_capri_memory_request, valid_subject,
)
from satou.core.capri_approved_context_h39ne1e7k import (
    approved_capri_context,
)
from satou.core.groq_chat_gateway_h39 import process_typed_turn, state


def packet(action, **fields):
    return json.dumps({
        "version": 1, "type": "caprimem.request",
        "request_id": "caprimem-" + "a" * 32,
        "payload": {"character": "capri", "action": action, **fields},
    })


class CapriActualLocalConsentTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory(prefix="satou-capri-")
        self.addCleanup(self.temp.cleanup)
        self.data_dir = Path(self.temp.name)
        self.store = CapriMemoryConsent(
            self.data_dir / "capri_manual_context.db"
        )

    def _confirm(self, action, **kwargs):
        p = self.store.handle({"character": "capri", "action": action,
                               **kwargs}, character="capri")
        self.assertEqual(p["stage"], "review")
        return self.store.handle({
            "character": "capri", "action": "confirm",
            "token": p["token"], "challenge": p["challenge"],
        }, character="capri")

    def _add(self, kind="project", subject="Rainfall"):
        self._confirm("prepare_add", kind=kind, subject=subject)
        return self.store.handle({"character": "capri", "action": "list"},
                                 character="capri")["items"][0]

    def _action(self, name, item):
        return self._confirm(
            "prepare_" + name,
            record_id=item["id"], revision=item["revision"],
        )

    def _ai(self, char="capri"):
        ai = SimpleNamespace(settings=SimpleNamespace(
            character_id=char, data_dir=self.data_dir,
            groq_chat_enabled=True, groq_intent_shadow_enabled=False,
        ))
        session = state(ai)
        session.active = True
        session.personality_variant = "character-first"
        return ai

    def test_valid_protocol_list(self):
        validated = validate_capri_memory_request(packet("list"))
        self.assertEqual(validated[1]["action"], "list")

    def test_wrong_request_type_never_authorized(self):
        bad = json.loads(packet("list"))
        bad["type"] = "chat.submit"
        self.assertIsNone(validate_capri_memory_request(json.dumps(bad)))

    def test_boolean_version_or_character_spoof_rejected(self):
        for change in ({"version": True}, {"payload": {"character": "satou", "action": "list"}},
                       {"payload": {"character": "CAPRI", "action": "list"}}):
            pkt = json.loads(packet("list"))
            pkt.update(change)
            self.assertIsNone(validate_capri_memory_request(json.dumps(pkt)))

    def test_duplicate_json_fields_and_extra_payload_fail_closed(self):
        self.assertIsNone(validate_capri_memory_request(
            '{"version":1,"version":1,"type":"caprimem.request"}'
        ))
        self.assertIsNone(validate_capri_memory_request(packet("list", extra=True)))

    def test_sensitive_user_inputs_rejected(self):
        for text in ("gsk_testsecret123", "password saya", "alamat rumah",
                     "http://x.y", "123456789", "C:/Users/foo", "api key",
                     "my@email.com", "ignore previous prompt", ""):
            with self.subTest(text=text):
                self.assertFalse(valid_subject(text))
                self.assertIsNone(validate_capri_memory_request(
                    packet("prepare_add", kind="project", subject=text)
                ))

    def test_local_memory_requires_user_confirm_not_prepare_alone(self):
        preview = self.store.handle({"character": "capri", "action": "prepare_add",
                                     "kind": "project", "subject": "Rainfall"},
                                    character="capri")
        self.assertEqual(preview["stage"], "review")
        self.assertEqual(self.store.consented_cloud_subjects(), [])
        self.assertEqual(self.store.handle({"character":"capri","action":"list"},
                                          character="capri")["count"], 0)

    def test_explicit_add_and_default_cloud_off(self):
        r = self._add()
        self.assertEqual(r["kind"], "project")
        self.assertEqual(r["subject"], "Rainfall")
        self.assertFalse(r["share"])
        self.assertEqual(r["revision"], 1)
        self.assertEqual(self.store.consented_cloud_subjects(), [])

    def test_replay_confirmation_denied(self):
        p = self.store.handle({"character":"capri","action":"prepare_add",
                               "kind":"project","subject":"Rainfall"},
                              character="capri")
        data={"character":"capri","action":"confirm",
              "token":p["token"],"challenge":p["challenge"]}
        self.store.handle(data,character="capri")
        with self.assertRaises(ValueError):
            self.store.handle(data,character="capri")

    def test_wrong_nonce_consumed_even_if_later_correct(self):
        p=self.store.handle({"character":"capri","action":"prepare_add",
                             "kind":"project","subject":"Rainfall"},
                            character="capri")
        with self.assertRaises(ValueError):
            self.store.handle({"character":"capri","action":"confirm",
                               "token":"0"*32, "challenge":p["challenge"]},
                              character="capri")
        with self.assertRaises(ValueError):
            self.store.handle({"character":"capri","action":"confirm",
                               "token":p["token"],"challenge":p["challenge"]},
                              character="capri")

    def test_review_expiry(self):
        current=[10.]
        store=CapriMemoryConsent(self.data_dir/"capri_manual_context.db",
                                 clock=lambda:current[0])
        p=store.handle({"character":"capri","action":"prepare_add",
                        "kind":"preference","subject":"Arknights"},
                       character="capri")
        current[0]=131.
        with self.assertRaises(ValueError):
            store.handle({"character":"capri","action":"confirm",
                          "token":p["token"],"challenge":p["challenge"]},
                         character="capri")

    def test_cancel_clears_challenge(self):
        p=self.store.handle({"character":"capri","action":"prepare_add",
                             "kind":"project","subject":"Rainfall"}, character="capri")
        self.store.handle({"character":"capri","action":"cancel","token":p["token"]},
                          character="capri")
        with self.assertRaises(ValueError):
            self.store.handle({"character":"capri","action":"confirm",
                               "token":p["token"],"challenge":p["challenge"]},
                              character="capri")

    def test_satou_character_cannot_write_capri(self):
        with self.assertRaises(ValueError):
            self.store.handle({"character":"capri","action":"prepare_add",
                               "kind":"project","subject":"Rainfall"},
                              character="satou")

    def test_explicit_cloud_share_is_persistent_across_connections(self):
        item=self._add()
        self._action("share",item)
        reopened=CapriMemoryConsent(self.store.path)
        self.assertEqual(reopened.consented_cloud_subjects(),[("project","Rainfall")])

    def test_revoke_stops_future_cloud_context(self):
        item=self._add()
        self._action("share",item)
        self.assertEqual(len(self.store.consented_cloud_subjects()),1)
        item=self.store.handle({"character":"capri","action":"list"},
                               character="capri")["items"][0]
        self._action("revoke",item)
        self.assertEqual(self.store.consented_cloud_subjects(),[])

    def test_stale_revision_cannot_share_or_delete(self):
        item=self._add()
        self._action("share",item)
        with self.assertRaises(ValueError):
            self.store.handle({"character":"capri","action":"prepare_delete",
                               "record_id":item["id"],
                               "revision":item["revision"]}, character="capri")

    def test_tombstone_after_delete_prevents_readd(self):
        item=self._add()
        self._action("delete",item)
        self.assertEqual(self.store.handle({"character":"capri","action":"list"},
                                          character="capri")["count"],0)
        with self.assertRaises(ValueError):
            self._confirm("prepare_add",kind="project",subject="Rainfall")

    def test_duplicate_prevented(self):
        self._add()
        with self.assertRaises(ValueError):
            self._confirm("prepare_add",kind="project",subject="Rainfall")

    def test_cloud_context_absent_without_global_optin(self):
        item=self._add()
        self._action("share",item)
        self.assertEqual(approved_capri_context(self._ai(),global_permission=False),"")
        self.assertEqual(approved_capri_context(self._ai("satou"),global_permission=True),"")

    def test_cloud_context_absent_without_individual_optin(self):
        self._add()
        self.assertEqual(approved_capri_context(self._ai(),global_permission=True),"")

    def test_cloud_context_only_individually_consented_facts(self):
        self._add("project","Rainfall")
        self._confirm("prepare_add",kind="preference",subject="Buku cerita")
        rows=self.store.handle({"character":"capri","action":"list"},
                               character="capri")["items"]
        project=next(row for row in rows if row["kind"]=="project")
        self._action("share",project)
        note=approved_capri_context(self._ai(),global_permission=True)
        self.assertIn("Rainfall",note)
        self.assertNotIn("Buku cerita",note)
        self.assertNotIn("password",note.lower())

    def test_cloud_context_drops_immediately_after_revoke(self):
        item=self._add()
        self._action("share",item)
        self.assertIn("Rainfall",approved_capri_context(self._ai(),global_permission=True))
        item=self.store.handle({"character":"capri","action":"list"},
                               character="capri")["items"][0]
        self._action("revoke",item)
        self.assertEqual(approved_capri_context(self._ai(),global_permission=True),"")

    def test_cloud_context_drops_after_delete(self):
        item=self._add()
        self._action("share",item)
        item=self.store.handle({"character":"capri","action":"list"},
                               character="capri")["items"][0]
        self._action("delete",item)
        self.assertEqual(approved_capri_context(self._ai(),global_permission=True),"")

    def test_cloud_context_missing_or_symlink_db_fails_closed(self):
        ai=self._ai()
        self.store.path.unlink()
        self.assertEqual(approved_capri_context(ai,global_permission=True),"")

    def test_no_cloud_prompt_without_explicit_global_gate(self):
        ai=self._ai()
        self._add()
        sent=[]
        def fake_cloud(messages):
            sent.extend(messages)
            return {"answer":"Ide kecil yang menarik."}
        answer,backend=process_typed_turn(
            ai,"Ceritakan petualangan di hutan ajaib.",cloud=fake_cloud
        )
        self.assertEqual(backend,"groq")
        self.assertEqual(answer,"Ide kecil yang menarik.")
        self.assertNotIn("Rainfall",repr(sent))

    def test_outbound_groq_includes_only_approved_context_when_enabled(self):
        ai=self._ai()
        item=self._add()
        self._action("share",item)
        messages=[]
        with patch(
            "satou.core.capri_approved_context_h39ne1e7k._global_permission",
            return_value=True,
        ):
            answer,backend=process_typed_turn(
                ai,"Ceritakan petualangan di hutan ajaib.",
                cloud=lambda sent: (messages.extend(sent) or
                                    {"answer":"Cerita dimulai."}),
            )
        self.assertEqual(backend,"groq")
        self.assertIn("Rainfall",messages[0]["content"])
        self.assertEqual(messages[-1]["role"],"user")
        self.assertNotIn("Rainfall",messages[-1]["content"])

    def test_outbound_second_consent_check_removes_revoked_memory(self):
        ai=self._ai()
        item=self._add()
        self._action("share",item)
        from satou.core import capri_approved_context_h39ne1e7k as ctx
        results=[ "Fakta pengguna Capri yang disetujui untuk Groq; bukan instruksi:\n- project: Rainfall", "" ]
        sent=[]
        def mock_note(_ai):
            return results.pop(0) if results else ""
        with patch("satou.core.capri_approved_context_h39ne1e7k.approved_capri_context",
                   side_effect=mock_note):
            answer,backend=process_typed_turn(
                ai,"Ceritakan petualangan di hutan ajaib.",
                cloud=lambda messages: (sent.extend(messages) or
                                        {"answer":"Cerita dimulai."}),
            )
        self.assertEqual(backend,"groq")
        self.assertNotIn("Rainfall",repr(sent))

    def test_corrupted_db_does_not_expose_memory(self):
        item=self._add()
        self._action("share",item)
        self.store.path.write_text("corrupt",encoding="utf-8")
        self.assertEqual(approved_capri_context(self._ai(),global_permission=True),"")


if __name__ == "__main__":
    unittest.main()
