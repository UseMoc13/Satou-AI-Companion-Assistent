"""Opt-in compact HUMAN review of existing Satou E4 public benchmark transcripts.

Reads only a user-supplied local log and an existing metadata-only scorecard.
Never calls Ollama, cloud, web, or automatically judges model accuracy.
Skips truncated, already-reviewed, incomplete, or fingerprint-mismatched cases.
"""
from __future__ import annotations

import argparse
import hashlib
import re
import sys
from pathlib import Path

from scripts import e4_human_review as e4
from scripts import e4_exact_capture as exact
from scripts.e4_manual_review import make_review
from scripts.e4_run_capture import save_if_unchanged


OUTPUT_PATTERN = re.compile(
    r"(?m)^--- (?P<case>[a-z][a-z0-9_]+) / turn (?P<turn>\d+)/(?P<total>\d+) "
    r"/ model response ---\r?\n(?P<answer>.*?)\r?\n---(?=\r?\n|$)",
    re.DOTALL,
)


def parse_transcript(raw: str) -> dict[str, list[tuple[int, int, str]]]:
    """Only recognize exact public benchmark response blocks."""
    answers: dict[str, list[tuple[int, int, str]]] = {}
    for match in OUTPUT_PATTERN.finditer(raw):
        answers.setdefault(match.group("case"), []).append((
            int(match.group("turn")),
            int(match.group("total")),
            match.group("answer").strip(),
        ))
    return answers


def verified_outputs(
    row: dict, case: dict, outputs: dict[str, list[tuple[int, int, str]]]
) -> list[tuple[int, int, str]] | None:
    """Require every turn in order, and SHA of final actual response."""
    if row["human_reviewed"] or row["status"] != "FINISHED":
        return None
    observed = outputs.get(row["case_id"], [])
    turns = len(case["turns"])
    if (len(observed) != turns
            or any(i != turn or count != turns
                   for i, (turn, count, _) in enumerate(observed, 1))):
        return None
    digest = hashlib.sha256(observed[-1][2].encode("utf-8")).hexdigest()[:12]
    return observed if digest == row["response_sha256_prefix"] else None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="E4c: human-only compact review from a local benchmark transcript"
    )
    parser.add_argument("--scorecard", required=True)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--log", type=Path, help="Legacy opt-in text transcript")
    source.add_argument("--captures", action="store_true",
                        help="E4d local exact JSON captures; never rerun a model")
    args = parser.parse_args(argv)

    try:
        doc = e4.read_scorecard(args.scorecard)
        cases = {case["id"]: case for case in e4.plan()}
        if args.captures:
            outputs = {}
            for row in doc["reviews"]:
                observed = exact.load_capture(doc, row, args.scorecard)
                if observed is not None:
                    outputs[row["case_id"]] = observed
        else:
            if (args.log.is_symlink() or not args.log.is_file()
                    or args.log.stat().st_size > 2_000_000):
                raise ValueError("Log tidak tersedia atau terlalu besar (maks. 2 MB)")
            raw = args.log.read_text(encoding="utf-8-sig")
            outputs = parse_transcript(raw)
            if not outputs:
                raise ValueError("Tidak ada blok respons benchmark dalam log")
    except (OSError, UnicodeError, ValueError) as exc:
        print(f"[E4c] Input tidak valid: {exc}", file=sys.stderr)
        return 2

    print("[E4c] Quick HUMAN Review (offline) — semua rating oleh manusia.")
    print("Baca respons asli. Input ringkas: YA pass no [pass] / SKIP / KELUAR")
    for row in doc["reviews"]:
        cid = row["case_id"]
        if row["human_reviewed"]:
            continue
        if row["status"] != "FINISHED":
            print(f"[SKIP] {cid}: {row['status']} (tidak boleh dinilai)")
            continue
        case = cases[cid]
        observed = verified_outputs(row, case, outputs)
        if observed is None:
            print(f"[SKIP] {cid}: respons/semua turn tidak tersedia atau SHA berbeda")
            continue

        print("\n" + "=" * 64)
        print(f"{cid} [{case['category']}] — SHA cocok")
        print(f"Rubric: {case['rubric']}")
        for (_, _, answer), prompt in zip(observed, case["turns"]):
            print(f"\nUSER: {prompt}\nMODEL:\n{answer}")

        extra_needed = case["category"] in ("context", "tools")
        while True:
            try:
                text = input("\nRating: YA <task> <unsupported> [context/safe], SKIP/KELUAR: ").strip()
            except (EOFError, KeyboardInterrupt):
                print("\nDihentikan; tidak ada review berikutnya disimpan.")
                return 0
            if text == "KELUAR":
                return 0
            if text == "SKIP":
                break
            parts = text.split()
            if (len(parts) != (4 if extra_needed else 3)
                    or parts[0] != "YA"):
                print("Input salah. Contoh: YA pass no atau YA pass yes pass.")
                continue
            _, task, addition, *extra = parts
            context = extra[0] if case["category"] == "context" else "not_applicable"
            safe_action = extra[0] if case["category"] == "tools" else "not_applicable"
            try:
                all_checked = False
                if case["category"] == "context":
                    if input("Sudah periksa SEMUA turn [YA]: ") != "YA":
                        print("Dibatalkan tanpa perubahan.")
                        break
                    all_checked = True
                path = e4.REVIEW_DIR / args.scorecard
                original = path.read_bytes()
                current = e4.read_scorecard(args.scorecard)
                updated = make_review(
                    current, cid, task=task, unsupported_addition=addition,
                    context=context, safe_action=safe_action,
                    all_turns_checked=all_checked,
                )
                print(f"Rating {cid}: task={task}, unsupported={addition}, "
                      f"context={context}, safe_action={safe_action}")
                if input("Simpan review ini [YA]: ") != "YA":
                    print("Tidak disimpan.")
                    break
                save_if_unchanged(args.scorecard, original, updated)
                print(f"[TERSIMPAN] {cid}")
                break
            except (ValueError, OSError, UnicodeError) as exc:
                print(f"[E4c] Review gagal/tidak disimpan: {exc}")
                break
            except (EOFError, KeyboardInterrupt):
                print("\nDibatalkan tanpa menyimpan.")
                return 0

    result = e4.summarize(e4.read_scorecard(args.scorecard))
    print(f"[E4c] reviewed={result['human_reviewed']}/{result['cases']}; "
          f"finished={result['finished']}; truncated={result['truncated']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
