"""v5.13 phase 2: opt-in manual provenance ledger for saved web URLs.

Only explicit user annotations are stored; this is NOT metadata
verification or corroboration. Never calls a network or model provider.
Existing knowledge, claims, reviews and research job states are untouched.
"""
from __future__ import annotations

import hashlib
import ipaddress
import json
import re
import sqlite3
import time
import unicodedata
from dataclasses import dataclass
from datetime import date
from urllib.parse import urlsplit, urlunsplit

from satou.memory.knowledge import KnowledgeStore

FIELDS = ("publisher", "author", "published_on",
          "original_url", "relationship", "note")
RELATIONSHIPS = frozenset({
    "unknown", "possible_original", "possible_reprint", "possible_citation",
})
MAX_JSON = 1600
MAX_HISTORY = 20
LENGTHS = {
    "publisher": 100, "author": 100, "published_on": 10,
    "original_url": 500, "relationship": 24, "note": 240,
}
# Reject obvious personal identifiers, secrets and file paths rather than
# exposing private data in an audit or propagating to future prompts.
_SENSITIVE = re.compile(
    r"(?:[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}|"
    r"\b(?:api[_ -]?key|access[_ -]?token|password|passwd|"
    r"secret[_ -]?key|bearer)\s*[:=]\s*\S+|"
    r"\b[A-Za-z]:[\\/]|\\\\|"
    r"(?<!\d)\d{12,19}(?!\d)|"
    r"(?:\+?62|0)[\s.-]?(?:\d[\s.-]?){9,12})", re.I,
)


def _plain(value: str, limit: int) -> str:
    if type(value) is not str or len(value) > limit * 3:
        raise ValueError("Panjang anotasi tidak valid")
    normalized = unicodedata.normalize("NFKC", value).strip()
    if (len(normalized) > limit or not normalized
            or any(unicodedata.category(c)[0] == "C" for c in normalized)
            or _SENSITIVE.search(normalized)):
        raise ValueError("Anotasi berpotensi memuat data privat")
    return normalized


def _public_url(raw: str) -> str:
    value = _plain(raw, LENGTHS["original_url"])
    try:
        parsed = urlsplit(value)
        host = parsed.hostname
        if (parsed.scheme != "https" or not parsed.netloc or not host
                or parsed.username is not None or parsed.password is not None
                or parsed.query or parsed.fragment
                or parsed.port not in (None, 443)
                or "." not in host):
            raise ValueError("URL provenance harus HTTPS publik tanpa query")
        lower = host.casefold().rstrip(".")
        if (lower == "localhost" or lower.endswith(
                (".local", ".localhost", ".internal", ".test", ".invalid")
            ) or "%" in lower or " " in lower):
            raise ValueError("Hostname lokal tidak diperbolehkan")
        try:
            ip = ipaddress.ip_address(lower)
        except ValueError:
            pass
        else:
            if not ip.is_global:
                raise ValueError("IP bukan alamat publik")
        if any(c.isspace() for c in value):
            raise ValueError("URL berisi whitespace")
        # The public URL is not fetched: this validates saved metadata only.
        netloc = lower + (":443" if parsed.port == 443 else "")
        return urlunsplit(("https", netloc, parsed.path, "", ""))
    except (ValueError, AttributeError) as exc:
        raise ValueError("URL provenance tidak memenuhi aturan privasi") from None


def parse_patch(raw: str) -> dict[str, str | None]:
    """Strict JSON patch; null explicitly clears a field.

    Omitted fields retain their previous snapshot values.
    """
    if type(raw) is not str or not 2 <= len(raw) <= MAX_JSON:
        raise ValueError("Masukkan objek JSON pendek")
    try:
        obj = json.loads(raw)
    except (TypeError, ValueError):
        raise ValueError("JSON anotasi tidak valid") from None
    if not isinstance(obj, dict) or not obj or set(obj) - set(FIELDS):
        raise ValueError("Kolom provenance tidak dikenal")
    patch = {}
    for key, value in obj.items():
        if value is None:
            patch[key] = "unknown" if key == "relationship" else None
            continue
        if type(value) is not str:
            raise ValueError("Kolom provenance harus string atau null")
        if key == "original_url":
            patch[key] = _public_url(value)
        elif key == "published_on":
            cleaned = _plain(value, 10)
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", cleaned):
                raise ValueError("published_on harus YYYY-MM-DD")
            try:
                year = date.fromisoformat(cleaned).year
            except ValueError:
                raise ValueError("Tanggal publikasi tidak valid") from None
            if not 1900 <= year <= 2100:
                raise ValueError("Tahun publikasi di luar batas")
            patch[key] = cleaned
        elif key == "relationship":
            cleaned = _plain(value, LENGTHS[key])
            if cleaned not in RELATIONSHIPS:
                raise ValueError("Hubungan sumber tidak dikenal")
            patch[key] = cleaned
        else:
            patch[key] = _plain(value, LENGTHS[key])
    return patch


