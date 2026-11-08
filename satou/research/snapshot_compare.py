"""v5.14 phase 4 — offline, read-only comparison of consented JSON snapshots.

Only fixed generated basenames under SATOU_DATA_DIR/research_reports/ are
accepted; never arbitrary paths, imports, URLs, markdown parsers, cloud/model
calls, filesystem writes, or SQLite operations. Validation is fail-closed.
A matching digest verifies internal *consistency*, NOT authenticity/truth.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import stat
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from satou.research.audit_export import (
    MAX_EXPORT_BYTES, SCHEMA, _canonical, _ALLOWED_FLAGS,
    _ALLOWED_VERDICTS, _ALLOWED_SCOPES, _ALLOWED_REASONS,
    _ALLOWED_DECISIONS, _ALLOWED_EVENTS, _ALLOWED_DETAILS,
    _ALLOWED_STATES, _ALLOWED_ADVICE, _CAUTIONS,
)

MAX_LIST = 20
MAX_SCAN = 500
MAX_CHANGES_DISPLAY = 40
_FILE_RE = re.compile(
    r"claim-(?P<claim>[0-9]{6,9})-"
    r"(?P<stamp>[0-9]{8}T[0-9]{6}Z)-"
    r"(?P<hash>[0-9a-f]{12})(?:-(?:0[1-9]|[1-9][0-9]))?\.json\Z"
)
_HEX_RE = re.compile(r"[0-9a-f]{64}\Z")
_UTC_RE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z\Z")
_METRICS = (
    "linked_evidence_total", "inspected_evidence_count",
    "linked_source_urls_total", "source_urls_inspected",
    "source_urls_in_cluster_window", "provenance_current_count",
    "provenance_stale_count", "historical_pair_reviews_without_current_edge",
)
_TIMELINE_METRICS = ("total_known_events", "displayed_events", "omitted_events")


@dataclass(frozen=True)
class SnapshotSummary:
    filename: str
    claim_id: int
    captured_at_utc: str
    digest_prefix: str
    valid: bool


@dataclass(frozen=True)
class SnapshotListing:
    entries: tuple[SnapshotSummary, ...]
    skipped_nonmatching: int
    scan_truncated: bool


@dataclass(frozen=True)
class SnapshotComparison:
    old_filename: str
    new_filename: str
    claim_id: int
    old_captured: str
    new_captured: str
    same_content: bool
    changes: tuple[str, ...]
    omitted_changes: int
    coverage_warning: bool


def _keys(value, expected: tuple[str, ...]) -> dict:
    if type(value) is not dict or set(value) != set(expected):
        raise ValueError("Snapshot schema fields invalid")
    return value


def _positive(value, *, maximum: int = 1_000_000_000,
              minimum: int = 0) -> int:
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError("Snapshot numeric field invalid")
    return value


def _boolean(value) -> bool:
    if type(value) is not bool:
        raise ValueError("Snapshot boolean field invalid")
    return value


def _codes(values, permitted: frozenset[str], *, bound: int = 30) -> tuple[str, ...]:
    if type(values) is not list or len(values) > bound:
        raise ValueError("Snapshot diagnostic codes invalid")
    for label in values:
        if type(label) is not str or label not in permitted:
            raise ValueError("Snapshot contains unknown diagnostic code")
    return tuple(values)


def _time(text: str) -> datetime:
    if type(text) is not str or not _UTC_RE.fullmatch(text):
        raise ValueError("Invalid UTC timestamp")
    parsed = datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(
        tzinfo=timezone.utc
    )
    if parsed.strftime("%Y-%m-%dT%H:%M:%SZ") != text:
        raise ValueError("Noncanonical timestamp")
    return parsed


def _object_no_duplicates(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("Duplicate JSON key")
        obj[key] = value
    return obj


def _validate(data: dict, filename: str) -> dict:
    """Accept exactly the v5.14 phase 3 serialized safety-only schema."""
    match = _FILE_RE.fullmatch(filename)
    if match is None:
        raise ValueError("Not a generated JSON snapshot filename")
    _keys(data, (
        "captured_at_utc", "content_sha256", "schema", "claim_id",
        "verification_status", "assessment", "timeline",
        "recommendations", "cautions",
    ))
    if data["schema"] != SCHEMA or data["verification_status"] != "unverified":
        raise ValueError("Unsupported schema or verified status")
    claim_id = _positive(data["claim_id"], maximum=999_999_999, minimum=1)
    if claim_id != int(match["claim"]):
        raise ValueError("Claim ID filename mismatch")
    timestamp = _time(data["captured_at_utc"])
    if timestamp.strftime("%Y%m%dT%H%M%SZ") != match["stamp"]:
        raise ValueError("Capture timestamp filename mismatch")
    digest = data["content_sha256"]
    if type(digest) is not str or not _HEX_RE.fullmatch(digest):
        raise ValueError("Invalid content hash")
    if digest[:12] != match["hash"]:
        raise ValueError("Hash prefix filename mismatch")

    assessment = _keys(data["assessment"], (
        "flags", *_METRICS, "evidence", "direct_dependency_candidates",
    ))
    _codes(assessment["flags"], _ALLOWED_FLAGS, bound=5)
    for key in _METRICS:
        _positive(assessment[key])
    evidence = assessment["evidence"]
    if type(evidence) is not list or len(evidence) > 5:
        raise ValueError("Unbounded evidence list")
    ev_ids = set()
    for item in evidence:
        _keys(item, (
            "evidence_id", "local_review_labels", "scope_warnings",
            "stale_review_count", "linked_url_count",
        ))
        ev_id = _positive(item["evidence_id"], minimum=1)
        if ev_id in ev_ids:
            raise ValueError("Repeated evidence ID")
        ev_ids.add(ev_id)
        _codes(item["local_review_labels"], _ALLOWED_VERDICTS, bound=3)
        _codes(item["scope_warnings"], _ALLOWED_SCOPES, bound=2)
        _positive(item["stale_review_count"])
        _positive(item["linked_url_count"])
    if assessment["inspected_evidence_count"] != len(evidence):
        raise ValueError("Evidence count mismatch")
    if (assessment["linked_evidence_total"] < len(evidence)
            or assessment["linked_source_urls_total"] <
            assessment["source_urls_inspected"]
            or assessment["source_urls_inspected"] > 40
            or assessment["source_urls_in_cluster_window"] >
            assessment["source_urls_inspected"]):
        raise ValueError("Assessment scope inconsistent")
    pairs = assessment["direct_dependency_candidates"]
    if type(pairs) is not list or len(pairs) > 190:
        raise ValueError("Unbounded dependency pair list")
    pair_keys = set()
    for pair in pairs:
        _keys(pair, (
            "source_a", "source_b", "signals", "manual_decision",
            "manual_review_version", "stale_review",
        ))
        a = _positive(pair["source_a"], minimum=1)
        b = _positive(pair["source_b"], minimum=1)
        if a == b or (a, b) in pair_keys:
            raise ValueError("Invalid dependency pair")
        pair_keys.add((a, b))
        _codes(pair["signals"], _ALLOWED_REASONS, bound=4)
        if (type(pair["manual_decision"]) is not str
                or pair["manual_decision"] not in _ALLOWED_DECISIONS):
            raise ValueError("Unknown manual decision")
        _positive(pair["manual_review_version"])
        _boolean(pair["stale_review"])

    timeline = _keys(data["timeline"], (
        *_TIMELINE_METRICS, "partial", "events",
    ))
    for key in _TIMELINE_METRICS:
        _positive(timeline[key])
    _boolean(timeline["partial"])
    events = timeline["events"]
    if type(events) is not list or len(events) > 30:
        raise ValueError("Unbounded event list")
    if (timeline["displayed_events"] != len(events)
            or timeline["total_known_events"] <
            timeline["displayed_events"]
            or timeline["omitted_events"] !=
            timeline["total_known_events"] - len(events)):
        raise ValueError("Inconsistent event count")
    for event in events:
        _keys(event, (
            "at_utc", "kind", "item_a", "item_b",
            "version", "detail", "state",
        ))
        if event["at_utc"] is not None:
            _time(event["at_utc"])
        for key in ("item_a", "item_b", "version"):
            _positive(event[key])
        for field, allowed in (
            ("kind", _ALLOWED_EVENTS),
            ("detail", _ALLOWED_DETAILS),
            ("state", _ALLOWED_STATES),
        ):
            if type(event[field]) is not str or event[field] not in allowed:
                raise ValueError("Unknown timeline diagnostic")
    recommendations = data["recommendations"]
    if type(recommendations) is not list or len(recommendations) > 5:
        raise ValueError("Invalid recommendation list")
    for item in recommendations:
        _keys(item, ("code",))
        if type(item["code"]) is not str or item["code"] not in _ALLOWED_ADVICE:
            raise ValueError("Unknown research recommendation")
    if type(data["cautions"]) is not list or tuple(data["cautions"]) != _CAUTIONS:
        raise ValueError("Missing/altered caveats")

    # The original digest excludes timestamp and hash. This only detects
    # accidental changes or tampering *without recomputing the digest*;
    # it is not a signature or evidence of publisher authenticity.
    safe_payload = {
        key: value for key, value in data.items()
        if key not in ("captured_at_utc", "content_sha256")
    }
    actual = hashlib.sha256(_canonical(safe_payload)).hexdigest()
    if actual != digest:
        raise ValueError("Snapshot content SHA-256 mismatch")
    return data


def _directory(base_dir: Path) -> Path | None:
    base = Path(base_dir)
    if base.is_symlink() or not base.is_dir():
        raise ValueError("Unsafe data directory")
    reports = base / "research_reports"
    if reports.is_symlink():
        raise ValueError("Symlinked snapshot directory")
    if not reports.exists():
        return None
    if not reports.is_dir():
        raise ValueError("Snapshot directory is not a directory")
    if not reports.resolve().is_relative_to(base.resolve()):
        raise ValueError("Snapshot directory outside data directory")
    return reports


def _read_snapshot(reports: Path, filename: str) -> dict:
    if type(filename) is not str or _FILE_RE.fullmatch(filename) is None:
        raise ValueError("Invalid snapshot filename")
    path = reports / filename
    if path.is_symlink() or not path.is_file():
        raise ValueError("Snapshot missing or unsafe file")
    if not path.resolve().is_relative_to(reports.resolve()):
        raise ValueError("Snapshot escapes local reports directory")
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0)
    flags |= getattr(os, "O_NOFOLLOW", 0)
    flags |= getattr(os, "O_NONBLOCK", 0)
    fd = os.open(path, flags)
    with os.fdopen(fd, "rb") as stream:
        metadata = os.fstat(stream.fileno())
        if (not stat.S_ISREG(metadata.st_mode)
                or metadata.st_size > MAX_EXPORT_BYTES):
            raise ValueError("Oversized or non-regular snapshot")
        raw = stream.read(MAX_EXPORT_BYTES + 1)
    if len(raw) > MAX_EXPORT_BYTES:
        raise ValueError("Oversized snapshot")
    try:
        value = json.loads(
            raw.decode("utf-8"), object_pairs_hook=_object_no_duplicates,
            parse_constant=lambda _: (_ for _ in ()).throw(
                ValueError("Nonfinite JSON number")
            ),
        )
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("Invalid UTF-8 JSON") from exc
    return _validate(value, filename)


def list_snapshots(base_dir: Path, limit: int = 10) -> SnapshotListing:
    """List local JSON exports only; no opening of arbitrary filenames."""
    if type(limit) is not int or not 1 <= limit <= MAX_LIST:
        raise ValueError("List limit must be 1-20")
    reports = _directory(base_dir)
    if reports is None:
        return SnapshotListing((), 0, False)
    candidates = []
    nonmatching = 0
    with os.scandir(reports) as iterator:
        for i, entry in enumerate(iterator):
            if i >= MAX_SCAN:
                return _summaries(reports, candidates, nonmatching, limit, True)
            if _FILE_RE.fullmatch(entry.name) is None:
                nonmatching += 1
            else:
                candidates.append(entry.name)
    return _summaries(reports, candidates, nonmatching, limit, False)


def _summaries(reports, candidates, nonmatching, limit, truncated):
    # Filename includes UTC capture time, making lexicographic reverse
    # order chronological for fixed claim ID. Sort by parsed timestamp.
    names = sorted(
        candidates,
        key=lambda s: (_FILE_RE.fullmatch(s)["stamp"], s),
        reverse=True,
    )[:limit]
    results = []
    for name in names:
        valid = True
        try:
            d = _read_snapshot(reports, name)
            claim_id, stamp, digest = (
                d["claim_id"], d["captured_at_utc"], d["content_sha256"][:12]
            )
        except (OSError, ValueError, TypeError):
            valid = False
            m = _FILE_RE.fullmatch(name)
            claim_id, stamp, digest = (
                int(m["claim"]), m["stamp"], m["hash"]
            )
            stamp = (stamp[:4] + "-" + stamp[4:6] + "-" + stamp[6:8]
                     + "T" + stamp[9:11] + ":" + stamp[11:13] + ":"
                     + stamp[13:15] + "Z")
        results.append(SnapshotSummary(name, claim_id, stamp, digest, valid))
    return SnapshotListing(tuple(results), nonmatching, truncated)


def compare_snapshots(base_dir: Path, older_filename: str,
                      newer_filename: str) -> SnapshotComparison:
    """Compare two sanitized snapshots of the SAME claim only."""
    if (type(older_filename) is not str or
            type(newer_filename) is not str or
            older_filename == newer_filename):
        raise ValueError("Choose two different snapshot filenames")
    reports = _directory(base_dir)
    if reports is None:
        raise ValueError("No snapshot directory")
    old = _read_snapshot(reports, older_filename)
    new = _read_snapshot(reports, newer_filename)
    if old["claim_id"] != new["claim_id"]:
        raise ValueError("Snapshots refer to different claims")
    if _time(new["captured_at_utc"]) < _time(old["captured_at_utc"]):
        raise ValueError("Use oldest snapshot first")
    changed: list[str] = []
    def add(msg: str):
        changed.append(msg)
    aa, bb = old["assessment"], new["assessment"]
    oldflags = set(aa["flags"])
    newflags = set(bb["flags"])
    for flag in sorted(newflags - oldflags):
        add(f"Flag added: {flag}")
    for flag in sorted(oldflags - newflags):
        add(f"Flag removed: {flag}")
    for field in _METRICS:
        if aa[field] != bb[field]:
            add(f"Assessment {field}: {aa[field]} -> {bb[field]}")
    for section, key, detail_fields in (
        ("Evidence", "evidence", (
            "local_review_labels", "scope_warnings",
            "stale_review_count", "linked_url_count",
        )),
        ("Pair", "direct_dependency_candidates", (
            "signals", "manual_decision", "manual_review_version",
            "stale_review",
        )),
    ):
        def indexed(root):
            if section == "Evidence":
                return {x["evidence_id"]: x for x in root[key]}
            return {
                (x["source_a"], x["source_b"]): x for x in root[key]
            }
        left, right = indexed(aa), indexed(bb)
        def label(k):
            return (f"#{k}" if isinstance(k, int)
                    else f"#{k[0]}/#{k[1]}")
        for ident in sorted(right.keys() - left.keys()):
            add(f"{section} {label(ident)} appears in later snapshot")
        for ident in sorted(left.keys() - right.keys()):
            add(f"{section} {label(ident)} absent in later bounded snapshot")
        for ident in sorted(left.keys() & right.keys()):
            for field in detail_fields:
                before, after = left[ident][field], right[ident][field]
                if before != after:
                    if isinstance(before, list):
                        before, after = ",".join(before) or "none", ",".join(after) or "none"
                    add(f"{section} {label(ident)} {field}: {before} -> {after}")
    ta, tb = old["timeline"], new["timeline"]
    for field in (*_TIMELINE_METRICS, "partial"):
        if ta[field] != tb[field]:
            add(f"Timeline {field}: {ta[field]} -> {tb[field]}")
    def event_keys(timeline):
        return {
            (e["kind"], e["item_a"], e["item_b"],
             e["version"], e["at_utc"]): e for e in timeline["events"]
        }
    left, right = event_keys(ta), event_keys(tb)
    for event in sorted(right.keys() - left.keys(), key=str):
        kind, a, b, version, timestamp = event
        add(f"Timeline observed: {kind} #{a}" +
            (f"/#{b}" if b else "") + f" v{version}")
    for event in sorted(left.keys() - right.keys(), key=str):
        kind, a, b, version, timestamp = event
        add(f"Timeline not displayed later: {kind} #{a}" +
            (f"/#{b}" if b else "") + f" v{version}")
    for event in sorted(left.keys() & right.keys(), key=str):
        if (left[event]["detail"], left[event]["state"]) != (
                right[event]["detail"], right[event]["state"]):
            kind, a, b, version, timestamp = event
            add(f"Timeline diagnostic revised: {kind} #{a}" +
                (f"/#{b}" if b else "") + f" v{version}" +
                f": {left[event]['detail']}/{left[event]['state']} -> " +
                f"{right[event]['detail']}/{right[event]['state']}")
    oldsteps = {x["code"] for x in old["recommendations"]}
    newsteps = {x["code"] for x in new["recommendations"]}
    for step in sorted(newsteps - oldsteps):
        add(f"Recommendation added: {step}")
    for step in sorted(oldsteps - newsteps):
        add(f"Recommendation removed: {step}")
    if old["content_sha256"] != new["content_sha256"] and not changed:
        add("Sanitized content differs in an unlisted ordering/metadata detail.")
    # The comparison is of *saved bounded reports*, not a fresh audit.
    coverage = bool(
        ta["partial"] or tb["partial"]
        or aa["linked_evidence_total"] > aa["inspected_evidence_count"]
        or bb["linked_evidence_total"] > bb["inspected_evidence_count"]
        or aa["linked_source_urls_total"] > aa["source_urls_inspected"]
        or bb["linked_source_urls_total"] > bb["source_urls_inspected"]
        or aa["source_urls_in_cluster_window"] < aa["source_urls_inspected"]
        or bb["source_urls_in_cluster_window"] < bb["source_urls_inspected"]
        or ta["omitted_events"] or tb["omitted_events"]
    )
    return SnapshotComparison(
        older_filename, newer_filename, old["claim_id"],
        old["captured_at_utc"], new["captured_at_utc"],
        old["content_sha256"] == new["content_sha256"],
        tuple(changed[:MAX_CHANGES_DISPLAY]),
        max(0, len(changed) - MAX_CHANGES_DISPLAY),
        coverage,
    )


def format_listing(listing: SnapshotListing) -> list[str]:
    lines = [
        "[Satou] Snapshot JSON lokal (baca-saja, "
        "bukan validasi kebenaran sumber):"
    ]
    if not listing.entries:
        lines.append("  Belum ada snapshot JSON pada folder laporan.")
    for item in listing.entries:
        status = "hash_dan_skema_cocok" if item.valid else "INVALID_or_changed"
        lines.append(
            f"  Claim #{item.claim_id} | {item.captured_at_utc} | "
            f"{status} | {item.filename}"
        )
    if listing.scan_truncated:
        lines.append(
            f"  Audit daftar terbatas pada {MAX_SCAN} entri folder; "
            "file terbaru mungkin tidak termasuk."
        )
    lines += [
        "  Hanya JSON v1; Markdown tidak diparse untuk perbandingan.",
        "  Hash cocok berarti konsistensi internal, BUKAN otentik atau benar.",
        "  Tidak ada database, API, model, atau file yang diubah.",
    ]
    return lines


def format_comparison(result: SnapshotComparison) -> list[str]:
    lines = [
        f"[Satou] Research Snapshot Comparison claim #{result.claim_id}",
        f"  A (lama): {result.old_filename} | {result.old_captured}",
        f"  B (baru): {result.new_filename} | {result.new_captured}",
        f"  Konten audit tersaring: "
        f"{'identik' if result.same_content else 'berbeda'}",
    ]
    if result.changes:
        lines.extend("  Perubahan: " + row for row in result.changes)
    else:
        lines.append(
            "  Tidak ada perubahan pada konten audit tersaring "
            "yang tersimpan di kedua file."
        )
    if result.omitted_changes:
        lines.append(
            f"  +{result.omitted_changes} perubahan lain tidak ditampilkan."
        )
    if result.coverage_warning:
        lines.append(
            "  CAKUPAN TERBATAS: beberapa evidence/URL/timeline "
            "mungkin tidak ditampilkan oleh snapshot."
        )
    lines += [
        "  Ketiadaan event di laporan B bukan bukti data dihapus dari SQLite.",
        "  SHA-256 hanya konsistensi konten; tidak membuktikan otentisitas, "
        "independensi sumber, atau kebenaran klaim.",
        "  Snapshot JSON yang disimpan dibandingkan secara lokal; "
        "tidak membuat/menyunting database, file, search job, atau model.",
    ]
    return lines
