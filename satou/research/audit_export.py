"""Satou v5.14 phase 3: consent-gated local research audit snapshots.

Uses only *allowlisted structured diagnostics* from v5.14 phases 1-2.
Never exports claim text, snippets, source URLs, manual notes, model
identifiers, or personal memory. Content SHA-256 is for snapshot comparison,
NOT authenticity, truth, or verification. No DB writes or provider calls.
"""
from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from satou.memory.knowledge import KnowledgeStore
from satou.research.audit_timeline import make_dossier

SCHEMA = "satou.research.audit.v1"
FORMATS = frozenset(("json", "md"))
MAX_EXPORT_BYTES = 65536
MAX_TIMELINE_EVENTS = 30
_ALLOWED_VERDICTS = frozenset(("entails", "contradicts", "insufficient"))
_ALLOWED_SCOPES = frozenset(("year_not_anchored", "platform_not_anchored"))
_ALLOWED_FLAGS = frozenset((
    "needs_more_evidence", "possible_source_dependency",
    "human_review_required", "audit_partial", "independence_unconfirmed",
))
_ALLOWED_REASONS = frozenset((
    "same_knowledge_item", "shared_12_word_run",
    "manual_possible_reprint", "manual_possible_citation",
))
_ALLOWED_DECISIONS = frozenset((
    "belum_direview", "possible_dependency",
    "insufficient_evidence", "rejected_hypothesis",
))
_ALLOWED_EVENTS = frozenset((
    "claim_recorded", "source_first_seen", "evidence_review",
    "provenance_annotation", "dependency_review",
))
_ALLOWED_DETAILS = frozenset((
    "candidate_recorded_local", "saved_first_seen_not_publication",
    "entails", "contradicts", "insufficient", "unknown",
    "possible_original", "possible_reprint", "possible_citation",
    "possible_dependency", "insufficient_evidence", "rejected_hypothesis",
))
_ALLOWED_STATES = frozenset((
    "recorded", "observed", "current", "stale", "superseded",
    "stale_or_outside_window",
))
_ALLOWED_ADVICE = frozenset((
    "review_uncertainties", "inspect_dependency", "seek_distinct_evidence",
    "inspect_coverage", "avoid_independence_claim",
))
_CAUTIONS = (
    "snapshot_unverified_not_a_fact_check",
    "review_labels_are_local_diagnostics",
    "manual_provenance_not_verified",
    "source_first_seen_is_local_recording_not_publication",
    "missing_dependency_edge_does_not_prove_independence",
    "snapshot_hash_is_for_comparison_not_authenticity",
)


@dataclass(frozen=True)
class ExportPreview:
    claim_id: int
    file_format: str
    timeline_limit: int
    captured_at: str
    payload_sha256: str
    document: str
    byte_count: int


def _num(value: int, *, upper: int = 1_000_000_000) -> int:
    if type(value) is not int or not 0 <= value <= upper:
        raise ValueError("Invalid audit identifier or count")
    return value


def _code(value: str, allowed: frozenset[str]) -> str:
    # Raw DB strings and external model output are never copied into exports.
    if type(value) is not str or value not in allowed:
        return "unknown"
    return value


def _utc(stamp: int) -> str | None:
    if type(stamp) is not int or not 0 < stamp < 4102444800:
        return None
    return datetime.fromtimestamp(
        stamp, timezone.utc
    ).strftime("%Y-%m-%dT%H:%M:%SZ")


def _data(dossier) -> dict:
    """Only vetted scalar data; no raw quotes, title, URL or note fields."""
    a = dossier.assessment
    t = dossier.timeline
    evidence = a.claim_evidence
    if a.claim_id != t.claim_id or a.claim_id != evidence.claim_id:
        raise ValueError("Inconsistent claim identifiers")

    return {
        "schema": SCHEMA,
        "claim_id": _num(a.claim_id),
        "verification_status": "unverified",
        "assessment": {
            "flags": [
                _code(label, _ALLOWED_FLAGS) for label in a.flags
            ],
            "linked_evidence_total": _num(evidence.linked_total),
            "inspected_evidence_count": len(evidence.inspected),
            "linked_source_urls_total": _num(a.linked_urls_total),
            "source_urls_inspected": _num(a.observed_urls),
            "source_urls_in_cluster_window": _num(a.urls_in_cluster_window),
            "provenance_current_count": _num(a.provenance_current),
            "provenance_stale_count": _num(a.provenance_stale),
            "historical_pair_reviews_without_current_edge": _num(
                a.historical_pairs_without_signal
            ),
            "evidence": [
                {
                    "evidence_id": _num(item.evidence_id),
                    "local_review_labels": [
                        _code(v, _ALLOWED_VERDICTS)
                        for v in item.valid_verdicts
                    ],
                    "scope_warnings": [
                        _code(w, _ALLOWED_SCOPES)
                        for w in item.scope_warnings
                    ],
                    "stale_review_count": _num(item.stale_review_count),
                    "linked_url_count": _num(item.source_links),
                }
                for item in evidence.inspected
            ],
            "direct_dependency_candidates": [
                {
                    "source_a": _num(pair.source_a),
                    "source_b": _num(pair.source_b),
                    "signals": [
                        _code(reason, _ALLOWED_REASONS)
                        for reason in pair.signals
                    ],
                    "manual_decision": _code(
                        pair.manual_review, _ALLOWED_DECISIONS
                    ),
                    "manual_review_version": _num(pair.review_version),
                    "stale_review": bool(pair.stale_review),
                }
                for pair in a.relevant_pairs
            ],
        },
        "timeline": {
            "total_known_events": _num(t.total_events),
            "displayed_events": len(t.events),
            "omitted_events": _num(t.omitted),
            "partial": bool(t.partial),
            "events": [
                {
                    "at_utc": _utc(item.timestamp),
                    "kind": _code(item.kind, _ALLOWED_EVENTS),
                    "item_a": _num(item.item_a),
                    "item_b": _num(item.item_b),
                    "version": _num(item.version),
                    "detail": _code(item.detail, _ALLOWED_DETAILS),
                    "state": _code(item.current, _ALLOWED_STATES),
                }
                for item in t.events
            ],
        },
        "recommendations": [
            {"code": _code(step.code, _ALLOWED_ADVICE)}
            for step in dossier.recommendations
        ],
        "cautions": list(_CAUTIONS),
    }


