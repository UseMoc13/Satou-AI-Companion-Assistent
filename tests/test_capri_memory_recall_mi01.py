import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from datetime import datetime,timezone
from unittest.mock import Mock,patch
from satou.memory.capri_memory_recall_mi01 import parse_request,read_manual_records,select_records,recall_reply
from satou.core import groq_chat_gateway_h39 as gateway

class ManualRecallTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name)
        self.path=self.base/"capri_manual_context.db"
        self.ai=SimpleNamespace(settings=SimpleNamespace(character_id="capri",companion_enabled=True,
                                companion_memory=True,data_dir=self.base))
    def seed(self,rows):
        with closing(sqlite3.connect(self.path)) as conn,conn:
            conn.execute("CREATE TABLE capri_manual_facts(id TEXT PRIMARY KEY,kind TEXT,subject TEXT,updated_at TEXT,created_at TEXT,revision INTEGER,share_with_groq INTEGER)")
            conn.executemany("INSERT INTO capri_manual_facts VALUES(?,?,?,?,?,?,?)",
                [(str(i),k,s,t,t,1,0) for i,(k,s,t) in enumerate(rows)])
    def test_parse_and_scope(self):
        self.assertEqual(parse_request("Capri, cek memori Capri tentang proyek Satou"),("project","satou"))
        self.assertEqual(parse_request("Apa isi memori Capri?"),(None,""))
        for text in ("Apa itu kopi?","Jangan cek memori Capri","cek memori Capri lalu hapus"):
            self.assertIsNone(parse_request(text))
    def test_missing_never_creates(self):
        self.assertEqual(read_manual_records(self.base),[])
        self.assertFalse(self.path.exists())
    def test_local_only_read_and_relevance(self):
        self.seed([("project","Proyek Satou","2026-12-01T00:00:00+00:00"),
                   ("preference","Aku suka kopi","2026-12-01T00:00:00+00:00")])
        before=self.path.read_bytes()
        answer=recall_reply(self.ai,"Capri, cek memori Capri tentang proyek Satou")
        self.assertIn("Proyek Satou",answer)
        self.assertNotIn("kopi",answer)
        self.assertEqual(before,self.path.read_bytes())
    def test_conflict_and_age(self):
        rows=[("preference","Aku suka kopi","2026-01-01T00:00:00+00:00"),
              ("preference","Aku tidak suka kopi","2026-01-01T00:00:00+00:00"),
              ("project","Proyek Satou","2026-01-01T00:00:00+00:00")]
        records,blocked=select_records(rows,None,"",now=datetime(2026,12,3,tzinfo=timezone.utc))
        self.assertEqual(blocked,2)
        self.assertEqual(records,[("project","Proyek Satou","older_90d")])
    def test_limit_and_exact_topic(self):
        rows=[("project",f"Proyek Satou {i}","2026-12-01T00:00:00+00:00") for i in range(6)]
        self.assertEqual(len(select_records(rows,"project","satou")[0]),4)
        self.assertEqual(select_records(rows,"project","satou kopi")[0],[])
    def test_non_capri_or_disabled(self):
        self.ai.settings.character_id="satou"
        self.assertIsNone(recall_reply(self.ai,"Apa isi memori Capri?"))
        self.ai.settings.character_id="capri"
        self.ai.settings.companion_memory=False
        with patch("satou.memory.capri_memory_recall_mi01.read_manual_records") as read:
            self.assertIn("nonaktif",recall_reply(self.ai,"Apa isi memori Capri?"))
            read.assert_not_called()
    def test_groq_active_never_sends(self):
        self.seed([("preference","Aku suka kopi","2026-12-01T00:00:00+00:00")])
        state=gateway.state(self.ai)
        state.active=True
        state.history=[{"role":"user","content":"hello"}]
        cloud=Mock(side_effect=AssertionError("no transport"))
        answer,backend=gateway.process_typed_turn(self.ai,"Apa isi memori Capri?",cloud=cloud)
        self.assertIn("kopi",answer)
        self.assertEqual(backend,"local-capri-memory")
        cloud.assert_not_called()
        self.assertEqual(state.history,[])
    def test_qwen_only_no_model(self):
        state=gateway.state(self.ai)
        state.local_only=True
        with patch.object(gateway,"_local_fallback",side_effect=AssertionError("no model")):
            answer,backend=gateway.process_local_only_turn(self.ai,"Apa isi memori Capri?")
        self.assertEqual(backend,"local-capri-memory")
        self.assertIn("belum menemukan",answer)
    def test_invalid_and_truncated_fail_closed(self):
        self.seed([("project",f"Proyek contoh {i}","2026-12-01T00:00:00+00:00") for i in range(257)])
        self.assertIn("belum dapat kubaca",recall_reply(self.ai,"Apa isi memori Capri?"))
    def test_correction_seen_on_next_read(self):
        self.seed([("preference","Aku suka kopi","2026-12-01T00:00:00+00:00")])
        self.assertIn("kopi",recall_reply(self.ai,"Apa isi memori Capri?"))
        with closing(sqlite3.connect(self.path)) as conn,conn:
            conn.execute("UPDATE capri_manual_facts SET subject='Aku suka teh'")
        answer=recall_reply(self.ai,"Apa isi memori Capri?")
        self.assertIn("teh",answer)
        self.assertNotIn("kopi",answer)

    def test_backend_label_and_summary_boundary(self):
        root=Path(__file__).resolve().parents[1]
        feed=(root/"satou/desktop_bridge/voice_feed.py").read_text(encoding="utf-8")
        engine=(root/"satou/voice/engine.py").read_text(encoding="utf-8")
        self.assertIn('backend in ("local-guided","local-capri-memory")',feed)
        self.assertIn('None if backend=="local-capri-memory"',engine)
