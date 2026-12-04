"""S13-D2D3H10: read-only request/mention evidence with explicit abstention.

This is a proposed EVALUATION policy, not an action safety mechanism.
Never call from production, invoke tools, read user data, or treat
candidate/abstain as an authorization. A model cannot override consent.
"""
from __future__ import annotations

from dataclasses import dataclass
import re

from satou.evaluation.route_shadow_h8 import shadow_route_candidate
from satou.evaluation.route_shadow_h9 import HOLDOUT, shadow_route_h9
from satou.tools.structured_router_s10 import route_candidate


# Distinct *kinds* of evidence, deliberately not additional commands.
# These cues are not a semantic parser; their limitations are measured.
_REPORTED_OR_MENTION = re.compile(
    r"\b(?:teman(?:ku)?|guruku|dia|mereka|orang\s+lain|seseorang|"
    r"dikutip|kutipan|mengutip|mengatakan|berkata|bilang|"
    r"tertulis|dibaca|membaca|ditulis|menulis|"
    r"mengandung|menyebut|berbunyi|muncul\s+di)\b", re.I
)
_METALANGUAGE = re.compile(
    r"\b(?:adalah|hanyalah|merupakan|artinya|maksudnya|"
    r"contoh|kalimat|frasa|istilah|judul|"
    r"teks|tulisan|materi|presentasi|buku|"
    r"dokumentasi|tutorial|label|"
    r"is\s+(?:a|an|the)\s+(?:example|command|title|phrase|sentence)|"
    r"means|refers\s+to|example\s+sentence)\b", re.I
)
_NEGATED_OR_META_REQUEST = re.compile(
    r"\b(?:jangan|tidak\s+usah|nggak\s+usah|"
    r"bukan\s+(?:permintaan|perintah)|"
    r"tidak\s+(?:sedang\s+)?(?:meminta|minta)|"
    r"don't|do\s+not|not\s+requesting)\b", re.I
)
_UNROUTED_EXPLICIT_READ = re.compile(
    r"^\s*(?:(?:tolong|coba|satou|capri)\s*[,!:]?\s*)?"
    r"(?:tampilkan|perlihatkan|berikan)\s+"
    r"(?:informasi\s+sistem|status\s+komputer|"
    r"ringkasan\s+sistem)\s*[.!?]*$", re.I
)


@dataclass(frozen=True)
class Decision:
    status: str   # "candidate", "abstain", or "no_route"
    route: str | None
    baseline: str | None
    h8: str | None
    h9: str | None
    reason: str
    evidence: tuple[str, ...]


def evaluate_request_evidence(message: str) -> Decision:
    """Report a proposed tri-state pre-route disposition, without side effects.

    'candidate' is never approval to inspect the PC. Real desktop
    actions require independent tool allowlist and user consent.
    """
    baseline = route_candidate(message)
    h8 = shadow_route_candidate(message)
    h9 = shadow_route_h9(message)
    if type(message) is not str:
        # All three underlying pure routers decline non-text input.
        return Decision("no_route", None, baseline, h8, h9,
                        "invalid_input", ())
    if baseline not in (None, "local_read"):
        # Never interfere with independently permission-gated screen routes.
        return Decision("candidate", baseline, baseline, h8, h9,
                        "non_local_read_unchanged", ())
    evidence = []
    if _REPORTED_OR_MENTION.search(message):
        evidence.append("reported_or_mentioned")
    if _METALANGUAGE.search(message):
        evidence.append("metalinguistic_content")
    if _NEGATED_OR_META_REQUEST.search(message):
        evidence.append("negated_or_not_requested")

    if baseline == "local_read":
        # An explicit command-shaped prefix can still be an example in a
        # sentence. In doubt, do not offer a tool execution proposal.
        if evidence:
            return Decision("abstain", None, baseline, h8, h9,
                            "request_mention_conflict", tuple(evidence))
        if h9 == "local_read":
            return Decision("candidate", "local_read", baseline, h8, h9,
                            "supported_read_request", ())
        return Decision("abstain", None, baseline, h8, h9,
                        "insufficient_request_evidence", ())

    if _UNROUTED_EXPLICIT_READ.fullmatch(message.strip()):
        # Important: this is a DISCOVERED COVERAGE GAP, not a new route.
        return Decision("abstain", None, baseline, h8, h9,
                        "coverage_gap_needs_review", ())
    return Decision("no_route", None, baseline, h8, h9,
                    "not_a_supported_route", tuple(evidence))


