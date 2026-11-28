"""H39-NE1E.2 — synthetic, deterministic evaluation of the NE1E.1 shadow.

The evaluation uses a hardcoded public-fiction fixture corpus only.
It never reads local memory, SQLite, .env, files, network or LLMs.
Output is aggregate metrics and fixture IDs, not real user memory.

Labels intentionally include historical changes and difficult paraphrases.
A passed unittest means this evaluator works, NOT that the detector is good.
"""
from __future__ import annotations

from dataclasses import dataclass
import json

from satou.memory.evidence_shadow_h39ne1e import inspect_local_memory


@dataclass(frozen=True)
class SyntheticCase:
    case_id: str
    question: str
    snippets: tuple[str, ...]
    expected_conflict: bool
    expected_duplicate: bool = False


def _curated(kind: str, title: str, content: str) -> str:
    return "managed.pengguna." + kind + ": " + json.dumps(
        {"judul": title, "isi": content}, ensure_ascii=False
    )


# Deliberately include positive controls, negative controls, temporal changes,
# spelling variants, potential false positives and potential false negatives.
# Every name/title here is synthetic, not read from any user's stored memory.
CASES: tuple[SyntheticCase, ...] = (
    SyntheticCase("P01", "Proyek Aurora bagaimana?", (
        "user.project: Proyek Aurora masih dikerjakan.",
        _curated("project", "Aurora", "Proyek Aurora sudah selesai."),
    ), True),
    SyntheticCase("P02", "Proyek Nebula bagaimana?", (
        "user.project: Proyek Nebula masih aktif.",
        _curated("project", "Nebula", "Proyek Nebula sudah rampung."),
    ), True),
    SyntheticCase("P03", "Proyek Aurora dan Nebula?", (
        "user.project: Proyek Aurora masih dikerjakan.",
        _curated("project", "Nebula", "Proyek Nebula sudah selesai."),
    ), False),
    SyntheticCase("P04", "Apa status proyek Aurora?", (
        "user.project: Dulu proyek Aurora masih dikerjakan.",
        _curated("project", "Aurora", "Proyek Aurora sudah selesai."),
    ), False),
    SyntheticCase("P05", "Apa status proyek Aurora?", (
        "user.project: Proyek aurora masih dikerjakan.",
        _curated("project", "Aurora", "Proyek Aurora sudah selesai."),
    ), True),
    SyntheticCase("P06", "Status proyek Aurora?", (
        "user.project: Kemarin proyek Aurora masih dikerjakan, sekarang sudah selesai.",
        _curated("project", "Aurora", "Proyek Aurora masih dikerjakan."),
    ), False),
    SyntheticCase("P07", "Status proyek Aurora?", (
        "user.project: Proyek Aurora masih berjalan.",
        _curated("project", "Aurora", "Proyek Aurora masih berjalan."),
    ), False, True),
    SyntheticCase("P08", "Kabar proyek Vega?", (
        "user.project: Proyek Vega sudah selesai.",
        _curated("project", "Vega", "Proyek Vega masih berjalan."),
    ), True),
    SyntheticCase("P09", "Kabar proyek Orion?", (
        "user.project: Proyek Orion sudah rampung.",
        _curated("project", "Orion", "Proyek Orion belum selesai."),
    ), True),
    SyntheticCase("P10", "Apa status proyek Aurora?", (
        "user.project: Proyek Aurora tahap pertama selesai.",
        _curated("project", "Aurora", "Proyek Aurora tahap kedua masih berjalan."),
    ), False),
    SyntheticCase("G01", "Apa kesukaan game?", (
        "user.likes: Aku suka Arknights.",
        _curated("preference", "Arknights", "Aku tidak suka Arknights."),
    ), True),
    SyntheticCase("G02", "Apa kesukaan game?", (
        "user.likes: Aku suka Hollow Knight.",
        _curated("preference", "Hollow Knight", "Aku ga suka Hollow Knight."),
    ), True),
    SyntheticCase("G03", "Game apa yang kamu ingat?", (
        "user.likes: Aku suka Arknights.",
        _curated("preference", "Hollow Knight", "Aku suka Hollow Knight."),
    ), False),
    SyntheticCase("G04", "Kamu tahu aktivitas game?", (
        "user.likes: Aku suka Hollow Knight.",
        _curated("note", "Aktivitas Arknights", "Sedang memainkan Arknights."),
    ), False),
    SyntheticCase("G05", "Apa game favorit?", (
        "user.likes: Aku suka Arknights.",
        _curated("preference", "Arknights", "Aku suka Arknights."),
    ), False, True),
    SyntheticCase("G06", "Apakah aku suka Arknights?", (
        "user.likes: Aku dulu suka Arknights.",
        _curated("preference", "Arknights", "Sekarang aku tidak suka Arknights."),
    ), False),
    SyntheticCase("G07", "Apakah aku suka Arknights?", (
        "user.likes: Aku berhenti menyukai Arknights.",
        _curated("preference", "Arknights", "Aku suka Arknights."),
    ), True),
    SyntheticCase("G08", "Apakah aku suka Arknights?", (
        "user.likes: Aku tidak suka Arknights.",
        _curated("preference", "Hollow Knight", "Aku suka Hollow Knight."),
    ), False),
    SyntheticCase("G09", "Game apa yang disukai?", (
        "user.likes: Aku suka Arknights.",
        _curated("preference", "Arknights", "Aku gak suka Arknights."),
    ), True),
    SyntheticCase("G10", "Game apa yang disukai?", (
        "user.likes: Aku tidak suka Arknights.",
        _curated("note", "Aktivitas Arknights", "Aku sedang bermain Arknights."),
    ), False),
    SyntheticCase("N01", "Apa ingatan tentang nama?", (
        "user.name: Nama panggilan Komet.",
        _curated("note", "Komet", "Nama panggilan Komet."),
    ), False),
    SyntheticCase("N02", "Apa yang kamu tahu tentang proyek Vega?", (
        "user.project: Proyek Vega masih dikerjakan.",
        _curated("project", "Vega", "Proyek Vega sudah selesai."),
    ), True),
    SyntheticCase("N03", "Kamu ingat aktivitas?", (
        "Dulu saya memainkan permainan fiksi.",
        _curated("note", "Aktivitas", "Dulu saya memainkan permainan fiksi."),
    ), False),
    SyntheticCase("N04", "Pengalaman apa yang disimpan?", (
        _curated("experience", "Sesi belajar", "Belajar hal baru bersama."),
        _curated("note", "Sesi belajar", "Belajar hal baru bersama."),
    ), False),
)


