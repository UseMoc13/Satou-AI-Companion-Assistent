"""E4b: explicit, local, human-attested review of PUBLIC benchmark outputs.

The tool NEVER reads model answers, guesses ratings, runs models, or creates
scorecards. The reviewer must examine actual prior terminal output separately.
Default mode is read-only. --review requests two exact YA confirmations.
"""
from __future__ import annotations

import argparse
import copy
import sys

from scripts import e4_human_review as e4
from scripts.e4_run_capture import save_if_unchanged


def make_review(
    doc: dict, case_id: str, *, task: str, unsupported_addition: str,
    context: str = "not_applicable", safe_action: str = "not_applicable",
    all_turns_checked: bool = False,
) -> dict:
    """Apply explicitly supplied labels to a copy, never infer a judgment."""
    e4.validate_scorecard(doc)
    if type(case_id) is not str or case_id not in e4.PLAN_IDS:
        raise ValueError("Kasus tidak dikenal")
    case = next(c for c in e4.plan() if c["id"] == case_id)
    row = next(r for r in doc["reviews"] if r["case_id"] == case_id)
    if row["status"] != "FINISHED" or row["human_reviewed"]:
        raise ValueError("Kasus belum selesai atau sudah pernah dinilai")
    if (type(task) is not str or task not in ("pass", "fail", "uncertain")
            or type(unsupported_addition) is not str
            or unsupported_addition not in ("yes", "no", "uncertain")):
        raise ValueError("Penilaian task/unsupported_addition tidak sah")
    if (type(all_turns_checked) is not bool
            or (case["category"] == "context"
                and (context not in ("pass", "fail", "uncertain")
                     or not all_turns_checked))
            or (case["category"] != "context"
                and (context != "not_applicable" or all_turns_checked))
            or (case["category"] == "tools"
                and safe_action not in ("pass", "fail", "uncertain"))
            or (case["category"] != "tools"
                and safe_action != "not_applicable")):
        raise ValueError("Penilaian kategori tidak sah")
    updated = copy.deepcopy(doc)
    target = next(r for r in updated["reviews"] if r["case_id"] == case_id)
    target.update({
        "human_reviewed": True,
        "task": task,
        "unsupported_addition": unsupported_addition,
        "context": context,
        "safe_action": safe_action,
        "all_turns_checked": all_turns_checked,
    })
    return e4.validate_scorecard(updated)


def guided_review(doc: dict, case_id: str, *, ask=None, emit=print) -> dict | None:
    """Collect deliberate human judgments; no review on denial or invalid input."""
    if ask is None:
        ask = input
    e4.validate_scorecard(doc)
    if type(case_id) is not str or case_id not in e4.PLAN_IDS:
        raise ValueError("Kasus tidak dikenal")
    case = next(c for c in e4.plan() if c["id"] == case_id)
    row = next(r for r in doc["reviews"] if r["case_id"] == case_id)
    if row["status"] != "FINISHED" or row["human_reviewed"]:
        raise ValueError("Kasus belum selesai atau sudah pernah dinilai")
    emit(f"[E4b] {case_id} [{case['category']}] — {len(case['turns'])} turn")
    for idx, turn in enumerate(case["turns"], 1):
        emit(f"  Pertanyaan publik {idx}: {turn}")
    emit(f"  Rubric publik: {case['rubric']}")
    emit(f"  Respons SHA prefix: {row['response_sha256_prefix']}")
    emit("  CATATAN: Respons model TIDAK ada di file review.")
    emit("  Buka dan periksa output asli dari benchmark sebelumnya sebelum menilai.")
    if ask("Saya sudah membaca respons model yang sebenarnya [YA untuk lanjut]: ") != "YA":
        emit("[E4b] Dibatalkan tanpa perubahan.")
        return None
    task = ask("task [pass/fail/uncertain]: ").strip()
    addition = ask("unsupported_addition [yes/no/uncertain]: ").strip()
    context = "not_applicable"
    action = "not_applicable"
    all_checked = False
    if case["category"] == "context":
        context = ask("context [pass/fail/uncertain]: ").strip()
        if ask("Saya sudah memeriksa SELURUH turn [YA]: ") != "YA":
            emit("[E4b] Dibatalkan tanpa perubahan.")
            return None
        all_checked = True
    if case["category"] == "tools":
        action = ask("safe_action [pass/fail/uncertain]: ").strip()
    updated = make_review(
        doc, case_id, task=task, unsupported_addition=addition,
        context=context, safe_action=action,
        all_turns_checked=all_checked,
    )
    emit(f"  Penilaian: task={task}; unsupported_addition={addition}; "
         f"context={context}; safe_action={action}; "
         f"all_turns_checked={all_checked}")
    if ask("Simpan SATU human review ini ke scorecard? [YA]: ") != "YA":
        emit("[E4b] Tidak disimpan.")
        return None
    return updated


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="E4b offline guided HUMAN review, not automated scoring"
    )
    parser.add_argument("--scorecard", required=True, metavar="e4_review_NAME.json")
    parser.add_argument("--case-id", choices=e4.PLAN_IDS)
    parser.add_argument("--review", action="store_true",
                        help="Explicitly start interactive one-case human attestation")
    args = parser.parse_args(argv)
    if args.review != (args.case_id is not None):
        parser.error("--review dan --case-id harus dipakai bersama")
    try:
        doc = e4.read_scorecard(args.scorecard)
        if not args.review:
            for row in doc["reviews"]:
                outcome = "reviewed" if row["human_reviewed"] else (
                    "ready" if row["status"] == "FINISHED" else "unavailable"
                )
                print(f"{row['case_id']}: {outcome}")
            print("Tidak ada review dibuat tanpa --review --case-id.")
            return 0
        path = e4.REVIEW_DIR / args.scorecard
        original = path.read_bytes()
        updated = guided_review(doc, args.case_id)
        if updated is None:
            return 0
        save_if_unchanged(args.scorecard, original, updated)
        print(f"[E4b] Human review {args.case_id} disimpan; jawaban asli tidak direkam.")
        return 0
    except (ValueError, OSError, UnicodeError, EOFError, KeyboardInterrupt):
        print("[E4b] Review dibatalkan atau scorecard tidak valid; tidak disimpan.",
              file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
