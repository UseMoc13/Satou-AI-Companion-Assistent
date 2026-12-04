"""Manual and non-destructive migration. Does not copy old embeddings or raw conversations."""
import argparse
from contextlib import closing
from pathlib import Path
import sqlite3
from satou.memory.store import MemoryStore


def migrate(source: Path, dest: Path) -> tuple[int, int]:
    source = Path(source)
    dest = Path(dest)
    if not source.is_file():
        raise FileNotFoundError(source)
    if source.resolve() == dest.resolve():
        raise ValueError('Source and destination must be different')
    source_uri = source.resolve().as_uri() + '?mode=ro'
    target = MemoryStore(dest)
    # Closing the read-only source connection is essential for Windows cleanup.
    with closing(sqlite3.connect(source_uri, uri=True)) as db:
        columns = {c[1] for c in db.execute('PRAGMA table_info(memories)')}
        if not {'content', 'category'}.issubset(columns):
            raise ValueError('Legacy database does not contain memories(content,category)')
        query = 'SELECT content,category FROM memories' + (' WHERE active=1' if 'active' in columns else '')
        rows = db.execute(query).fetchall()
    inserted = sum(target.remember(content, category or 'legacy') for content, category in rows if content)
    return inserted, len(rows)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--source', required=True, type=Path)
    p.add_argument('--dest', default=Path('data/satou.db'), type=Path)
    args = p.parse_args()
    added, total = migrate(args.source, args.dest)
    print(f'Migrated {added} new memories from {total} active legacy records. Original untouched.')