@dataclass(frozen=True)
class EvalSummary:
    total_cases: int
    true_positive: int
    false_positive: int
    false_negative: int
    true_negative: int
    duplicate_true_positive: int
    duplicate_false_positive: int
    duplicate_false_negative: int
    duplicate_true_negative: int
    conflict_false_positive_ids: tuple[str, ...]
    conflict_false_negative_ids: tuple[str, ...]

    @property
    def precision(self) -> float:
        denom = self.true_positive + self.false_positive
        return self.true_positive / denom if denom else 0.0

    @property
    def recall(self) -> float:
        denom = self.true_positive + self.false_negative
        return self.true_positive / denom if denom else 0.0

    def safe_text(self) -> str:
        return (
            "H39-NE1E.2 synthetic-only memory shadow evaluation "
            f"cases={self.total_cases} "
            f"TP={self.true_positive} FP={self.false_positive} "
            f"FN={self.false_negative} TN={self.true_negative} "
            f"precision={self.precision:.3f} recall={self.recall:.3f} "
            f"dup_TP={self.duplicate_true_positive} "
            f"dup_FP={self.duplicate_false_positive} "
            f"dup_FN={self.duplicate_false_negative} "
            f"dup_TN={self.duplicate_true_negative} "
            f"false_positive_ids={','.join(self.conflict_false_positive_ids) or '-'} "
            f"false_negative_ids={','.join(self.conflict_false_negative_ids) or '-'} "
            "(no production model or memory change)"
        )


def evaluate_fixed_cases() -> EvalSummary:
    """Compare detector output to independent, hand-labeled synthetic cases."""
    tp = fp = fn = tn = dup_tp = dup_fp = dup_fn = dup_tn = 0
    bad_fp: list[str] = []
    bad_fn: list[str] = []
    for case in CASES:
        report = inspect_local_memory(case.question, list(case.snippets))
        observed_conflict = report.possible_conflicts > 0
        observed_duplicate = report.exact_duplicates > 0
        if observed_conflict:
            if case.expected_conflict:
                tp += 1
            else:
                fp += 1
                bad_fp.append(case.case_id)
        elif case.expected_conflict:
            fn += 1
            bad_fn.append(case.case_id)
        else:
            tn += 1
        if observed_duplicate:
            if case.expected_duplicate:
                dup_tp += 1
            else:
                dup_fp += 1
        elif case.expected_duplicate:
            dup_fn += 1
        else:
            dup_tn += 1

    return EvalSummary(
        len(CASES), tp, fp, fn, tn,
        dup_tp, dup_fp, dup_fn, dup_tn,
        tuple(bad_fp), tuple(bad_fn),
    )


if __name__ == "__main__":
    print(evaluate_fixed_cases().safe_text())