def _canonical(data: dict) -> bytes:
    return json.dumps(
        data, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False
    ).encode("utf-8")


def snapshot_digest(dossier) -> str:
    """Stable across exports when the sanitized assessed data is identical."""
    return hashlib.sha256(_canonical(_data(dossier))).hexdigest()


def _render_json(data: dict, stamp: str, digest: str) -> str:
    return json.dumps({
        "captured_at_utc": stamp,
        "content_sha256": digest,
        **data,
    }, ensure_ascii=False, indent=2, allow_nan=False) + "\n"


def _render_markdown(data: dict, stamp: str, digest: str) -> str:
    a = data["assessment"]
    timeline = data["timeline"]
    lines = [
        "# Satou — Research Audit Snapshot",
        "",
        f"- Claim ID: **#{data['claim_id']}**",
        f"- Captured (UTC): **{stamp}**",
        "- Status: **unverified** (not a fact check)",
        f"- Content SHA-256: \`{digest}\`",
        "- SHA-256 compares snapshot content; it is not a signature.",
        "",
        "## Assessment",
        "",
        f"- Flags: {', '.join(a['flags']) or 'none'}",
        f"- Linked evidence: {a['linked_evidence_total']}; "
        f"inspected: {a['inspected_evidence_count']}",
        f"- Linked source URLs: {a['linked_source_urls_total']}; "
        f"inspected: {a['source_urls_inspected']}; "
        f"in cluster window: {a['source_urls_in_cluster_window']}",
        f"- Manual provenance: {a['provenance_current_count']} current, "
        f"{a['provenance_stale_count']} stale",
        f"- Historical pair reviews without current edge: "
        f"{a['historical_pair_reviews_without_current_edge']}",
        "",
        "## Evidence records",
        "",
        "| Evidence ID | Local review labels | Scope warnings | Stale reviews | URLs |",
        "|---|---|---|---:|---:|",
    ]
    for ev in a["evidence"]:
        lines.append(
            f"| #{ev['evidence_id']} | "
            f"{', '.join(ev['local_review_labels']) or 'none'} | "
            f"{', '.join(ev['scope_warnings']) or 'none'} | "
            f"{ev['stale_review_count']} | {ev['linked_url_count']} |"
        )
    lines += [
        "",
        "## Direct source-dependency candidates",
        "",
        "| Source IDs | Signals | Manual decision | Version | Stale review |",
        "|---|---|---|---:|---|",
    ]
    for p in a["direct_dependency_candidates"]:
        lines.append(
            f"| #{p['source_a']}/#{p['source_b']} | "
            f"{', '.join(p['signals']) or 'none'} | "
            f"{p['manual_decision']} | {p['manual_review_version']} | "
            f"{'yes' if p['stale_review'] else 'no'} |"
        )
    lines += [
        "",
        "## Local audit timeline",
        "",
        f"- Known events: {timeline['total_known_events']}; "
        f"displayed: {timeline['displayed_events']}; "
        f"omitted: {timeline['omitted_events']}",
        f"- Partial: {'yes' if timeline['partial'] else 'no'}",
        "",
        "| Time (UTC) | Event | IDs | Version | Diagnostic | State |",
        "|---|---|---|---:|---|---|",
    ]
    for event in timeline["events"]:
        ref = f"#{event['item_a']}"
        if event["item_b"]:
            ref += f"/#{event['item_b']}"
        lines.append(
            f"| {event['at_utc'] or 'unknown'} | {event['kind']} | "
            f"{ref} | {event['version']} | {event['detail']} | "
            f"{event['state']} |"
        )
    lines += ["", "## Recommended manual checks", ""]
    for step in data["recommendations"]:
        lines.append(f"- \`{step['code']}\` — suggestion only; not executed")
    lines += [
        "",
        "## Limitations",
        "",
    ]
    lines.extend(f"- \`{c}\`" for c in data["cautions"])
    return "\n".join(lines) + "\n"


