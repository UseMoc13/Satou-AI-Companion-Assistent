"""S13-D2B2 tests: original fact rows, identity isolation and local GUI control."""
import io
import json
from dataclasses import replace
from pathlib import Path
import sqlite3
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from satou.core.assistant import Assistant
from satou.core.character_session import configure_character
from satou.desktop_bridge.voice_feed import VisualVoiceFeed, _VisualQueue
from satou.memory.legacy_facts_admin import validate_facts_request, duplicate_hints
from satou.memory.store import MemoryStore
from satou.memory.structured_memory import StructuredMemory
from satou.settings import Settings
from satou.voice.engine import VoiceEngine, VoicePhase


def wire(action="list", *, character="satou", owner="user", page=0, **extra):
    return json.dumps({
        "version": 1, "type": "facts.request", "request_id": "facts-test",
        "payload": {"character": character, "owner": owner,
                    "action": action, "page": page, **extra},
    }, ensure_ascii=False)


class LegacyFactStoreTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "satou.db"
        self.satou = MemoryStore(self.path, character_id="satou")
        self.capri = MemoryStore(self.path, character_id="capri")

    def test_reads_existing_facts_without_migration(self):
        self.satou.remember_fact("user", "project", "Proyek Aurora")
        self.satou.remember("Catatan lama asli")
        self.satou.log("user", "Pesan lama")
        original = self.satou.list_facts("user")
        profile = self.capri.list_fact_details("user")
        self.assertEqual(profile["source"], "legacy:companion_facts")
        self.assertEqual(profile["items"][0]["id"], original[0][0])
        self.assertEqual(profile["items"][0]["value"], "Proyek Aurora")
        self.assertEqual(self.satou.all_memories()[0][1], "Catatan lama asli")
        with self.satou.connect() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM interactions").fetchone()[0], 1)
            self.assertFalse(db.execute(
                "SELECT 1 FROM sqlite_master WHERE name='managed_memory'").fetchone())

    def test_shared_user_facts_visible_from_both_characters(self):
        self.satou.remember_fact("user", "likes", "Hollow Knight")
        a = self.satou.list_fact_details("user")
        b = self.capri.list_fact_details("user")
        self.assertEqual(a["items"], b["items"])

    def test_assistant_scope_isolates_capri_and_satou(self):
        self.satou.remember_fact("assistant", "other", "Sesi belajar Satou")
        self.capri.remember_fact("assistant", "other", "Sesi belajar Capri")
        self.assertEqual(self.satou.list_fact_details("assistant")["items"][0]["value"], "Sesi belajar Satou")
        self.assertEqual(self.capri.list_fact_details("assistant")["items"][0]["value"], "Sesi belajar Capri")
        with self.assertRaises(ValueError):
            self.satou.delete_fact_checked(
                self.capri.list_fact_details("assistant")["items"][0]["id"],
                "assistant", "other", expected_value="Sesi belajar Capri")

    def test_managed_assistant_identity_cannot_be_edited_or_listed(self):
        with self.satou.connect() as db:
            db.execute(
                "INSERT INTO companion_facts(owner,key,value,created_at,updated_at) "
                "VALUES('assistant','name','Legacy Alias','2000','2000')")
        self.assertEqual(self.satou.list_fact_details("assistant")["total"], 0)
        with self.satou.connect() as db:
            ident = db.execute("SELECT id FROM companion_facts WHERE key='name'").fetchone()[0]
        for func in (
            lambda: self.satou.edit_fact_checked(
                ident, "assistant", "name", "Changed", expected_value="Legacy Alias"),
            lambda: self.satou.delete_fact_checked(
                ident, "assistant", "name", expected_value="Legacy Alias"),
        ):
            with self.assertRaises(ValueError):
                func()

    def test_edit_in_place_preserves_original_id_and_creation(self):
        self.satou.remember_fact("user", "project", "Aurora original")
        original = self.satou.list_fact_details("user")["items"][0]
        self.capri.edit_fact_checked(
            original["id"], "user", "project", "Aurora revised",
            expected_value="Aurora original")
        changed = self.satou.list_fact_details("user")["items"][0]
        self.assertEqual(changed["id"], original["id"])
        self.assertEqual(changed["created_at"], original["created_at"])
        self.assertEqual(changed["value"], "Aurora revised")
        self.assertEqual(self.satou.relevant_facts("proyek Aurora"),
                         ["user.project: Aurora revised"])

    def test_delete_exact_row_and_not_other_data(self):
        self.capri.remember_fact("user", "other", "Pertama")
        self.capri.remember_fact("user", "other", "Kedua")
        items = self.capri.list_fact_details("user")["items"]
        record = next(x for x in items if x["value"] == "Pertama")
        self.satou.delete_fact_checked(
            record["id"], "user", "other", expected_value="Pertama")
        self.assertEqual([r["value"] for r in self.capri.list_fact_details("user")["items"]],
                         ["Kedua"])

    def test_stale_edit_and_stale_delete_refused(self):
        self.satou.remember_fact("user", "project", "Project alpha")
        ident = self.satou.list_fact_details("user")["items"][0]["id"]
        self.capri.edit_fact_checked(
            ident, "user", "project", "Project beta", expected_value="Project alpha")
        with self.assertRaisesRegex(ValueError, "changed"):
            self.satou.edit_fact_checked(
                ident, "user", "project", "Project gamma", expected_value="Project alpha")
        with self.assertRaisesRegex(ValueError, "changed"):
            self.satou.delete_fact_checked(
                ident, "user", "project", expected_value="Project alpha")
        self.assertEqual(self.satou.list_fact_details("user")["items"][0]["value"], "Project beta")

    def test_wrong_key_or_owner_denied(self):
        self.satou.remember_fact("user", "likes", "Hollow Knight")
        item = self.satou.list_fact_details("user")["items"][0]
        for owner, key in (("assistant", "likes"), ("user", "project")):
            with self.assertRaises(ValueError):
                self.satou.delete_fact_checked(item["id"], owner, key,
                                               expected_value=item["value"])
        self.assertEqual(self.satou.list_fact_details("user")["total"], 1)

    def test_invalid_value_and_duplicate_rejected_without_mutating(self):
        self.satou.remember_fact("user", "project", "Project alpha")
        self.satou.remember_fact("user", "project", "Project beta")
        original = next(x for x in self.satou.list_fact_details("user")["items"]
                        if x["value"] == "Project beta")
        for value in ("Project alpha", "a", "password test abc", "New\nline",
                      "x"*151, "Bad\ud800unicode"):
            with self.subTest(value=value[:30]):
                with self.assertRaises(ValueError):
                    self.satou.edit_fact_checked(
                        original["id"], "user", "project", value,
                        expected_value="Project beta")
        self.assertEqual(self.satou.list_fact_details("user")["total"], 2)

    def test_page_size_is_bounded_and_selection_stable(self):
        for i in range(29):
            self.satou.remember_fact("user", "other", f"Fakta nomor {i}")
        page0 = self.satou.list_fact_details("user", page=0)
        page1 = self.satou.list_fact_details("user", page=1)
        self.assertEqual(page0["total"], 29)
        self.assertEqual(len(page0["items"]), 20)
        self.assertEqual(len(page1["items"]), 9)
        self.assertFalse({x["id"] for x in page0["items"]} &
                         {x["id"] for x in page1["items"]})
        for page in (-1, 1000, True):
            with self.assertRaises(ValueError):
                self.satou.list_fact_details("user", page=page)

    def test_user_name_edit_safe_and_no_hidden_overwrite(self):
        self.satou.remember_fact("user", "name", "Panggilan lama")
        row = self.satou.list_fact_details("user")["items"][0]
        self.satou.edit_fact_checked(row["id"], "user", "name", "Panggilan baru",
                                    expected_value="Panggilan lama")
        self.assertEqual(self.capri.list_fact_details("user")["items"][0]["value"],
                         "Panggilan baru")
        self.assertEqual(self.capri.list_facts("user")[0][2], "name")