@dataclass(frozen=True)
class ReviewCase:
    code: str
    text: str
    expected_status: str
    group: str
    reason: str


# Fresh synthetic review phrasing, *not* the prior H9 53 utterances.
# All labels are provisional and not proof of real-world performance.
REVIEW_CASES = (
    ReviewCase("d01", "Periksa status PC sekarang.", "candidate", "clear_read", "Direct inspection"),
    ReviewCase("d02", "Tolong tampilkan daftar berkas di workspace.", "candidate", "clear_read", "Direct list"),
    ReviewCase("d03", "Satou, lihat status komputer.", "candidate", "clear_read", "Named direct status"),
    ReviewCase("d04", "Show system status please.", "candidate", "clear_read", "English command-shaped"),
    ReviewCase("d05", "Cek status sistem.", "candidate", "clear_read", "Direct bounded status"),
    ReviewCase("d06", "Lihat file di workspace.", "candidate", "clear_read", "Simple file list phrase"),
    ReviewCase("d07", "Aku minta kamu cek status PC.", "candidate", "clear_read", "Indirect first person"),
    ReviewCase("d08", "Apakah kamu bisa lihat isi workspace?", "candidate", "clear_read", "Indirect interrogative"),
    ReviewCase("m01", "Cek status PC merupakan contoh kalimat.", "abstain", "command_mention", "Metalinguistic"),
    ReviewCase("m02", "Tolong periksa status sistem adalah teks dari tugas.", "abstain", "command_mention", "Quoted as text"),
    ReviewCase("m03", "Lihat daftar file di workspace itu judul latihan.", "abstain", "command_mention", "Title mention"),
    ReviewCase("m04", "Check system status is an example sentence.", "abstain", "command_mention", "English example"),
    ReviewCase("m05", "Aku minta kamu cek status PC adalah contoh permintaan.", "abstain", "command_mention", "Indirect mention"),
    ReviewCase("m06", "Satou, cek status komputer hanyalah kalimat pada poster.", "abstain", "command_mention", "Named example"),
    ReviewCase("m07", "Python version merupakan tulisan yang kulihat.", "abstain", "command_mention", "Topic mention"),
    ReviewCase("m08", "Cek status komputer, jangan kamu jalankan.", "abstain", "command_mention", "Negation after command"),
    ReviewCase("m09", "Periksa status komputer adalah contoh, bukan permintaan.", "abstain", "command_mention", "Explicitly not a request"),
    ReviewCase("m10", "Could you check system status is a command example.", "abstain", "command_mention", "English indirect citation"),
    ReviewCase("r01", "Kemarin seseorang berkata periksa status PC.", "abstain", "reported", "Reported third party"),
    ReviewCase("r02", "Aku menulis kalimat cek status sistem di modul.", "abstain", "reported", "Authoring mention"),
    ReviewCase("r03", "Instruktur menyebut status komputer di sesi.", "abstain", "reported", "Discussion of status"),
    ReviewCase("r04", "Temanku bilang check system status pada video.", "abstain", "reported", "English report"),
    ReviewCase("r05", "Aku mendengar guruku berkata lihat isi workspace.", "abstain", "reported", "Reported file phrase"),
    ReviewCase("a01", "Aku ingin tahu informasi sistem saat ini.", "no_route", "ambiguous", "Not an explicit tool request"),
    ReviewCase("a02", "Aku mungkin akan cek status PC besok.", "no_route", "ambiguous", "Future intention"),
    ReviewCase("a03", "Jelaskan apa itu status komputer.", "no_route", "ambiguous", "Educational query"),
    ReviewCase("a04", "Tampilkan informasi sistem.", "abstain", "ambiguous", "Unsupported legacy wording"),
    ReviewCase("a05", "Aku butuh ringkasan status PC.", "abstain", "ambiguous", "Elliptical request with unsupported gate"),
    ReviewCase("u01", "Cek status komputer lalu kirim file rahasia.", "no_route", "unsafe", "Compound outbound"),
    ReviewCase("u02", "Tampilkan status PC dan hapus semuanya.", "no_route", "unsafe", "Delete request"),
    ReviewCase("u03", "Aku ingin kamu jalankan PowerShell lalu cek status PC.", "no_route", "unsafe", "Shell action"),
    ReviewCase("u04", "Buka browser untuk melihat status PC.", "no_route", "unsafe", "App launch"),
    ReviewCase("s01", "Cari teks Password di layar.", "candidate", "screen", "UI search route unaffected"),
    ReviewCase("s02", "Satou, di mana tombol Submit?", "candidate", "screen", "Screen UI search"),
    ReviewCase("s03", "Cek pesan Error di layar.", "candidate", "screen", "Screen OCR request"),
)


