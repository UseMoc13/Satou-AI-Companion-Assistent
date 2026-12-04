"""H39-NE1E.3 — independent synthetic challenge & version comparison.

No live user data, IO, database queries, network, LLM calls, or migrations.
The original NE1E.2 24-case evaluator remains frozen as a baseline.
New holdouts are manually labeled, not estimates from model output.
"""
from __future__ import annotations

from satou.memory.evidence_eval_h39ne1e import (
    CASES, EvalSummary, SyntheticCase, _curated, evaluate_fixed_cases,
)
from satou.memory.evidence_shadow_v2_h39ne1e import inspect_local_memory_v2


HOLDOUT_CASES: tuple[SyntheticCase, ...] = (
    SyntheticCase("H01", "Status Arcturus?", (
        "user.project: Proyek Arcturus masih berjalan.",
        _curated("project", "Arcturus", "Proyek Arcturus sudah selesai."),
    ), True),
    SyntheticCase("H02", "Proyek arcturus?", (
        "user.project: proyek arcturus masih berjalan.",
        _curated("project", "Arcturus", "Proyek Arcturus sudah selesai."),
    ), True),
    SyntheticCase("H03", "Apa status Arcturus?", (
        "user.project: Dulu proyek Arcturus masih berjalan.",
        _curated("project", "Arcturus", "Sekarang Proyek Arcturus sudah selesai."),
    ), False),
    SyntheticCase("H04", "Arcturus sudah?", (
        "user.project: Proyek Arcturus masih berjalan, sekarang sudah selesai.",
        _curated("project", "Arcturus", "Proyek Arcturus masih berjalan."),
    ), False),
    SyntheticCase("H05", "Proyek Arcturus tahap apa?", (
        "user.project: Proyek Arcturus tahap satu sudah selesai.",
        _curated("project", "Arcturus", "Proyek Arcturus tahap dua masih berjalan."),
    ), False),
    SyntheticCase("H06", "Orion East dan Orion West?", (
        "user.project: Proyek Orion East masih aktif.",
        _curated("project", "Orion West", "Proyek Orion West sudah selesai."),
    ), False),
    SyntheticCase("H07", "Apa kesukaan game?", (
        "user.likes: Aku suka Hollow Knight.",
        _curated("preference", "Hollow World", "Aku tidak suka Hollow World."),
    ), False),
    SyntheticCase("H08", "Hollow Knight disukai?", (
        "user.likes: Aku suka Hollow Knight.",
        _curated("preference", "Hollow Knight", "Aku gak suka Hollow Knight."),
    ), True),
    SyntheticCase("H09", "Arknights disukai?", (
        "user.likes: Dulu aku suka Arknights.",
        _curated("preference", "Arknights", "Sekarang aku gak suka Arknights."),
    ), False),
    SyntheticCase("H10", "Arknights disukai?", (
        "user.likes: Aku berhenti menyukai Arknights.",
        _curated("preference", "Arknights", "Aku suka Arknights."),
    ), True),
    SyntheticCase("H11", "Arknights disukai?", (
        "user.likes: Aku tidak lagi suka Arknights.",
        _curated("preference", "Arknights", "Aku suka Arknights."),
    ), True),
    SyntheticCase("H12", "Arknights sedang dimainkan?", (
        "user.likes: Aku suka Arknights.",
        _curated("note", "Aktivitas Arknights", "Sekarang bermain Arknights."),
    ), False),
    SyntheticCase("H13", "Status proyek?", (
        "user.project: Proyek Arcturus masih aktif.",
        _curated("project", "Nebula", "Proyek Nebula sudah rampung."),
    ), False),
    SyntheticCase("H14", "Hollow Knight?", (
        "user.likes: Aku suka Hollow Knight.",
        _curated("preference", "Hollow Knight", "Aku suka Hollow Knight."),
    ), False, True),
    SyntheticCase("H15", "Arcturus sudah selesai?", (
        "user.project: Proyek Arcturus belum rampung.",
        _curated("project", "Arcturus", "Proyek Arcturus sudah selesai."),
    ), True),
    SyntheticCase("H16", "Arcturus bagaimana?", (
        "user.project: Proyek Arcturus masih aktif.",
        _curated("project", "Arcturus", "Proyek Arcturus belum selesai."),
    ), False),
    SyntheticCase("H17", "Arknights disukai?", (
        "user.likes: Aku tidak suka Arknights.",
        _curated("preference", "Arknights", "Aku menyukai Arknights."),
    ), True),
    SyntheticCase("H18", "Arknights dulu bagaimana?", (
        "user.likes: Aku tidak suka Arknights.",
        _curated("preference", "Arknights", "Aku pernah suka Arknights."),
    ), False),
)


def _score(cases: tuple[SyntheticCase, ...]) -> EvalSummary:
    tp = fp = fn = tn = dup_tp = dup_fp = dup_fn = dup_tn = 0
    error_fp: list[str] = []
    error_fn: list[str] = []
    for case in cases:
        report = inspect_local_memory_v2(case.question, list(case.snippets))
        predicted = report.possible_conflicts > 0
        duplicate = report.exact_duplicates > 0
        if predicted and case.expected_conflict:
            tp += 1
        elif predicted:
            fp += 1
            error_fp.append(case.case_id)
        elif case.expected_conflict:
            fn += 1
            error_fn.append(case.case_id)
        else:
            tn += 1
        if duplicate and case.expected_duplicate:
            dup_tp += 1
        elif duplicate:
            dup_fp += 1
        elif case.expected_duplicate:
            dup_fn += 1
        else:
            dup_tn += 1
    return EvalSummary(
        len(cases), tp, fp, fn, tn, dup_tp, dup_fp, dup_fn, dup_tn,
        tuple(error_fp), tuple(error_fn),
    )


def evaluate_v2_fixed() -> EvalSummary:
    return _score(CASES)


def evaluate_v2_holdouts() -> EvalSummary:
    return _score(HOLDOUT_CASES)


def safe_comparison_report() -> str:
    """Only fixed labels, aggregate counts and fixture IDs; no freeform text."""
    sections = [
        ("v1_fixed", evaluate_fixed_cases()),
        ("v2_fixed", evaluate_v2_fixed()),
        ("v2_holdout", evaluate_v2_holdouts()),
    ]
    lines = []
    for name, item in sections:
        lines.append(
            f"H39-NE1E.3 synthetic {name} cases={item.total_cases} "
            f"TP={item.true_positive} FP={item.false_positive} "
            f"FN={item.false_negative} TN={item.true_negative} "
            f"precision={item.precision:.3f} recall={item.recall:.3f} "
            f"dupTP={item.duplicate_true_positive} dupFP={item.duplicate_false_positive} "
            f"dupFN={item.duplicate_false_negative} dupTN={item.duplicate_true_negative} "
            f"fp_ids={','.join(item.conflict_false_positive_ids) or '-'} "
            f"fn_ids={','.join(item.conflict_false_negative_ids) or '-'}"
        )
    return "\n".join(lines) + "\nNo production retrieval, replies, data, permissions or cloud behavior changed."


if __name__ == "__main__":
    print(safe_comparison_report())
