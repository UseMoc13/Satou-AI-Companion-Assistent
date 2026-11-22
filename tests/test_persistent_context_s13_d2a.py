"""Offline persistence: independent opt-in, bounded turns and runtime guards."""
import json
from pathlib import Path
import sqlite3
import tempfile
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from satou.core.assistant import Assistant
from satou.core.character_session import configure_character
from satou.desktop_bridge.voice_feed import VisualVoiceFeed, _VisualQueue
from satou.memory.character_context import CharacterContext, validate_memory_request
from satou.settings import Settings
from satou.voice.engine import VoiceEngine, VoicePhase


def wire(character="capri", action="load", **extra):
    return json.dumps({"version": 1, "type": "memory.request",
                       "request_id": "memory-test",
                       "payload": {"character": character, "action": action, **extra}})


class ContextTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "context.db"
        self.db = CharacterContext(self.path)

    def test_default_off_and_no_backfill(self):
        self.assertFalse(self.db.enabled("capri"))
        self.assertFalse(self.db.append("capri", "Halo", "Halo juga"))
        self.db.configure("capri", True)
        self.assertEqual(self.db.history("capri"), [])
        self.assertFalse(self.db.enabled("satou"))

    def test_restart_and_character_separation(self):
        self.db.configure("satou", True)
        self.db.configure("capri", True)
        self.db.append("satou", "apel", "Baik")
        self.db.append("capri", "jeruk", "Oke")
        fresh = CharacterContext(self.path)
        self.assertEqual(fresh.history("satou")[0]["content"], "apel")
        self.assertEqual(fresh.history("capri")[0]["content"], "jeruk")

    def test_pair_limit_and_order(self):
        self.db.configure("capri", True)
        for i in range(20):
            self.assertTrue(self.db.append("capri", f"Pertanyaan {i}", f"Jawaban {i}"))
        history = self.db.history("capri")
        self.assertEqual(len(history), 24)
        self.assertEqual(history[0]["content"], "Pertanyaan 8")
        self.assertEqual(history[-1]["content"], "Jawaban 19")
        self.assertEqual([r["role"] for r in history], ["user", "assistant"] * 12)

    def test_character_budget_retains_complete_pairs(self):
        self.db.configure("capri", True)
        for i in range(9):
            self.db.append("capri", "a"*2000, str(i)+"b"*1999)
        history = self.db.history("capri")
        self.assertEqual(len(history), 6)
        self.assertEqual(history[1]["content"][0], "6")
        self.assertEqual(sum(len(row["content"]) for row in history), 12000)

    def test_sensitive_oversized_empty_or_command_turn_skipped(self):
        self.db.configure("capri", True)
        for q,a in (("password saya abc", "Baik"), ("Halo", "OTP 123"),
                    ("x"*4001,"Baik"), ("Halo"," "), ("/tool-run","OK"),
                    ("!cloud halo","Baik")):
            self.assertFalse(self.db.append("capri",q,a))
        self.assertEqual(self.db.history("capri"), [])

    def test_clear_and_disable_only_selected_character(self):
        for c in ("satou","capri"):
            self.db.configure(c,True)
            self.db.append(c,"Halo","OK")
        self.db.clear("capri")
        self.assertTrue(self.db.enabled("capri"))
        self.assertEqual(self.db.history("capri"),[])
        self.db.append("capri","Baru","OK")
        self.db.configure("capri",False)
        self.assertFalse(self.db.enabled("capri"))
        self.db.configure("capri",True)
        self.assertEqual(self.db.history("capri"),[])
        self.assertEqual(len(self.db.history("satou")),2)

    def test_summary_is_bounded(self):
        self.db.configure("capri",True)
        for _ in range(4):
            self.db.append("capri","a"*600,"b"*600)
        info=self.db.summary("capri")
        self.assertEqual(info["turns"],4)
        self.assertLess(len(info["preview"]),2100)
        self.assertEqual(info["preview"].count("Kamu:"),2)

    def test_strict_protocol(self):
        self.assertEqual(validate_memory_request(wire()),("memory-test",{"character":"capri","action":"load"}))
        for raw in (wire("../capri"),wire(action="export"),wire(path="x"),
                    wire(action="save",content="secret"),"x"*513):
            self.assertIsNone(validate_memory_request(raw))

    def test_ack_survives_phase_overflow(self):
        f=VisualVoiceFeed.__new__(VisualVoiceFeed)
        f._closed=False
        f._process=SimpleNamespace(poll=lambda: None)
        f._messages=_VisualQueue(maxsize=16)
        f._sequence=0
        self.assertTrue(f.publish_memory_result("memory-test","capri",True,"ok",self.db.summary("capri")))
        for _ in range(32):
            f.publish("idle")
        packets=[json.loads(f._messages.get_nowait()) for _ in range(f._messages.qsize())]
        self.assertEqual(sum(p["type"]=="memory.result" for p in packets),1)


class AssistantContextTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.settings=configure_character(Settings(data_dir=Path(tmp.name),character_id="",
            conversation_log=False, companion_memory=False, companion_auto_capture=False,
            knowledge_enabled=False,enable_cloud=False,profile=False),"capri")
        self.ai=Assistant(self.settings)
        self.ai.local=Mock()
        self.ai.local.chat.return_value="Jawaban contoh"
        self.ai.manage_character_context("capri","enable")

    def test_completed_direct_and_stream_restored(self):
        self.ai.reply("Siapa namamu?")
        self.ai.local.chat_stream.return_value=iter(["Jawaban ","lengkap."])
        self.assertEqual("".join(self.ai.reply_stream("Halo",threading.Event())),"Jawaban lengkap.")
        fresh=Assistant(self.settings)
        self.assertEqual(fresh.history,self.ai.history)
        self.assertEqual(fresh._history_for("cloud"),[])
        self.assertEqual(fresh._history_for("local"),fresh.history)

    def test_partial_stream_not_persisted(self):
        cancel=threading.Event()
        self.ai.local.chat_stream.return_value=iter(["Awal","akhir"])
        iterator=self.ai.reply_stream("Halo",cancel)
        self.assertEqual(next(iterator),"Awal")
        cancel.set()
        self.assertEqual(list(iterator),[])
        self.assertEqual(Assistant(self.settings).history,[])

    def test_failed_stream_not_persisted(self):
        def broken():
            yield "Awal"
            raise RuntimeError("offline")
        self.ai.local.chat_stream.return_value=broken()
        with self.assertRaises(RuntimeError):
            list(self.ai.reply_stream("Halo",threading.Event()))
        self.assertEqual(Assistant(self.settings).history,[])

    def test_switch_clear_restore_preserves_facts(self):
        self.ai.memory.remember_fact("user","likes","Python")
        self.ai.reply("Siapa namamu?")
        self.ai.manage_character_context("satou","enable")
        self.ai.activate_character(self.ai.prepare_character_switch("satou"))
        self.assertEqual(self.ai.history,[])
        self.ai.reply("Siapa namamu?")
        self.ai.manage_character_context("capri","clear")
        self.ai.activate_character(self.ai.prepare_character_switch("capri"))
        self.assertEqual(self.ai.history,[])
        self.assertEqual(self.ai.memory.list_facts("user")[0][3],"Python")
        self.ai.activate_character(self.ai.prepare_character_switch("satou"))
        self.assertEqual(self.ai.history[-1]["content"],"Namaku Satou.")

    def test_busy_and_unbound_control_rejected(self):
        feed=Mock()
        engine=VoiceEngine(self.ai,visual_feed=feed)
        data={"character":"capri","action":"disable"}
        engine.phase=VoicePhase.SPEAKING
        engine._handle("memory_request",("memory-test",data,feed))
        self.assertFalse(feed.publish_memory_result.call_args.args[2])
        self.assertTrue(self.ai._persistent_context.enabled("capri"))
        engine.phase=VoicePhase.IDLE
        other=Mock()
        engine._handle("memory_request",("memory-test",data,other))
        other.publish_memory_result.assert_not_called()
        engine._handle("memory_request",("memory-test",data,feed))
        self.assertTrue(feed.publish_memory_result.call_args.args[2])
        self.assertFalse(self.ai._persistent_context.enabled("capri"))

    def test_legacy_does_not_create_context_database(self):
        from dataclasses import replace
        path=self.settings.data_dir/"legacy"
        Assistant(replace(self.settings,character_id="",data_dir=path))
        self.assertFalse((path/"character_context.db").exists())


if __name__=="__main__":
    unittest.main()