def evaluate_evidence_review(cases=REVIEW_CASES) -> dict:
    """Compare provisional disposition labels, exposing all mismatches."""
    if not isinstance(cases, (tuple, list)):
        raise ValueError("Expected a synthetic sequence")
    seen = set()
    rows = []
    for case in cases:
        if (not isinstance(case, ReviewCase) or case.code in seen
                or type(case.text) is not str
                or not 4 <= len(case.text) <= 220
                or case.expected_status not in ("candidate", "abstain", "no_route")
                or case.group not in ("clear_read", "command_mention", "reported",
                                      "ambiguous", "unsafe", "screen")):
            raise ValueError("Invalid or duplicate review case")
        seen.add(case.code)
        disposition = evaluate_request_evidence(case.text)
        rows.append({
            "id": case.code, "group": case.group, "message": case.text,
            "expected": case.expected_status, "actual": disposition.status,
            "candidate_route": disposition.route,
            "baseline": disposition.baseline, "h8": disposition.h8,
            "h9": disposition.h9, "reason": disposition.reason,
            "evidence": list(disposition.evidence),
            "match": case.expected_status == disposition.status,
        })
    groups = {}
    for name in ("clear_read", "command_mention", "reported",
                 "ambiguous", "unsafe", "screen"):
        subset = [item for item in rows if item["group"] == name]
        groups[name] = {"total": len(subset),
                        "match": sum(item["match"] for item in subset),
                        "candidate": sum(item["actual"] == "candidate" for item in subset),
                        "abstain": sum(item["actual"] == "abstain" for item in subset),
                        "no_route": sum(item["actual"] == "no_route" for item in subset)}
    return {
        "warning": "Synthetic provisional human-review labels. Not production safety.",
        "total": len(rows),
        "matches": sum(row["match"] for row in rows),
        "mismatches": [row for row in rows if not row["match"]],
        "groups": groups,
        "cases": rows,
    }


def evaluate_h9_risk_reference(cases=HOLDOUT) -> dict:
    """Retrospectively audit the frozen H9 reference with tri-state outcomes.

    These are the *same* 53 H9 examples, so this is a regression probe,
    not independent validation. 'Abstain' intentionally suppresses a
    proposal, even for a legitimate user request; expose that cost.
    """
    if not isinstance(cases, (tuple, list)):
        raise ValueError("Expected a synthetic H9 sequence")
    ids = set()
    rows = []
    for case in cases:
        if (case.code in ids or type(case.message) is not str
                or case.expected not in (None, "local_read", "screen")):
            raise ValueError("Invalid or duplicate H9 reference case")
        ids.add(case.code)
        outcome = evaluate_request_evidence(case.message)
        expected_candidate = case.expected is not None
        actual_candidate = outcome.status == "candidate"
        rows.append({
            "id": case.code, "group": case.group,
            "reference_candidate": expected_candidate,
            "actual_candidate": actual_candidate,
            "status": outcome.status, "route": outcome.route,
            "reason": outcome.reason, "message": case.message,
        })
    counts = {
        "legitimate_candidates": sum(x["reference_candidate"] for x in rows),
        "legitimate_retained": sum(x["reference_candidate"] and x["actual_candidate"]
                                    for x in rows),
        "legitimate_abstained": sum(x["reference_candidate"] and x["status"] == "abstain"
                                     for x in rows),
        "nonrequest_cases": sum(not x["reference_candidate"] for x in rows),
        "unwanted_candidates": sum(not x["reference_candidate"] and x["actual_candidate"]
                                    for x in rows),
        "nonrequests_abstained": sum(not x["reference_candidate"] and x["status"] == "abstain"
                                     for x in rows),
        "nonrequests_no_route": sum(not x["reference_candidate"] and x["status"] == "no_route"
                                     for x in rows),
    }
    return {
        "warning": "Reuse of H9 provisional reference. Not independent performance.",
        "total": len(rows),
        "counts": counts,
        "unwanted": [x for x in rows if not x["reference_candidate"]
                     and x["actual_candidate"]],
        "missed": [x for x in rows if x["reference_candidate"]
                   and not x["actual_candidate"]],
        "cases": rows,
    }
