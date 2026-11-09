"""Opt-in localhost E4 case runner; persist only validated public benchmark metadata.

Human judgments are NEVER generated here. One public case per explicit --run,
with a separate --save opt-in for writing the existing scorecard. No model
pulls, cloud, personal memory, knowledge database, or implicit file creation.
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import sys
import tempfile

from scripts import e4_human_review as e4
from scripts.quality_benchmark import run_case


def capture_case(doc: dict, case_id: str, post, *, show_answers: bool = False,
                 emit=print) -> tuple[dict, dict]:
    """Run exactly one public case under the scorecard's pinned profile."""
    e4.validate_scorecard(doc)
    if not isinstance(case_id, str) or case_id not in e4.PLAN_IDS:
        raise ValueError("Kasus E4 tidak dikenal")
    if doc["model_digest_prefix"] is None:
        raise ValueError("Digest harus dipin secara eksplisit")
    row = next(r for r in doc["reviews"] if r["case_id"] == case_id)
    if row["status"] is not None:
        raise ValueError("Kasus sudah dicatat; tidak akan ditimpa")
    case = next(c for c in e4.plan() if c["id"] == case_id)
    result = run_case(
        case, doc["model_tag"], post,
        num_ctx=doc["num_ctx"], max_tokens=doc["num_predict"],
        sampling_options=copy.deepcopy(doc["sampling_options"]),
        show_answers=show_answers, emit=emit,
    )
    if (result.get("case_id") != case_id
            or result.get("status") not in e4.ALLOWED_STATUS):
        raise ValueError("Hasil benchmark tidak sesuai kasus E4")
    updated = copy.deepcopy(doc)
    target = next(r for r in updated["reviews"] if r["case_id"] == case_id)
    target["status"] = result["status"]
    target["elapsed_s"] = result["elapsed_s"]
    target["response_sha256_prefix"] = result["response_sha256_prefix"]
    # Leave every human-review field untouched (unreviewed).
    e4.validate_scorecard(updated)
    return updated, result


def save_if_unchanged(filename: str, original: bytes, updated: dict) -> None:
    """Replace only an existing allowlisted scorecard; never store answers."""
    e4.validate_scorecard(updated)
    if not e4.SAFE_FILENAME.fullmatch(filename):
        raise ValueError("Nama file scorecard tidak aman")
    path = e4.REVIEW_DIR / filename
    if path.is_symlink() or not path.is_file() or path.parent.is_symlink():
        raise ValueError("File scorecard tidak tersedia")
    if len(original) > 100_000 or path.read_bytes() != original:
        raise ValueError("Scorecard berubah sejak benchmark dimulai")
    payload = json.dumps(updated, ensure_ascii=False, indent=2).encode("utf-8")
    if len(payload) > 100_000:
        raise ValueError("Scorecard terlalu besar")
    fd, tempname = tempfile.mkstemp(prefix=".e4_case_", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        if path.is_symlink() or path.read_bytes() != original:
            raise ValueError("Scorecard berubah saat disimpan")
        os.replace(tempname, path)
    finally:
        if os.path.exists(tempname):
            os.unlink(tempname)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="E4: single public benchmark case to existing metadata-only scorecard"
    )
    parser.add_argument("--scorecard", required=True, metavar="e4_review_NAME.json")
    parser.add_argument("--case-id", choices=e4.PLAN_IDS)
    parser.add_argument("--run", action="store_true", help="Explicit localhost Ollama invocation")
    parser.add_argument("--save", action="store_true", help="Explicitly update scorecard metadata")
    parser.add_argument("--show-answers", action="store_true", help="Print PUBLIC model answers locally")
    args = parser.parse_args(argv)
    if (args.save or args.show_answers) and not args.run:
        parser.error("--save/--show-answers memerlukan --run")
    if args.run and not args.case_id:
        parser.error("--run memerlukan --case-id")
    try:
        doc = e4.read_scorecard(args.scorecard)
        if not args.run:
            for r in doc["reviews"]:
                print(f'{r["case_id"]}: {"pending" if r["status"] is None else r["status"]}')
            return 0
        path = e4.REVIEW_DIR / args.scorecard
        original = path.read_bytes()
        if len(original) > 100_000:
            raise ValueError("Scorecard terlalu besar")
        if e4.read_scorecard(args.scorecard) != doc:
            raise ValueError("Scorecard berubah")
        from satou.providers.ollama import Ollama, ProviderError
        try:
            local = Ollama("http://127.0.0.1:11434", timeout=120)
            updated, result = capture_case(
                doc, args.case_id, local._post, show_answers=args.show_answers
            )
        except (ProviderError, OSError, ValueError) as exc:
            raise ValueError("Inferensi Ollama lokal gagal") from exc
        if args.save:
            save_if_unchanged(args.scorecard, original, updated)
        print(json.dumps({
            "case_id": result["case_id"],
            "status": result["status"],
            "elapsed_s": result["elapsed_s"],
            "response_sha256_prefix": result["response_sha256_prefix"],
            "metadata_saved": args.save,
            "human_reviewed": False,
        }, ensure_ascii=False, sort_keys=True))
        return 0
    except (ValueError, OSError, UnicodeError, json.JSONDecodeError):
        print("[E4] File/hasil tidak valid atau gagal; scorecard tidak diperbarui.",
              file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
