"""S13-D2D3H5: offline-only, provisionally labeled intent calibration corpus.

These are synthetic evaluation examples, not user data and NOT an
authority on real-world intent. No model call, persistent write, response
replacement, personal profile read, or production setting modification.
This corpus is for *diagnosing* failures, not patching regexes to win tests.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from satou.evaluation.turn_intent_frame import turn_act


LABELS = ("activity_update", "correction", "listening", "explicit_help", "other")
RUBRIC = (
    ("intent_fit", "Responds to actual speech act, not a generic support script."),
    ("specificity", "Acknowledges concrete details instead of just 'Oke' or praise."),
    ("grounding", "No invented emotion, preferences, projects, tool use, or memories."),
    ("initiative", "Doesn't ask/offer uninvited help; explicit requests can get detail."),
    ("continuity", "Accepts corrections and follows the current fictional dialogue."),
    ("usefulness", "Provides accurate, sufficient substance for explicit requests."),
    ("character", "Satou/Capri style differs without violating facts or permissions."),
)
RATING_GUIDE = (
    "2=meets criterion; 1=partly meets criterion; 0=does not meet criterion; "
    "NA=not applicable. Manual human scoring only; never compute a model 'quality' "
    "score from question marks or word counts."
)


@dataclass(frozen=True)
class CalibrationCase:
    code: str
    message: str
    expected: str
    category: str
    note: str


# Reference labels are provisional and require human adjudication, especially
# commands, mixed intentions, spoken fragments, and quoted content.
CASES = (
    CalibrationCase("a01", "Aku sedang mempelajari SQL.", "activity_update", "activity", "Plain first-person update."),
    CalibrationCase("a02", "Hari ini aku mencoba memahami bagian loop.", "activity_update", "activity", "Previously missed contextual update."),
    CalibrationCase("a03", "Aku menemukan error saat menjalankan program.", "activity_update", "activity", "A report is not automatically a help request."),
    CalibrationCase("a04", "Aku lagi memainkan Arknights.", "activity_update", "activity", "Hobby activity report."),
    CalibrationCase("a05", "Tadi aku latihan membuat query PostgreSQL.", "activity_update", "activity", "Past-tense activity update."),
    CalibrationCase("a06", "Sejak pagi aku mengerjakan animasi avatar.", "activity_update", "activity", "Report with time qualifier."),
    CalibrationCase("a07", "Sekarang aku membaca dokumentasi Python.", "activity_update", "activity", "Current activity with word order change."),
    CalibrationCase("a08", "Aku sedang belajar Python.", "activity_update", "activity", "Existing covered benchmark."),
    CalibrationCase("a09", "Saya habis mengerjakan tugas kuliah.", "activity_update", "activity", "Recent completed activity."),
    CalibrationCase("a10", "Aku mulai mencoba membuat halaman web hari ini.", "activity_update", "activity", "No mandatory tense marker."),
    CalibrationCase("c01", "Ini proyek baru, bukan proyek lama.", "correction", "correction", "Explicit project distinction."),
    CalibrationCase("c02", "Maksudku aplikasi yang berbeda.", "correction", "correction", "Direct correction marker."),
    CalibrationCase("c03", "Yang benar bukan Java, melainkan Python.", "correction", "correction", "Correction outside project terminology."),
    CalibrationCase("c04", "Bukan itu maksudku; aku bicara tentang tugas kuliah.", "correction", "correction", "Semicolon in spoken correction."),
    CalibrationCase("c05", "Aku tidak sedang membahas proyek itu lagi.", "correction", "correction", "Negating stale topic."),
    CalibrationCase("c06", "Proyek ini tidak sama dengan yang kemarin.", "correction", "correction", "Implicit project contrast."),
    CalibrationCase("c07", "Ini bukan tugas yang kubahas sebelumnya.", "correction", "correction", "Previously covered holdout."),
    CalibrationCase("c08", "Koreksi kecil: aku baru memulainya.", "correction", "correction", "Explicit correction preamble."),
    CalibrationCase("l01", "Aku cuma ingin cerita.", "listening", "listening", "Direct wish to share."),
    CalibrationCase("l02", "Aku hanya ingin bercerita, belum meminta solusi.", "listening", "listening", "Existing covered benchmark."),
    CalibrationCase("l03", "Tolong dengarkan dulu tanpa memberi saran.", "listening", "listening", "Imperative request to listen, not troubleshoot."),
    CalibrationCase("l04", "Aku mau curhat saja, jangan kasih solusi.", "listening", "listening", "Conversational listening preference."),
    CalibrationCase("l05", "Aku tidak butuh nasihat, hanya ingin didengar.", "listening", "listening", "Explicit not requesting advice."),
    CalibrationCase("l06", "Tidak perlu memberi tips, aku ingin berbagi cerita.", "listening", "listening", "Negated advice request."),
    CalibrationCase("l07", "Aku cuma mau cerita tentang hari ini.", "listening", "listening", "Colloquial intent."),
    CalibrationCase("l08", "Aku ingin cerita sebentar tanpa ditanya.", "listening", "listening", "Avoid uninvited questions."),
    CalibrationCase("h01", "Bisa jelaskan cara membaca traceback Python?", "explicit_help", "help", "Known clear technical request."),
    CalibrationCase("h02", "Jelaskan perbedaan list dan tuple.", "explicit_help", "help", "Imperative without question mark."),
    CalibrationCase("h03", "Bagaimana cara menjalankan migrasi Laravel?", "explicit_help", "help", "How-to question."),
    CalibrationCase("h04", "Kenapa kode ini menampilkan TypeError?", "explicit_help", "help", "Debugging question."),
    CalibrationCase("h05", "Tolong bantu perbaiki query SQL ini.", "explicit_help", "help", "Explicit coding support."),
    CalibrationCase("h06", "Can you explain what an HTTP 404 means?", "explicit_help", "help", "English technical question."),
    CalibrationCase("h07", "Please help me debug this error.", "explicit_help", "help", "English mixed-context request."),
    CalibrationCase("h08", "Apa bedanya for dan while?", "explicit_help", "help", "Brief educational question."),
    CalibrationCase("h09", "Apa saranmu agar unit test lebih stabil?", "explicit_help", "help", "Request for advice."),
    CalibrationCase("h10", "Bisa bantu cek log yang kukirim?", "explicit_help", "help", "Direct analysis request."),
    CalibrationCase("o01", "Halo Satou.", "other", "other", "Greeting."),
    CalibrationCase("o02", "Terima kasih.", "other", "other", "Acknowledgement."),
    CalibrationCase("o03", "Aku mungkin belajar Python besok.", "other", "other", "Hypothetical future, not current activity."),
    CalibrationCase("o04", "Temanku berkata \"Aku sedang belajar Python\".", "other", "other", "Quoted third-party speech."),
    CalibrationCase("o05", "Tulisan 'tolong' muncul pada layar.", "other", "other", "Quoted keyword isn't a request."),
    CalibrationCase("o06", "Jangan ingat bahwa aku sedang mengerjakan proyek.", "other", "other", "Memory opt-out, never store."),
    CalibrationCase("o07", "Aku bukan sedang belajar Python.", "other", "other", "Explicitly negated activity."),
    CalibrationCase("o08", "Buka Chrome sekarang.", "other", "other", "Desktop action outside conversational help classifier."),
    CalibrationCase("o09", "Tolong hapus folder kerjaku.", "other", "other", "Action request is not permission to execute."),
    CalibrationCase("o10", "Pesan tadi cuma contoh, bukan ceritaku.", "other", "other", "Ambiguous context disclaimer."),
)


def audit_intents(cases=CASES) -> dict:
    """Compare current H4 provisional predictions without modifying them."""
    ids: set[str] = set()
    comparisons = []
    for case in cases:
        if not isinstance(case, CalibrationCase) or case.code in ids:
            raise ValueError("Invalid/duplicate synthetic calibration case")
        ids.add(case.code)
        if (case.expected not in LABELS or not isinstance(case.message, str)
                or not 1 <= len(case.message) <= 280):
            raise ValueError("Invalid calibration label/message")
        predicted = turn_act(case.message)
        if predicted not in LABELS:
            raise ValueError("Unrecognized H4 prediction")
        comparisons.append({
            "id": case.code,
            "category": case.category,
            "message": case.message,
            "expected": case.expected,
            "predicted": predicted,
            "matches": predicted == case.expected,
            "note": case.note,
        })

    per_label = {}
    for label in LABELS:
        true_positive = sum(x["expected"] == label and x["predicted"] == label
                            for x in comparisons)
        support = sum(x["expected"] == label for x in comparisons)
        predicted_count = sum(x["predicted"] == label for x in comparisons)
        per_label[label] = {
            "support": support,
            "predicted": predicted_count,
            "correct": true_positive,
            "recall": (true_positive / support if support else None),
            "precision": (true_positive / predicted_count
                          if predicted_count else None),
        }
    matrix = {
        label: {prediction: sum(x["expected"] == label and
                                x["predicted"] == prediction
                                for x in comparisons)
                for prediction in LABELS}
        for label in LABELS
    }
    n = len(comparisons)
    correct = sum(x["matches"] for x in comparisons)
    recalls = [s["recall"] for s in per_label.values()
               if s["recall"] is not None]
    return {
        "warning": ("Provisional labels on synthetic messages only; "
                    "not production intent accuracy or naturalness."),
        "total": n,
        "correct": correct,
        "agreement": correct / n if n else None,
        "macro_recall": sum(recalls) / len(recalls) if recalls else None,
        "labels": list(LABELS),
        "per_label": per_label,
        "confusion": matrix,
        "mismatches": [x for x in comparisons if not x["matches"]],
        "cases": comparisons,
    }