def _fingerprint(source) -> str:
    payload = json.dumps(
        [source[1], source[2], source[3]], ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class SourceRow:
    source_id: int
    knowledge_id: int
    url: str
    source_title: str
    knowledge_title: str
    first_seen_at: int
    hostname: str
    fingerprint: str


@dataclass(frozen=True)
class Annotation:
    source_id: int
    version: int
    publisher: str | None
    author: str | None
    published_on: str | None
    original_url: str | None
    relationship: str
    note: str | None
    recorded_at: int
    source_fingerprint: str


@dataclass(frozen=True)
class AnnotationPreview:
    source: SourceRow
    expected_version: int
    values: tuple[str | None, ...]
    changed: bool
    rebased: bool = False


class ProvenanceRegistry:
    """App-level append-only provenance snapshots in satou_knowledge.db."""

    def __init__(self, knowledge: KnowledgeStore):
        self.knowledge = knowledge
        with knowledge._connect() as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS knowledge_source_provenance ("
                "id INTEGER PRIMARY KEY,"
                "source_id INTEGER NOT NULL "
                "REFERENCES knowledge_sources(id) ON DELETE CASCADE,"
                "version INTEGER NOT NULL CHECK(version>=1),"
                "publisher TEXT,author TEXT,published_on TEXT,"
                "original_url TEXT,relationship TEXT NOT NULL "
                "CHECK(relationship IN ('unknown','possible_original',"
                "'possible_reprint','possible_citation')),"
                "note TEXT,method TEXT NOT NULL "
                "CHECK(method='manual_unverified'),"
                "source_fingerprint TEXT NOT NULL,"
                "recorded_at INTEGER NOT NULL,"
                "UNIQUE(source_id,version))"
            )
            db.execute(
                "CREATE INDEX IF NOT EXISTS knowledge_source_provenance_latest "
                "ON knowledge_source_provenance(source_id,version DESC)"
            )

    @staticmethod
    def _source_from_row(row) -> SourceRow:
        if row is None:
            raise ValueError("Source ID tidak ditemukan")
        hostname = (urlsplit(str(row[2])).hostname or "tidak_tersedia").casefold()
        return SourceRow(
            source_id=int(row[0]), knowledge_id=int(row[1]),
            url=str(row[2]), source_title=str(row[3]),
            knowledge_title=str(row[4]), first_seen_at=int(row[5]),
            hostname=hostname, fingerprint=_fingerprint(row),
        )

    @staticmethod
    def _source(db, source_id: int) -> SourceRow:
        if type(source_id) is not int or source_id <= 0:
            raise ValueError("ID sumber tidak valid")
        row = db.execute(
            "SELECT s.id,s.knowledge_id,s.url,s.source_title,"
            "k.title,s.first_seen_at "
            "FROM knowledge_sources s JOIN knowledge_items k "
            "ON k.id=s.knowledge_id WHERE s.id=?", (source_id,)
        ).fetchone()
        return ProvenanceRegistry._source_from_row(row)

    @staticmethod
    def _latest(db, source_id: int) -> Annotation | None:
        row = db.execute(
            "SELECT source_id,version,publisher,author,published_on,"
            "original_url,relationship,note,recorded_at,source_fingerprint "
            "FROM knowledge_source_provenance "
            "WHERE source_id=? ORDER BY version DESC LIMIT 1", (source_id,)
        ).fetchone()
        return Annotation(*row) if row else None

    def get(self, source_id: int) -> tuple[SourceRow, Annotation | None]:
        with self.knowledge._connect() as db:
            source = self._source(db, source_id)
            latest = self._latest(db, source_id)
        return source, latest

    def stats(self) -> dict[str, int]:
        with self.knowledge._connect() as db:
            count = int(db.execute(
                "SELECT COUNT(*) FROM knowledge_sources"
            ).fetchone()[0])
            annotated = int(db.execute(
                "SELECT COUNT(DISTINCT source_id) "
                "FROM knowledge_source_provenance"
            ).fetchone()[0])
            revisions = int(db.execute(
                "SELECT COUNT(*) FROM knowledge_source_provenance"
            ).fetchone()[0])
        return {
            "sources": count, "annotated": annotated,
            "unannotated": count - annotated, "revisions": revisions,
        }

    def list_sources(self, limit: int = 20) -> list[tuple[SourceRow, Annotation | None]]:
        if type(limit) is not int or not 1 <= limit <= MAX_HISTORY:
            raise ValueError("Batas daftar 1-20")
        with self.knowledge._connect() as db:
            rows = db.execute(
                "SELECT s.id,s.knowledge_id,s.url,s.source_title,"
                "k.title,s.first_seen_at "
                "FROM knowledge_sources s JOIN knowledge_items k "
                "ON k.id=s.knowledge_id ORDER BY s.id LIMIT ?", (limit,)
            ).fetchall()
            output = [(self._source_from_row(row),
                       self._latest(db, int(row[0]))) for row in rows]
        return output

    def history(self, source_id: int, limit: int = 10) -> list[Annotation]:
        if type(limit) is not int or not 1 <= limit <= MAX_HISTORY:
            raise ValueError("Batas riwayat 1-20")
        with self.knowledge._connect() as db:
            self._source(db, source_id)
            rows = db.execute(
                "SELECT source_id,version,publisher,author,published_on,"
                "original_url,relationship,note,recorded_at,source_fingerprint "
                "FROM knowledge_source_provenance "
                "WHERE source_id=? ORDER BY version DESC LIMIT ?",
                (source_id, limit)
            ).fetchall()
        return [Annotation(*row) for row in rows]

    def preview(self, source_id: int, raw_json: str) -> AnnotationPreview:
        patch = parse_patch(raw_json)
        source, previous = self.get(source_id)
        rebased = bool(
            previous is not None
            and previous.source_fingerprint != source.fingerprint
        )
        if rebased and set(patch) != set(FIELDS):
            raise ValueError(
                "Sumber berubah sejak anotasi lama; harus input semua field "
                "untuk versi sumber baru (gunakan null bila unknown)"
            )
        current = {
            name: (getattr(previous, name) if previous and not rebased
                   else "unknown" if name == "relationship" else None)
            for name in FIELDS
        }
        merged = {**current, **patch}
        return AnnotationPreview(
            source=source,
            expected_version=previous.version if previous else 0,
            values=tuple(merged[k] for k in FIELDS),
            changed=merged != current or rebased,
            rebased=rebased,
        )

    def commit(self, preview: AnnotationPreview, *, approved: bool) -> bool:
        """Only explicit approval and an unchanged source+version permit insert."""
        if type(preview) is not AnnotationPreview or approved is not True:
            raise ValueError("Anotasi memerlukan persetujuan eksplisit")
        with self.knowledge._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            source = self._source(db, preview.source.source_id)
            previous = self._latest(db, source.source_id)
            current_version = previous.version if previous else 0
            if (source.fingerprint != preview.source.fingerprint
                    or current_version != preview.expected_version):
                raise ValueError("Sumber/anotasi berubah selama persetujuan")
            stale_prior = bool(
                previous is not None
                and previous.source_fingerprint != source.fingerprint
            )
            if stale_prior != preview.rebased:
                raise ValueError("Status versi sumber berubah saat persetujuan")
            expected = {
                name: (getattr(previous, name) if previous and not stale_prior
                       else "unknown" if name == "relationship" else None)
                for name in FIELDS
            }
            proposed = dict(zip(FIELDS, preview.values))
            if proposed == expected and not preview.rebased:
                return False
            if not preview.changed:
                raise ValueError("Preview tidak sesuai")
            # Revalidate even after the user prompt. The only accepted
            # storage representation is exactly the conservative parser.
            for key, val in proposed.items():
                if val is None:
                    if key == "relationship":
                        raise ValueError("Hubungan tidak valid")
                    continue
                if parse_patch(json.dumps({key: val}))[key] != val:
                    raise ValueError("Anotasi tidak konsisten")
            db.execute(
                "INSERT INTO knowledge_source_provenance "
                "(source_id,version,publisher,author,published_on,"
                "original_url,relationship,note,method,source_fingerprint,"
                "recorded_at) VALUES(?,?,?,?,?,?,?,?, 'manual_unverified',?,?)",
                (source.source_id, current_version + 1,
                 *preview.values, source.fingerprint, int(time.time()))
            )
        return True