def prepare_export(knowledge: KnowledgeStore, claim_id: int,
                   file_format: str, *, limit: int = 15,
                   captured_at: datetime | None = None) -> ExportPreview:
    """Read-only preview. Invalid/private claims reject before any file IO."""
    if type(claim_id) is not int or not 1 <= claim_id <= 999_999_999:
        raise ValueError("Claim ID out of range")
    if file_format not in FORMATS or type(file_format) is not str:
        raise ValueError("Format only json/md")
    if type(limit) is not int or not 1 <= limit <= MAX_TIMELINE_EVENTS:
        raise ValueError("Timeline limit out of range")
    dossier = make_dossier(knowledge, claim_id, limit=limit)
    data = _data(dossier)
    digest = hashlib.sha256(_canonical(data)).hexdigest()
    moment = captured_at or datetime.now(timezone.utc)
    if moment.tzinfo is None:
        raise ValueError("Capture time must be timezone-aware")
    stamp = moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    document = (_render_json(data, stamp, digest) if file_format == "json"
                else _render_markdown(data, stamp, digest))
    size = len(document.encode("utf-8"))
    if size > MAX_EXPORT_BYTES:
        raise ValueError("Audit export exceeds size bound")
    return ExportPreview(claim_id, file_format, limit, stamp,
                         digest, document, size)


def save_export(knowledge: KnowledgeStore, base_dir: Path,
                preview: ExportPreview, *, approved: bool) -> Path:
    """Exact consent + re-evaluation, then exclusive non-overwriting file IO.

    Directory creation is behind consent. Any failed write removes its
    partially created file. Symlinked export directory is rejected.
    """
    if type(preview) is not ExportPreview or approved is not True:
        raise ValueError("Explicit uppercase YA approval required")
    if preview.file_format not in FORMATS:
        raise ValueError("Invalid export format")
    if preview.byte_count != len(preview.document.encode("utf-8")):
        raise ValueError("Export preview changed")
    if preview.byte_count > MAX_EXPORT_BYTES:
        raise ValueError("Export size limit exceeded")
    # Re-check the claim privacy gate, evidence, provenance, review states
    # and timeline. No file write if observed sanitized snapshot has changed.
    current = make_dossier(knowledge, preview.claim_id,
                           limit=preview.timeline_limit)
    live_data = _data(current)
    digest = hashlib.sha256(_canonical(live_data)).hexdigest()
    if digest != preview.payload_sha256:
        raise ValueError("Local audit changed during confirmation")
    # Protect against a tampered/forged preview object: re-render the
    # entire allowlisted document from the current sanitized report.
    try:
        captured = datetime.strptime(
            preview.captured_at, "%Y-%m-%dT%H:%M:%SZ"
        ).replace(tzinfo=timezone.utc)
    except (TypeError, ValueError) as exc:
        raise ValueError("Invalid capture timestamp") from exc
    if captured.strftime("%Y-%m-%dT%H:%M:%SZ") != preview.captured_at:
        raise ValueError("Non-canonical capture timestamp")
    expected = (_render_json(live_data, preview.captured_at, digest)
                if preview.file_format == "json" else
                _render_markdown(live_data, preview.captured_at, digest))
    if expected != preview.document:
        raise ValueError("Export preview content mismatch")

    base = Path(base_dir)
    if base.is_symlink() or not base.is_dir():
        raise ValueError("Configured data directory is not safe")
    target_dir = base / "research_reports"
    if target_dir.is_symlink():
        raise ValueError("Symlinked report directory not allowed")
    target_dir.mkdir(mode=0o700, exist_ok=True)
    if target_dir.is_symlink() or not target_dir.is_dir():
        raise ValueError("Unsafe report directory")
    filename_base = (
        f"claim-{preview.claim_id:06d}-"
        + preview.captured_at.replace("-", "").replace(":", "")
        .replace("T", "T").replace("Z", "Z")
        + f"-{preview.payload_sha256[:12]}"
    )
    # A fixed report path under data_dir; no user-provided filename/path.
    for suffix in range(100):
        ending = "" if suffix == 0 else f"-{suffix:02d}"
        destination = target_dir / (
            filename_base + ending + "." + preview.file_format
        )
        try:
            fd = os.open(
                str(destination), os.O_CREAT | os.O_EXCL | os.O_WRONLY,
                0o600
            )
        except FileExistsError:
            continue
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as out:
                out.write(preview.document)
                out.flush()
                os.fsync(out.fileno())
            return destination
        except BaseException:
            destination.unlink(missing_ok=True)
            raise
    raise FileExistsError("Unique export filename unavailable")
