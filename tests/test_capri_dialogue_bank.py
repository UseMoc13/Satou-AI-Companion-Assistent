"""Offline dialogue catalog coverage and selective audio cache invalidation."""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from threading import Event
from satou.voice import dialogue_bank as bank
from satou.voice import audio_bank_manager as audio_bank
from satou.voice import ace_action_audio as ace, aie_headpat_audio as headpat
from satou.tools.ciae_action_feedback import CACHEABLE, ACTION_TOOLS
from satou.voice import ciae_action_audio as ciae
from satou.voice.confirmation_style import review_message
from satou.core.personality_profiles import DEFAULTS
from satou.core.capri_avatar_presence_h39ne1f2 import grounded_avatar_reply
from satou.voice.capri_living_conversation import TOPIC_REPLIES, completed_invitation, resolve

ROOT=Path(__file__).resolve().parents[1]

class DialogueTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        (self.root/"config").mkdir()
        (self.root/"config"/"capri-dialogue.defaults.json").write_bytes((ROOT/"config"/"capri-dialogue.defaults.json").read_bytes())
        (self.root/"config"/"capri-dialogue.migration-v1.json").write_bytes((ROOT/"config"/"capri-dialogue.migration-v1.json").read_bytes())
        self.file=self.root/"workspace"/"avatar"/"capri-dialogue.json"
        self.file.parent.mkdir(parents=True)
        self.settings=SimpleNamespace(character_id="capri",tts_backend="supertonic",supertonic_steps=7)
        self.patch=patch("satou.voice.dialogue_bank.root_path",return_value=self.root)
        self.patch.start()
        self.addCleanup(self.patch.stop)
        self.addCleanup(bank.defaults.cache_clear)

    def write(self, values):
        self.file.write_text(json.dumps({"version":1,"phrases":values}),encoding="utf-8")

    def test_capri_action_dialogue_has_a_casual_direct_voice(self):
        base, _ = bank.snapshot()
        expected = {
            "ace.choose": "Pilih jendelanya dulu, choom.",
            "ace.missing": "Jendelanya belum kelihatan. Buka dulu, dong.",
            "ace.busy": "Lagi ada urusan. Kasih aku sebentar.",
            "ace.unverified": "Belum bisa kupastikan aksinya berhasil.",
            "ace.avatar-failed": "Yah, gagal. Aksi itu belum bisa kujalankan.",
            "ace.living-start-a": "Hei, aku balik. Ada apa?",
            "presence.chat.agreement": "Hah, yang mana? Aku belum nangkep maksudmu.",
        }
        for key, value in expected.items():
            self.assertEqual(base[key], value)
            self.assertNotIn("Silakan", value)
            self.assertNotIn("Dengan senang hati", value)


    def test_idle_chatter_has_its_own_bank_and_never_arms_conversation_invitation(self):
        base, _ = bank.snapshot()
        cues = (
            "living-chatter-tease", "living-chatter-observe", "living-chatter-prank",
            "living-chatter-smirk", "living-chatter-snack", "living-chatter-bored",
            "living-chatter-yawn", "living-chatter-quiet",
        )
        for cue in cues:
            with self.subTest(cue=cue):
                self.assertIn(cue, ace.PHRASES)
                self.assertEqual(base["ace." + cue], ace.PHRASES[cue])
                self.assertIsNone(completed_invitation(
                    "acevoice-" + "a" * 32, cue, False, "completed", 10))
        self.assertIn("living-talk-a", ace.PHRASES)
        self.assertNotEqual(base["ace.living-talk-a"], base["ace.living-chatter-tease"])

    def test_desktop_action_dialogue_is_short_and_conversational(self):
        base, _ = bank.snapshot()
        self.assertEqual(base["ciae.app.notepad.sent.1"], "Oke, kuminta Windows buka Notepad.")
        self.assertEqual(base["ciae.app.notepad.verified.2"], "Nah, jendela Notepad sudah muncul.")
        self.assertEqual(base["ciae.window.maximize.1"], "Kubesarkan dulu.")
        self.assertEqual(base["ciae.link.1"], "Link-nya sudah kukirim ke browser.")
        for key in ("ciae.app.notepad.sent.1", "ciae.app.notepad.verified.2",
                    "ciae.window.maximize.1", "ciae.link.1"):
            self.assertNotIn("permintaan", base[key].lower())
            self.assertNotIn("dengan senang hati", base[key].lower())

    def test_stale_saved_defaults_migrate_but_owner_edits_survive(self):
        previous = bank.read(ROOT / "config" / "capri-dialogue.migration-v1.json")
        base, _ = bank.snapshot()
        self.write({
            "ace.choose": previous["ace.choose"],
            "ace.missing": "Jendelanya hilang lagi. Buka dulu, ya.",
        })
        self.assertEqual(ace.phrase_for("choose"), base["ace.choose"])
        self.assertEqual(ace.phrase_for("missing"), "Jendelanya hilang lagi. Buka dulu, ya.")

    def test_coverage(self):
        base,_=bank.snapshot()
        self.assertEqual({k[4:]:v for k,v in base.items() if k.startswith("ace.")},ace.PHRASES)
        self.assertEqual({k[8:]:v for k,v in base.items() if k.startswith("headpat.")},headpat.PHRASES)
        self.assertLessEqual({v for k,v in base.items() if k.startswith("ciae.")},CACHEABLE)
        self.assertEqual(sum(k.startswith("review.") for k in base),41)
        defaults = {key[13:]:value for key,value in base.items() if key.startswith("living.reply.")}
        self.assertEqual(len(defaults), 5 + len(TOPIC_REPLIES))
        for cue, (key, reply) in TOPIC_REPLIES.items():
            self.assertIn(cue, ace.PHRASES)
            self.assertEqual(defaults[key], reply)

    def test_new_dialogue_entries_apply_to_the_matched_topic_and_dock(self):
        def dock():
            return grounded_avatar_reply("kamu sedang apa", ("seated", "dock"), request_id="chat-bank")

        base, _ = bank.snapshot()
        original = dock()
        key = next(key for key, value in base.items() if key.startswith("presence.dock.") and value == original)
        cue = "living-talk-odd-idea"
        other = ace.cache_path("living-talk-soundtrack", self.settings, root=self.root)
        old = ace.cache_path(cue, self.settings, root=self.root)
        self.write({key:"Duduk di dock, masih betah.",
                    "ace." + cue:"Mau membahas ide desktop yang nyeleneh?",
                    "living.reply.odd-idea":"Kalau desktop bisa punya satu tombol baru, namanya apa?"})
        invitation = completed_invitation("acevoice-" + "a" * 32, cue, False, "completed", 10)
        self.assertEqual(dock(), "Duduk di dock, masih betah.")
        self.assertEqual(ace.phrase_for(cue), "Mau membahas ide desktop yang nyeleneh?")
        self.assertEqual(resolve(invitation,"boleh ngobrol",11),
                         "Kalau desktop bisa punya satu tombol baru, namanya apa?")
        self.assertNotEqual(old, ace.cache_path(cue, self.settings, root=self.root))
        self.assertEqual(other, ace.cache_path("living-talk-soundtrack", self.settings, root=self.root))

    def test_change_only_related_cache_and_use_new_text(self):
        old=ace.cache_path("living-start-a",self.settings,root=self.root)
        other=ace.cache_path("living-start-b",self.settings,root=self.root)
        self.write({"ace.living-start-a":"Halo, aku sudah siap bermain!"})
        new=ace.cache_path("living-start-a",self.settings,root=self.root)
        self.assertNotEqual(old,new)
        self.assertEqual(other,ace.cache_path("living-start-b",self.settings,root=self.root))
        with patch("satou.voice.tts.speak") as speak, patch("satou.voice.ace_action_audio.cache_path", wraps=ace.cache_path) as key:
            ace.speak_action_feedback("living-start-a",self.settings,Event())
            self.assertEqual(speak.call_args.args[0],"Halo, aku sudah siap bermain!")
            self.assertEqual(key.call_args.kwargs["spoken"],speak.call_args.args[0])
        self.write({})
        self.assertEqual(old,ace.cache_path("living-start-a",self.settings,root=self.root))

    def test_other_banks(self):
        base,_=bank.snapshot()
        key=next(k for k in base if k.startswith("ciae."))
        original=base[key];tool=sorted(ACTION_TOOLS)[0]
        old=ciae.action_cache_path(tool,original,self.settings,root=self.root)
        pat=headpat.cache_path("warning-0",self.settings,root=self.root)
        self.write({key:"Perintah tadi telah kukirim.", "headpat.warning-0":"Hei, pelan sedikit, ya.",
                    "review.empty.playful.1":"Aku belum mendengar suara apa pun."})
        self.assertNotEqual(old,ciae.action_cache_path(tool,original,self.settings,root=self.root))
        self.assertNotEqual(pat,headpat.cache_path("warning-0",self.settings,root=self.root))
        with patch("satou.voice.confirmation_style.load_personality",return_value=DEFAULTS["capri"]):
            self.assertEqual(review_message("capri","empty","",0),"Aku belum mendengar suara apa pun.")

    def test_malformed_unknown_duplicate_fall_back(self):
        for raw in ('{"version":1,"phrases":{"unknown":"Valid words here."}}',
                    '{"version":1,"phrases":{"ace.living-start-a":"Valid words here.","ace.living-start-a":"Duplicate words here."}}',
                    '{"version":1,"phrases":{"ace.living-start-a":"bad"}}',
                    '{"version":1,"phrases":{"ace.living-start-a":"newline\\ninvalid"}}',
                    '{"version":true,"phrases":{}}','{'):
            self.file.write_text(raw,encoding="utf-8")
            self.assertEqual(ace.phrase_for("living-start-a"),ace.PHRASES["living-start-a"])

    def test_bmp_and_printable_validation(self):
        self.assertTrue(bank.valid_text("Kalimat baru yang valid."))
        self.assertFalse(bank.valid_text("Kalimat dengan emoji 😀."))
        self.assertFalse(bank.valid_text("Kalimat\nbaris baru."))

 
class AudioBankSearchTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / "ace-v1").mkdir()
        self.settings = SimpleNamespace(character_id="capri", tts_backend="supertonic")
        self.ids = ("a" * 64, "b" * 64, "c" * 64)
        for digest in self.ids[:2]:
            (self.root / "ace-v1" / (digest + ".wav")).write_bytes(b"not-a-wav")
        (self.root / (self.ids[2] + ".wav")).write_bytes(b"not-a-wav")
        self.known = {
            "ace:" + self.ids[0]: ("living-chatter-tease", "Heh, kamu serius banget."),
            "ace:" + self.ids[1]: ("living-talk-a", "Hei, mau ngobrol sebentar?"),
            "ciae:" + self.ids[2]: ("action", "Notepad sudah terbuka."),
        }

    def test_search_matches_phrase_and_cue_case_insensitively(self):
        with patch.object(audio_bank, "current_entries", return_value=self.known):
            result = audio_bank.list_entries(self.settings, 0, self.root, query="SERius", kind="ace")
        self.assertEqual(result["total"], 1)
        self.assertEqual(result["entries"][0]["cue"], "living-chatter-tease")
        self.assertEqual(result["query"], "SERius")
        self.assertEqual(result["kind"], "ace")

    def test_category_and_pagination_apply_after_search(self):
        with patch.object(audio_bank, "current_entries", return_value=self.known):
            ace_rows = audio_bank.list_entries(self.settings, 0, self.root, kind="ace")
            ciae_rows = audio_bank.list_entries(self.settings, 0, self.root, kind="ciae")
            second_page = audio_bank.list_entries(self.settings, 1, self.root, kind="ace")
        self.assertEqual(ace_rows["total"], 2)
        self.assertEqual(ciae_rows["total"], 1)
        self.assertEqual(second_page["total"], 2)
        self.assertEqual(len(second_page["entries"]), 1)

    def test_list_request_accepts_only_bounded_search_fields(self):
        base = {"action": "bank-list", "character": "capri", "offset": 0}
        self.assertTrue(audio_bank.valid_payload({**base, "query": "idle chatter", "kind": "ace"}))
        self.assertTrue(audio_bank.valid_payload(base))
        for extra in ({"query": "x" * 121}, {"query": "bad\\nquery"},
                      {"kind": "../ace"}, {"query": []}):
            self.assertFalse(audio_bank.valid_payload({**base, **extra}))

    def test_generate_request_accepts_only_finite_dialogue_cue(self):
        self.assertTrue(audio_bank.valid_payload({
            "action": "bank-generate", "character": "capri",
            "cue": "living-chatter-tease",
        }))
        self.assertFalse(audio_bank.valid_payload({
            "action": "bank-generate", "character": "capri",
            "cue": "../../outside.wav",
        }))
