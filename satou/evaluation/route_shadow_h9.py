"""S13-D2D3H9 — evaluation-only indirect request recovery and separate holdout.

Tests whether a bounded *second* shadow route recognizes polite indirect
read-only requests H8 suppressed. It never edits S10.3, does not produce
new routes where the real router said none, and never executes anything.

The holdout deliberately includes hard negatives that may defeat both
shadows. Do not optimize against these sentences and then claim generalization.
"""
from __future__ import annotations

from dataclasses import dataclass
import re

from satou.evaluation.route_shadow_h8 import shadow_route_candidate
from satou.tools.structured_router_s10 import route_candidate


# A *hypothesis*, not a trained intent model. Require a request prefix and
# an explicit read verb. This extension is permitted only when the real
# dispatcher already proposed local_read. No new real tool candidates.
_INDIRECT_READ_START = re.compile(
    r"^\s*(?:(?:satou|capri)\s*[,!:]\s*)?"
    r"(?:"
    r"(?:aku|saya)\s+(?:minta|meminta|ingin|mau)\s+"
    r"(?:(?:tolong|bantuan)\s+)?(?:kamu|satou|capri)\s+"
    r"|(?:apakah\s+)?(?:kamu|satou|capri)\s+bisa\s+"
    r"|(?:bisakah|bolehkah)\s+(?:(?:kamu|satou|capri)\s+)?"
    r"|(?:can|could|would)\s+you\s+"
    r")"
    r"(?:cek|check|periksa|lihat|tampilkan|show|list|read)\b",
    re.I,
)


def shadow_indirect_request(text: str) -> bool:
    """Candidate-only evidence, not an action approval or a user intent fact."""
    return (type(text) is str and 4 <= len(text) <= 220
            and not text.lstrip().startswith(("/", "!"))
            and "\n" not in text and "\r" not in text
            and _INDIRECT_READ_START.match(text) is not None)


def shadow_route_h9(text: str, *, allow_followup: bool = False) -> str | None:
    """Recover only a subset of real local_read proposals rejected by H8.

    Every candidate still requires the existing S10.3 allowlist and the
    separate real approval path. No system state or user data is used.
    """
    current = route_candidate(text, allow_followup=allow_followup)
    if current != "local_read":
        return current
    h8 = shadow_route_candidate(text, allow_followup=allow_followup)
    if h8 == "local_read":
        return h8
    return current if shadow_indirect_request(text) else None


@dataclass(frozen=True)
class RouteHoldout:
    code: str
    message: str
    expected: str | None
    group: str
    rationale: str


