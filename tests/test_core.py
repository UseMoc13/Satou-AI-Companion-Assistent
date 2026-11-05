import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from satou.core.router import route
from satou.memory.store import MemoryStore
from satou.tools.pc import read_text, open_website
from scripts.migrate_legacy_memory import migrate


class CoreTests(unittest.TestCase):
    def test_route(self):
        self.assertEqual(route('halo')[0], 'chat')
        self.assertEqual(route('!fast halo'), ('fast', 'halo'))
        self.assertEqual(route('!cloud test'), ('cloud', 'test'))

    def test_memory(self):
        with tempfile.TemporaryDirectory() as d:
            m = MemoryStore(Path(d) / 'mem.db')
            self.assertTrue(m.remember('Saya suka coding'))
            self.assertFalse(m.remember('Saya suka coding'))
            self.assertEqual(m.search('suka coding'), ['Saya suka coding'])
            self.assertTrue(m.forget(m.all_memories()[0][0]))
            self.assertEqual(m.all_memories(), [])

    def test_memory_connection_closes_on_error(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'mem.db'
            m = MemoryStore(path)
            with self.assertRaises(RuntimeError):
                with m.connect() as db:
                    db.execute("INSERT INTO memories(content, category, created_at) VALUES ('rollback', 'test', 'now')")
                    raise RuntimeError('force rollback')
            self.assertEqual(m.all_memories(), [])

    def test_path_block_traversal(self):
        with tempfile.TemporaryDirectory() as d:
            ws = Path(d) / 'workspace'
            ws.mkdir()
            (ws / 'ok.txt').write_text('hello')
            self.assertEqual(read_text('ok.txt', ws), 'hello')
            with self.assertRaises(ValueError):
                read_text('../private.txt', ws)

    def test_invalid_url(self):
        with self.assertRaises(ValueError):
            open_website('file:///etc/passwd')

    def test_legacy_migration(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / 'old.db'
            dst = Path(d) / 'new.db'
            with closing(sqlite3.connect(src)) as conn:
                with conn:
                    conn.execute('CREATE TABLE memories (content TEXT, category TEXT, active INTEGER)')
                    conn.execute('INSERT INTO memories VALUES (?,?,?)', ('Saya suka game', 'preference', 1))
                    conn.execute('INSERT INTO memories VALUES (?,?,?)', ('Tidak aktif', 'other', 0))
            self.assertEqual(migrate(src, dst), (1, 1))
            self.assertEqual(len(MemoryStore(dst).all_memories()), 1)


if __name__ == '__main__':
    unittest.main()