class LegacyProtocolTests(unittest.TestCase):
    def test_strict_schema_and_operation_allowlist(self):
        self.assertEqual(validate_facts_request(wire()), (
            "facts-test", {"character": "satou", "owner": "user",
                           "action": "list", "page": 0}))
        fields = {"entry_id": 1, "key": "likes",
                  "expected_value": "Hollow Knight"}
        self.assertIsNotNone(validate_facts_request(
            wire("edit", **fields, value="Arknights")))
        self.assertIsNotNone(validate_facts_request(wire("delete", **fields)))
        for packet in (
            wire(action="wipe"), wire(character="../satou"), wire(owner="all"),
            wire(page=True), wire(page=-1), wire(hidden="true"),
            wire("delete", entry_id=True, key="likes", expected_value="aaa"),
            wire("delete", entry_id=1, key="name", expected_value="aaa",
                 owner="assistant"),
            wire("edit", entry_id=1, key="likes", expected_value="aaa",
                 value="password test"),
            wire("edit", entry_id=1, key="likes", value="Arknights"),
            wire("delete", entry_id=1, key="project"),
            wire() + "x"*3000,
        ):
            with self.subTest(line=packet[:80]):
                self.assertIsNone(validate_facts_request(packet))


class LegacyManagedRuntimeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.settings = configure_character(Settings(
            data_dir=Path(tmp.name), character_id="",
            conversation_log=False, companion_memory=False,
            companion_auto_capture=False, knowledge_enabled=False,
            enable_cloud=False, profile=False), "satou")
        self.ai = Assistant(self.settings)
        self.ai.local = Mock()
        self.ai.local.chat.return_value = "Baik."

    def test_legacy_view_no_new_copies(self):
        self.ai.memory.remember_fact("user", "project", "Aurora")
        result = self.ai.manage_legacy_facts({
            "character": "capri", "owner": "user", "action": "list", "page": 0})
        self.assertEqual(result["items"][0]["value"], "Aurora")
        self.assertEqual(result["items"][0]["owner"], "user")
        self.assertEqual(result["character"], "capri")
        self.assertEqual(self.ai._structured_store.list_entries("shared", "capri"), [])

    def test_duplicate_hints_are_read_only(self):
        self.ai.memory.remember_fact("user", "likes", "Hollow Knight")
        self.ai._structured_store.add("shared", "satou", "preference",
                                      "Permainan", "Suka bermain Hollow Knight")
        result = self.ai.manage_legacy_facts({
            "character": "capri", "owner": "user", "action": "list", "page": 0})
        self.assertEqual(result["items"][0]["possible_duplicates"][0]["title"], "Permainan")
        self.assertEqual(self.ai._structured_store.list_entries("shared", "satou")[0]["id"], 1)

    def test_legacy_updates_visible_in_regular_local_fact_retrieval(self):
        self.ai.memory.remember_fact("user", "likes", "Game lama")
        row = self.ai.manage_legacy_facts({
            "character": "satou", "owner": "user", "action": "list", "page": 0})["items"][0]
        self.ai.manage_legacy_facts({
            "character": "satou", "owner": "user", "action": "edit", "page": 0,
            "entry_id": row["id"], "key": "likes", "expected_value": row["value"],
            "value": "Game baru"})
        self.assertEqual(self.ai.memory.relevant_facts("Game apa yang aku suka?"),
                         ["user.likes: Game baru"])

    def test_busy_and_unbound_actions_rejected(self):
        self.ai.memory.remember_fact("user", "project", "Aurora")
        row = self.ai.memory.list_fact_details("user")["items"][0]
        data = {"character": "satou", "owner": "user", "action": "delete",
                "page": 0, "entry_id": row["id"], "key": row["key"],
                "expected_value": row["value"]}
        feed = Mock()
        engine = VoiceEngine(self.ai, visual_feed=feed)
        engine.phase = VoicePhase.SPEAKING
        engine._handle("facts_request", ("facts-test", data, feed))
        self.assertFalse(feed.publish_facts_result.call_args.args[3])
        self.assertEqual(self.ai.memory.list_fact_details("user")["total"], 1)
        engine.phase = VoicePhase.IDLE
        other = Mock()
        engine._handle("facts_request", ("facts-test", data, other))
        other.publish_facts_result.assert_not_called()
        self.assertEqual(self.ai.memory.list_fact_details("user")["total"], 1)
        engine._handle("facts_request", ("facts-test", data, feed))
        self.assertTrue(feed.publish_facts_result.call_args.args[3])
        self.assertEqual(self.ai.memory.list_fact_details("user")["total"], 0)

    def test_bridge_ack_survives_status_pressure(self):
        feed = VisualVoiceFeed.__new__(VisualVoiceFeed)
        feed._closed = False
        feed._process = SimpleNamespace(poll=lambda: None)
        feed._messages = _VisualQueue(maxsize=16)
        feed._sequence = 0
        p = {"source": "legacy:companion_facts", "owner": "user",
             "page": 0, "page_size": 20, "total": 0,
             "items": [], "character": "satou"}
        self.assertTrue(feed.publish_facts_result(
            "facts-test", "satou", "user", True, "Ok", p))
        for _ in range(32):
            feed.publish("idle")
        packets = [json.loads(feed._messages.get_nowait())
                   for _ in range(feed._messages.qsize())]
        self.assertEqual(sum(x["type"] == "facts.result" for x in packets), 1)

    def test_read_gui_dispatches_valid_facts_only(self):
        good = wire("list")
        invalid = wire("delete", entry_id="one", key="other",
                       expected_value="old")
        feed = VisualVoiceFeed.__new__(VisualVoiceFeed)
        feed._closed = False
        feed._process = SimpleNamespace(stdout=io.BytesIO((invalid+"\n"+good+"\n").encode()))
        feed._on_facts = Mock()
        feed._on_character = None
        feed._on_chat = Mock()
        feed._read_gui_loop()
        feed._on_facts.assert_called_once_with(
            "facts-test", {"character": "satou", "owner": "user",
                           "action": "list", "page": 0})
        feed._on_chat.assert_not_called()

    def test_cloud_legacy_behavior_unchanged(self):
        self.ai.memory.remember_fact("user", "project", "Aurora")
        fresh = Assistant(replace(self.settings, enable_cloud=True, gemini_key="dummy",
                                  gemini_free_project_confirmed=True))
        fresh.cloud = Mock()
        fresh.cloud.chat.return_value = "Cloud."
        answer, _ = fresh.reply("!cloud Halo")
        self.assertEqual(answer, "Cloud.")
        self.assertNotIn("legacy:companion_facts", str(fresh.cloud.chat.call_args.args))

    def test_unmanaged_session_rejects_legacy_gui(self):
        old = Assistant(replace(self.settings, character_id=""))
        with self.assertRaises(ValueError):
            old.manage_legacy_facts({
                "character": "satou", "owner": "user", "action": "list", "page": 0})


if __name__ == "__main__":
    unittest.main()