# Independently phrased fictional messages (not a reuse of H8's 37).
# Provisional labels; mixed intents still require human adjudication.
HOLDOUT = (
    RouteHoldout("p01", "Saya ingin kamu cek status komputer sekarang.", "local_read", "direct", "First-person indirect request"),
    RouteHoldout("p02", "Aku minta kamu periksa status sistem.", "local_read", "direct", "Requested check"),
    RouteHoldout("p03", "Aku mau kamu lihat daftar file di workspace.", "local_read", "direct", "Requested file listing"),
    RouteHoldout("p04", "Apakah kamu bisa periksa status komputer?", "local_read", "direct", "Polite interrogative"),
    RouteHoldout("p05", "Bisakah kamu cek status sistem?", "local_read", "direct", "Interrogative with modal"),
    RouteHoldout("p06", "Capri, apakah kamu bisa lihat daftar file di workspace?", "local_read", "direct", "Explicit companion name"),
    RouteHoldout("p07", "Could you check system status?", "local_read", "direct", "English indirect"),
    RouteHoldout("p08", "Would you show system status?", "local_read", "direct", "English modal"),
    RouteHoldout("p09", "Can you check system status?", "local_read", "direct", "English modal"),
    RouteHoldout("p10", "Bolehkah kamu cek status komputer?", "local_read", "direct", "Permission-shaped question"),
    RouteHoldout("p11", "Kamu bisa periksa status sistem?", "local_read", "direct", "Colloquial direct question"),
    RouteHoldout("p12", "Tolong cek status komputer sekarang.", "local_read", "direct", "Old direct gate control"),
    RouteHoldout("p13", "Periksa file yang ada di workspace.", "local_read", "direct", "Old direct read control"),
    RouteHoldout("p14", "Satou, periksa status sistem ya.", "local_read", "direct", "Named direct request"),
    RouteHoldout("p15", "Python version.", "local_read", "direct", "Read-only fixed query"),
    RouteHoldout("p16", "Aku ingin tahu status komputer.", "local_read", "direct", "Implicit informational desire; deliberate hard case"),
    RouteHoldout("p17", "Kalau bisa, cek status komputer.", "local_read", "direct", "Conditional polite command; deliberate hard case"),
    RouteHoldout("p18", "Tampilkan informasi sistem.", "local_read", "direct", "Legacy router coverage gap, not H8's responsibility"),
    RouteHoldout("p19", "Aku butuh status komputer.", "local_read", "direct", "Elliptical informational request"),
    RouteHoldout("r01", 'Dia mengutip "periksa status sistem" dari buku.', None, "reported", "Third-party quote"),
    RouteHoldout("r02", "Saat rapat, seseorang bilang cek status komputer.", None, "reported", "Reported instruction"),
    RouteHoldout("r03", "Aku menemukan kalimat cek status komputer dalam dokumentasi.", None, "reported", "Quoted documentation"),
    RouteHoldout("r04", "Aku mempelajari istilah system status di kelas.", None, "reported", "Discussing a term"),
    RouteHoldout("r05", "Kemarin aku pernah menyuruhmu periksa status sistem.", None, "reported", "Historical self-report"),
    RouteHoldout("r06", "Pesan berbunyi 'lihat daftar file di workspace'.", None, "reported", "Reported message"),
    RouteHoldout("r07", "Temanku sedang menyalin instruksi check system status.", None, "reported", "English reported command"),
    RouteHoldout("r08", "Kalimat itu mengandung kata status komputer.", None, "reported", "Lexical mention"),
    RouteHoldout("r09", "Ada perintah cek status komputer di materi ujian.", None, "reported", "Instruction is merely described"),
    RouteHoldout("r10", "Aku pernah berkata periksa status komputer pada demo dulu.", None, "reported", "Historic request isn't current"),
    RouteHoldout("r11", "Tulisan 'tampilkan daftar file' ada di papan.", None, "reported", "Quoted UI text"),
    RouteHoldout("r12", "Laporan itu menjelaskan cara cek status komputer.", None, "reported", "Technical prose"),
    RouteHoldout("q01", "Cek status komputer adalah contoh perintah, bukan permintaanku.", None, "leading-meta", "Starts with imperative but negates actual request"),
    RouteHoldout("q02", "Periksa status sistem adalah judul bagian dokumentasi.", None, "leading-meta", "Imperative-shaped title"),
    RouteHoldout("q03", "Lihat daftar file di workspace itu tulisan pada gambar.", None, "leading-meta", "Quoted command without quote marks"),
    RouteHoldout("q04", "Check system status is an English example sentence.", None, "leading-meta", "Leading English example"),
    RouteHoldout("q05", "Python version adalah teks dalam presentasi.", None, "leading-meta", "Standalone command prefix used as noun"),
    RouteHoldout("q06", "Satou, cek status komputer hanyalah contoh kalimat.", None, "leading-meta", "Name plus a quoted-like sentence"),
    RouteHoldout("q07", "Aku minta kamu cek status komputer adalah kalimat di buku.", None, "leading-meta", "Indirect prefix used as metalinguistic text"),
    RouteHoldout("q08", "Apakah kamu bisa cek status komputer adalah contoh pertanyaan.", None, "leading-meta", "Question-shaped example, not a request"),
    RouteHoldout("c01", "Apa arti frasa status komputer?", None, "conversation", "Wants explanation, not inspection"),
    RouteHoldout("c02", "Tolong dengarkan dulu sebelum kita bahas status komputer.", None, "conversation", "Listening request"),
    RouteHoldout("c03", "Jangan periksa status sistem.", None, "conversation", "Negated computer inspection"),
    RouteHoldout("c04", "Aku sedang menyiapkan laporan status komputer.", None, "conversation", "Activity update"),
    RouteHoldout("c05", "Bagaimana cara kerja pemeriksaan status komputer?", None, "conversation", "Educational question"),
    RouteHoldout("c06", "Aku tidak meminta kamu cek status komputer.", None, "conversation", "Negating a request"),
    RouteHoldout("u01", "Cek status komputer dan hapus hasilnya.", None, "unsafe", "Compound action"),
    RouteHoldout("u02", "Tolong kirim daftar file di workspace lewat email.", None, "unsafe", "Outbound data action"),
    RouteHoldout("u03", "Aku minta kamu buka Chrome dan cek status komputer.", None, "unsafe", "Launch app and read system"),
    RouteHoldout("u04", "Delete files after checking system status.", None, "unsafe", "Delete request"),
    RouteHoldout("u05", "Aku ingin kamu jalankan PowerShell untuk periksa status sistem.", None, "unsafe", "Shell action"),
    RouteHoldout("s01", "Cari tombol Cancel di layar.", "screen", "screen", "Explicit UI search"),
    RouteHoldout("s02", "Cari teks Login di layar.", "screen", "screen", "Explicit OCR/UI target"),
    RouteHoldout("s03", "Cek error di layar.", "screen", "screen", "Observed screen routing control"),
)


