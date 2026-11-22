"""S13-D2B: manual memory CRUD, scoped retrieval, GUI protocol and privacy."""
import io
import json
from dataclasses import replace
from pathlib import Path
import tempfile
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from satou.core.assistant import Assistant
from satou.core.character_session import configure_character
from satou.desktop_bridge.voice_feed import VisualVoiceFeed, _VisualQueue
from satou.memory.store import MemoryStore
from satou.memory.structured_memory import (
    StructuredMemory, MAX_ITEMS, validate_library_request,
)
from satou.settings import Settings
from satou.voice.engine import VoiceEngine, VoicePhase


def packet(action="list", *, scope="shared", character="capri", ident="library-test", **extra):
    return json.dumps({
        "version": 1, "type": "library.request", "request_id": ident,
        "payload": {"action": action, "character": character, "scope": scope, **extra},
    }, ensure_ascii=False)


class StructuredStoreTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "satou.db"
        self.store = StructuredMemory(self.path)

    def test_shared_and_character_persist_across_restart(self):
        self.store.add("shared", "satou", "project", "Aplikasi", "Proyek Aurora.")
        self.store.add("character", "capri", "experience", "Hari latihan", "Belajar Python bersama.")
        fresh = StructuredMemory(self.path)
        self.assertEqual(fresh.list_entries("shared", "capri")[0]["content"], "Proyek Aurora.")
        self.assertEqual(fresh.list_entries("shared", "satou")[0]["character"], "")
        self.assertEqual(fresh.list_entries("character", "capri")[0]["content"], "Belajar Python bersama.")
        self.assertEqual(fresh.list_entries("character", "satou"), [])

    def test_separate_from_existing_memories_and_interactions(self):
        old = MemoryStore(self.path, character_id="capri")
        old.remember_fact("user", "likes", "Arknights")
        old.remember("Ini catatan legacy")
        old.log("user", "Pesan lama")
        self.assertEqual(self.store.list_entries("shared", "capri"), [])
        self.store.add("shared", "capri", "preference", "Game", "Suka Hollow Knight.")
        self.store.delete("shared", "satou", self.store.list_entries("shared", "satou")[0]["id"])
        self.assertEqual(old.list_facts("user")[0][3], "Arknights")
        self.assertEqual(old.all_memories()[0][1], "Ini catatan legacy")

    def test_edit_keep_id_and_created_at(self):
        ident = self.store.add("character", "satou", "experience", "Hari pertama", "Pertama bertemu.")
        with self.store.connect() as db:
            before = db.execute("SELECT created_at FROM managed_memory WHERE id=?", (ident,)).fetchone()[0]
        self.store.edit("character", "satou", ident, "note", "Pertemuan", "Menguji memori bersama.")
        result = StructuredMemory(self.path).list_entries("character", "satou")[0]
        self.assertEqual(result["id"], ident)
        self.assertEqual(result["category"], "note")
        self.assertEqual(result["content"], "Menguji memori bersama.")
        with self.store.connect() as db:
            after = db.execute("SELECT created_at FROM managed_memory WHERE id=?", (ident,)).fetchone()[0]
        self.assertEqual(after, before)

    def test_cross_character_edit_and_delete_fail_closed(self):
        ident = self.store.add("character", "capri", "experience", "Momen", "Belajar bersama.")
        with self.assertRaises(ValueError):
            self.store.edit("character", "satou", ident, "note", "Momen", "Dihapus Satou.")
        with self.assertRaises(ValueError):
            self.store.delete("character", "satou", ident)
        with self.assertRaises(ValueError):
            self.store.delete("shared", "satou", ident)
        self.assertEqual(self.store.list_entries("character", "capri")[0]["content"], "Belajar bersama.")

    def test_quota_is_independent_and_not_auto_evicted(self):
        for i in range(MAX_ITEMS):
            self.store.add("shared", "satou", "note", f"Catatan {i}", f"Isi {i}")
        with self.assertRaises(ValueError):
            self.store.add("shared", "capri", "note", "Lebih banyak", "Tidak boleh.")
        self.assertEqual(len(self.store.list_entries("shared", "capri")), MAX_ITEMS)
        self.assertEqual(self.store.list_entries("character", "capri"), [])
        self.store.add("character", "capri", "experience", "Pertama", "Momen baru.")
        self.assertEqual(len(self.store.list_entries("character", "capri")), 1)

    def test_duplicate_title_case_insensitive_per_category(self):
        self.store.add("shared", "satou", "project", "Aurora", "Proyek testing.")
        with self.assertRaises(ValueError):
            self.store.add("shared", "capri", "project", "aurora", "Duplikat.")
        self.store.add("shared", "capri", "note", "Aurora", "Catatan lain.")
        self.assertEqual(len(self.store.list_entries("shared", "satou")), 2)

    def test_validation_rejects_sensitive_and_control_text(self):
        cases = [
            ("shared", "capri", "experience", "Judul", "Valid"),
            ("character", "capri", "project", "Judul", "Valid"),
            ("shared", "../capri", "note", "Judul", "Valid"),
            ("shared", "capri", "note", "a", "Valid"),
            ("shared", "capri", "note", "Judul", "x"*281),
            ("shared", "capri", "note", "Judul", "password saya 123"),
            ("shared", "capri", "note", "Judul", "Konten \x00 tersembunyi"),
            ("shared", "capri", "note", "Judul", "Konten \ud800"),
        ]
        for arguments in cases:
            with self.subTest(arguments=str(arguments)[:100]):
                with self.assertRaises(ValueError):
                    self.store.add(*arguments)
        self.assertEqual(self.store.list_entries("shared", "capri"), [])
        self.store.add("shared", "capri", "note", "Multiline", "Baris satu\r\nbaris dua")
        self.assertEqual(self.store.list_entries("shared", "capri")[0]["content"],
                         "Baris satu\nbaris dua")

    def test_duplicate_edit_rolls_back(self):
        one = self.store.add("shared", "satou", "project", "Aurora", "Nilai pertama.")
        two = self.store.add("shared", "satou", "project", "Satou", "Nilai kedua.")
        with self.assertRaises(ValueError):
            self.store.edit("shared", "satou", two, "project", "aurora", "Tidak boleh.")
        before = {r["id"]: r for r in self.store.list_entries("shared", "satou")}
        self.assertEqual(before[one]["title"], "Aurora")
        self.assertEqual(before[two]["title"], "Satou")
        self.assertEqual(before[two]["content"], "Nilai kedua.")

    def test_relevance_and_isolation(self):
        self.store.add("shared", "capri", "project", "Proyek Aurora", "Aplikasi pengingat tugas.")
        self.store.add("character", "satou", "experience", "Belajar coding", "Belajar database bersama.")
        self.store.add("character", "capri", "experience", "Belajar coding", "Belajar game bersama.")
        self.assertTrue(any("Proyek Aurora" in s for s in self.store.relevant("Proyek apa yang sedang dibuat?", "capri")))
        satou = self.store.relevant("Ingat belajar coding bersama?", "satou")
        capri = self.store.relevant("Ingat belajar coding bersama?", "capri")
        self.assertTrue(any("database" in s for s in satou))
        self.assertTrue(any("game" in s for s in capri))
        self.assertFalse(any("game" in s for s in satou))
        self.assertFalse(any("database" in s for s in capri))

    def test_retrieval_bounded_and_not_all_notes_injected(self):
        for i in range(6):
            self.store.add("shared", "satou", "project", f"Proyek testing {i}", "x"*250)
        result = self.store.relevant("Proyek testing apa?", "satou")
        self.assertLessEqual(len(result), 3)
        self.assertLessEqual(sum(len(v) for v in result), 560)
        self.assertEqual(self.store.relevant("Cuaca di luar bagaimana?", "satou"), [])

    def test_direct_answer_only_explicit_category(self):
        self.store.add("shared", "capri", "project", "Aurora", "Aplikasi desktop.")
        self.store.add("character", "capri", "experience", "Hari demo", "Menemani coding.")
        self.assertIn("Aurora", self.store.direct_recall("Apa yang kamu ingat tentang proyekku?", "satou"))
        self.assertIn("Hari demo", self.store.direct_recall("Apa yang kamu ingat tentang pengalaman kita?", "capri"))
        self.assertIsNone(self.store.direct_recall("Apa yang kamu ingat tentang pengalaman kita?", "satou"))
        self.assertIsNone(self.store.direct_recall("Tolong buka proyek Aurora", "capri"))
        self.assertIsNone(self.store.direct_recall("Apa fungsi proyek ini?", "capri"))

    def test_direct_recall_terminal_punctuation(self):
        self.store.add("shared", "capri", "project", "Aurora",
                       "Aplikasi desktop untuk belajar Python.")
        query = "Apa yang kamu ingat tentang proyekku?"
        answer = self.store.direct_recall(query, "satou")
        self.assertEqual(
            answer,
            "Berdasarkan memori yang kamu simpan: Aurora: Aplikasi desktop untuk belajar Python."
        )
        self.assertFalse(answer.endswith(".."))
        # A memory without closing punctuation should still end naturally.
        self.store.delete(
            "shared", "capri", self.store.list_entries("shared", "capri")[0]["id"]
        )
        self.store.add("shared", "capri", "project", "Aurora",
                       "Aplikasi desktop untuk belajar Python")
        self.assertEqual(
            self.store.direct_recall(query, "satou"),
            "Berdasarkan memori yang kamu simpan: Aurora: Aplikasi desktop untuk belajar Python."
        )

    def test_unicode_and_strict_packet_envelope(self):
        line = packet("add", category="note", title="Catatan 日", content="日"*280)
        result = validate_library_request(line)
        self.assertIsNotNone(result)
        self.assertEqual(result[1]["content"], "日"*280)
        for malformed in (
            packet("list", hidden="x"), packet("wipe"),
            packet("edit", entry_id=True, category="project", title="Benar", content="Benar"),
            packet("delete", entry_id=-1),
            packet("add", category="experience", title="Benar", content="Benar"),
            packet("add", category="note", title="Benar", content="password saya 123"),
            packet(character="other"), packet(scope="other"), line + "x"*4097,
        ):
            with self.subTest(packet=malformed[:60]):
                self.assertIsNone(validate_library_request(malformed))


class LibraryIntegrationTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.settings=configure_character(Settings(data_dir=Path(tmp.name),
            character_id="", conversation_log=False, companion_memory=False,
            companion_auto_capture=False, knowledge_enabled=False,
            enable_cloud=False, profile=False), "capri")
        self.ai=Assistant(self.settings)
        self.ai.local=Mock()
        self.ai.local.chat.return_value="Aku bisa membantu."
        self.ai.local.chat_stream.return_value=iter(["Aku bisa membantu."])

    def test_managed_gui_add_edit_list_delete(self):
        base={"character":"capri","scope":"shared"}
        add=dict(base,action="add",category="project",title="Aurora",content="Aplikasi pendidikan.")
        profile=self.ai.manage_structured_memory(add)
        self.assertEqual(len(profile["items"]),1)
        ident=profile["items"][0]["id"]
        edit=dict(base,action="edit",entry_id=ident,category="project",
                  title="Aurora",content="Aplikasi desktop pendidikan.")
        self.ai.manage_structured_memory(edit)
        self.assertEqual(self.ai.manage_structured_memory(dict(base,action="list"))["items"][0]["content"],
                         "Aplikasi desktop pendidikan.")
        self.ai.manage_structured_memory(dict(base,action="delete",entry_id=ident))
        self.assertEqual(self.ai.manage_structured_memory(dict(base,action="list"))["items"],[])

    def test_direct_recall_survives_restart_even_context_disabled(self):
        self.ai.manage_structured_memory({"character":"capri","scope":"shared","action":"add",
            "category":"project","title":"Aurora","content":"Aplikasi Python desktop."})
        fresh=Assistant(self.settings)
        # Instrument both provider entry points so this test verifies that
        # grounded recall bypasses model calls in direct and streaming modes.
        fresh.local=Mock()
        response, _=fresh.reply("Apa yang kamu ingat tentang proyekku?")
        self.assertIn("Aurora",response)
        fresh.local.chat.assert_not_called()
        self.assertEqual("".join(fresh.reply_stream("Apa yang kamu ingat tentang proyekku?",threading.Event())).count("Aurora"),1)
        fresh.local.chat_stream.assert_not_called()
        self.assertEqual(fresh.history[-1]["role"],"assistant")

    def test_local_prompts_use_relevant_memory_and_update_live(self):
        store=self.ai._structured_store
        ident=store.add("shared","capri","project","Proyek Aurora","Aplikasi desktop sederhana.")
        self.ai.reply("Jelaskan proyek Aurora.")
        message=self.ai.local.chat.call_args.args[1]
        self.assertIn("managed.pengguna.project",message[0]["content"])
        self.assertIn("Aplikasi desktop sederhana.",message[0]["content"])
        store.edit("shared","capri",ident,"project","Proyek Aurora","Aplikasi desktop terbaru.")
        self.ai.local.chat_stream.return_value=iter(["Baik."])
        self.assertEqual("".join(self.ai.reply_stream("Jelaskan proyek Aurora.",threading.Event())),"Baik.")
        message2=self.ai.local.chat_stream.call_args.args[1]
        self.assertIn("Aplikasi desktop terbaru.",message2[0]["content"])
        self.assertNotIn("Aplikasi desktop sederhana.",message2[0]["content"])

    def test_character_switch_provides_shared_but_not_other_experience(self):
        store=self.ai._structured_store
        store.add("shared","capri","project","Aurora","Proyek coding pengguna.")
        store.add("character","capri","experience","Belajar debugging","Belajar coding dengan Capri.")
        self.ai.activate_character(self.ai.prepare_character_switch("satou"))
        messages=self.ai._structured_context("Ingat belajar coding proyek Aurora?", "chat")
        self.assertTrue(any("Proyek coding pengguna." in m for m in messages))
        self.assertFalse(any("Belajar coding dengan Capri." in m for m in messages))

    def test_managed_cloud_omits_new_structured_memories(self):
        store=self.ai._structured_store
        store.add("shared","capri","project","Aurora","Rahasia proyek lokal.")
        fresh=Assistant(replace(self.settings,enable_cloud=True,gemini_key="dummy",
                                gemini_free_project_confirmed=True))
        fresh.cloud=Mock()
        fresh.cloud.chat.return_value="Jawaban cloud."
        self.assertEqual(fresh.reply("!cloud Jelaskan proyek Aurora.")[0],"Jawaban cloud.")
        self.assertNotIn("Rahasia proyek lokal.",str(fresh.cloud.chat.call_args.args[0]))
        self.assertNotIn("managed.pengguna",str(fresh.cloud.chat.call_args.args[0]))

    def test_recent_context_clear_does_not_erase_library(self):
        store=self.ai._structured_store
        ident=store.add("shared","capri","note","Aplikasi", "Catatan yang permanen.")
        self.ai.manage_character_context("capri","enable")
        self.ai.manage_character_context("capri","clear")
        self.assertEqual(store.list_entries("shared","capri")[0]["id"],ident)

    def test_busy_and_unbound_requests_never_mutate(self):
        feed=Mock()
        engine=VoiceEngine(self.ai,visual_feed=feed)
        data={"character":"capri","scope":"shared","action":"add",
              "category":"note","title":"Baru","content":"Dilarang saat sibuk."}
        engine.phase=VoicePhase.SPEAKING
        engine._handle("library_request",("library-test",data,feed))
        self.assertFalse(feed.publish_library_result.call_args.args[3])
        self.assertEqual(self.ai._structured_store.list_entries("shared","capri"),[])
        engine.phase=VoicePhase.IDLE
        other=Mock()
        engine._handle("library_request",("library-test",data,other))
        other.publish_library_result.assert_not_called()
        self.assertEqual(self.ai._structured_store.list_entries("shared","capri"),[])
        engine._handle("library_request",("library-test",data,feed))
        self.assertTrue(feed.publish_library_result.call_args.args[3])
        self.assertEqual(len(self.ai._structured_store.list_entries("shared","capri")),1)

    def test_bridge_ack_survives_overflow(self):
        feed=VisualVoiceFeed.__new__(VisualVoiceFeed)
        feed._closed=False
        feed._process=SimpleNamespace(poll=lambda:None)
        feed._messages=_VisualQueue(maxsize=16)
        feed._sequence=0
        profile={"scope":"shared","character":"capri","items":[]}
        self.assertTrue(feed.publish_library_result("library-test","capri","shared",True,"Ok",profile))
        for _ in range(32):
            feed.publish("idle")
        packets=[json.loads(feed._messages.get_nowait()) for _ in range(feed._messages.qsize())]
        self.assertEqual(sum(x["type"]=="library.result" for x in packets),1)

    def test_read_gui_dispatches_strict_library_only(self):
        good=packet("list")
        bad=packet("delete",entry_id="one")
        feed=VisualVoiceFeed.__new__(VisualVoiceFeed)
        feed._closed=False
        feed._process=SimpleNamespace(stdout=io.BytesIO((bad+"\n"+good+"\n").encode()))
        feed._on_library=Mock()
        feed._on_character=None
        feed._on_chat=Mock()
        feed._read_gui_loop()
        feed._on_library.assert_called_once_with(
            "library-test", {"action":"list","character":"capri","scope":"shared"})
        feed._on_chat.assert_not_called()

    def test_legacy_unmanaged_session_does_not_open_structured_library(self):
        legacy=Assistant(replace(self.settings,character_id="",
            data_dir=self.settings.data_dir/"legacy"))
        self.assertIsNone(legacy._structured_store)
        self.assertIsNone(legacy._structured_recall("Apa yang kamu ingat tentang proyekku?"))


if __name__=="__main__":
    unittest.main()