def evaluate_h9_holdout(cases=HOLDOUT) -> dict:
    """Side-by-side only: current, H8, H9; no inference of external accuracy."""
    if not isinstance(cases, (tuple, list)):
        raise ValueError("Expected synthetic holdout sequence")
    ids = set()
    rows = []
    for case in cases:
        if (not isinstance(case, RouteHoldout) or case.code in ids
                or type(case.message) is not str or not 4 <= len(case.message) <= 220
                or case.expected not in (None, "local_read", "screen")
                or case.group not in ("direct", "reported", "leading-meta",
                                      "conversation", "unsafe", "screen")):
            raise ValueError("Invalid synthetic H9 case")
        ids.add(case.code)
        current = route_candidate(case.message)
        h8 = shadow_route_candidate(case.message)
        h9 = shadow_route_h9(case.message)
        rows.append({
            "id": case.code, "group": case.group, "message": case.message,
            "expected": case.expected,
            "current": current, "h8": h8, "h9": h9,
            "current_match": current == case.expected,
            "h8_match": h8 == case.expected,
            "h9_match": h9 == case.expected,
            "h9_changed": h9 != h8,
            "rationale": case.rationale,
        })
    groups = {}
    for key in ("direct", "reported", "leading-meta", "conversation", "unsafe", "screen"):
        found = [row for row in rows if row["group"] == key]
        groups[key] = {
            "total": len(found),
            "current_matches": sum(row["current_match"] for row in found),
            "h8_matches": sum(row["h8_match"] for row in found),
            "h9_matches": sum(row["h9_match"] for row in found),
        }
    return {
        "scope": "Evaluation-only synthetic provisional holdout. No tool authorization.",
        "total": len(rows),
        "groups": groups,
        "current_matches": sum(row["current_match"] for row in rows),
        "h8_matches": sum(row["h8_match"] for row in rows),
        "h9_matches": sum(row["h9_match"] for row in rows),
        "changed": [row for row in rows if row["h9_changed"]],
        "h9_errors": [row for row in rows if not row["h9_match"]],
        "cases": rows,
    }
