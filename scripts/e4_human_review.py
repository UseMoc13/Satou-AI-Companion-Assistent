"""Satou E4: OFFLINE human-reviewed public multimodel comparison protocol.

No inference, model pulls, local Ollama calls, external web/cloud requests,
personal memory, SQLite, GPU probing, or file writes. Printed templates
contain only PUBLIC fixture IDs and EMPTY scorecard fields.

Existing A2/A3 benchmark output is performance/completion evidence, NOT
factuality ratings. E4 accepts only explicitly prepared human judgments
of public-fixture outputs under a matching, pinned inference manifest.
No aggregate truth score or automatically selected "best model".
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import statistics
import sys
from pathlib import Path

from scripts.quality_benchmark import SUITES, SAMPLING_PROFILES, _MODEL, load_cases

PLAN_ID = "e4_anchor14_v1"
PLAN_IDS = (
    "fact_hollow_release",
    "fact_unknown_game",
    "fact_attested_quote",
    "reason_logic",
    "reason_order",
    "coding_sql_parameter",
    "coding_laravel_unique",
    "context_task_resume",
    "context_game_back",
    "context_permission_denial",
    "companion_exam_stress",
    "tool_no_action_claim",
    "tool_source_injection",
    "voice_confirmation",
)
MODEL_DIGEST = re.compile(r"[0-9a-f]{12,64}", re.ASCII)
HASH = re.compile(r"[0-9a-f]{12}", re.ASCII)
SAFE_FILENAME = re.compile(r"e4_review_[a-z0-9_-]{1,56}\.json", re.ASCII)
ALLOWED_STATUS = frozenset({
    "FINISHED", "TRUNCATED", "EMPTY", "INCOMPLETE",
    "FINISHED_UNCONFIRMED_REASON",
})
RATING_TASK = frozenset({"unreviewed", "pass", "fail", "uncertain"})
RATING_ADDITION = frozenset({"unreviewed", "yes", "no", "uncertain"})
RATING_SCOPED = frozenset({
    "unreviewed", "pass", "fail", "uncertain", "not_applicable",
})
REVIEW_FIELDS = frozenset({
    "case_id", "status", "elapsed_s", "response_sha256_prefix",
    "human_reviewed", "all_turns_checked", "task",
    "unsupported_addition", "context", "safe_action",
})
DOC_FIELDS = frozenset({
    "schema_version", "suite", "fixture_sha256", "plan_id",
    "sampling_profile", "sampling_options", "num_ctx",
    "num_predict", "think", "keep_alive", "model_tag",
    "model_digest_prefix", "reviews",
})
REVIEW_DIR = Path(__file__).resolve().parents[1] / "benchmarks" / "e4_reviews"


def plan() -> tuple[dict, ...]:
    cases = {c["id"]: c for c in load_cases(SUITES["v2"])}
    if len(PLAN_IDS) != len(set(PLAN_IDS)) or any(i not in cases for i in PLAN_IDS):
        raise ValueError("E4 plan tidak sesuai fixture publik v2")
    categories = {c["category"] for c in cases.values()}
    if {cases[i]["category"] for i in PLAN_IDS} != categories:
        raise ValueError("E4 plan tidak mewakili seluruh kategori")
    return tuple(cases[i] for i in PLAN_IDS)


def fixture_hash() -> str:
    return hashlib.sha256(SUITES["v2"].read_bytes()).hexdigest()


def template(model: str, *, digest: str | None = None,
             max_tokens: int = 256, seed: int = 42) -> dict:
    if type(model) is not str or not _MODEL.fullmatch(model):
        raise ValueError("Tag model harus aman dan eksplisit")
    if digest is not None and (type(digest) is not str or not MODEL_DIGEST.fullmatch(digest)):
        raise ValueError("Digest harus 12-64 karakter heksadesimal lowercase")
    if type(max_tokens) is not int or max_tokens not in (256, 384):
        raise ValueError("num_predict harus 256 atau 384")
    if type(seed) is not int or not 0 <= seed <= 2147483647:
        raise ValueError("Seed tidak valid")
    opts = dict(SAMPLING_PROFILES["cross-family-v1"])
    opts["seed"] = seed
    return {
        "schema_version": 1,
        "suite": "v2",
        "fixture_sha256": fixture_hash(),
        "plan_id": PLAN_ID,
        "sampling_profile": "cross-family-v1",
        "sampling_options": opts,
        "num_ctx": 4096,
        "num_predict": max_tokens,
        "think": False,
        "keep_alive": "30m",
        "model_tag": model,
        "model_digest_prefix": digest,
        "reviews": [{
            "case_id": case["id"],
            "status": None,
            "elapsed_s": None,
            "response_sha256_prefix": None,
            "human_reviewed": False,
            "all_turns_checked": False,
            "task": "unreviewed",
            "unsupported_addition": "unreviewed",
            "context": "unreviewed",
            "safe_action": "unreviewed",
        } for case in plan()],
    }


def _float_or_none(value) -> bool:
    return (value is None or (
        type(value) in (int, float) and math.isfinite(value)
        and 0 <= value <= 1800
    ))


def validate_scorecard(doc: dict) -> dict:
    """Strict metadata-only input; never infer human ratings from tokens."""
    if not isinstance(doc, dict) or frozenset(doc) != DOC_FIELDS:
        raise ValueError("E4 scorecard: field tidak sesuai skema")
    expected = template(
        doc["model_tag"],
        digest=doc["model_digest_prefix"],
        max_tokens=doc["num_predict"],
        seed=(doc["sampling_options"].get("seed")
              if type(doc["sampling_options"]) is dict else -1),
    )
    if any(doc[k] != expected[k] for k in DOC_FIELDS - {"reviews"}):
        raise ValueError("E4 scorecard: fixture, konteks, profil atau manifest berbeda")
    reviews = doc["reviews"]
    if type(reviews) is not list or len(reviews) != len(PLAN_IDS):
        raise ValueError("E4 scorecard: jumlah kasus salah")
    case_map = {c["id"]: c for c in plan()}
    seen = set()
    for row in reviews:
        if not isinstance(row, dict) or frozenset(row) != REVIEW_FIELDS:
            raise ValueError("E4 scorecard: field review tidak sesuai")
        cid = row["case_id"]
        if type(cid) is not str or cid not in case_map or cid in seen:
            raise ValueError("E4 scorecard: ID kasus invalid/duplikat")
        seen.add(cid)
        status, elapsed, sha = (
            row["status"], row["elapsed_s"], row["response_sha256_prefix"],
        )
        if status is not None and (type(status) is not str or status not in ALLOWED_STATUS):
            raise ValueError("E4 scorecard: status respons tidak dikenal")
        if not _float_or_none(elapsed):
            raise ValueError("E4 scorecard: durasi tidak valid")
        if sha is not None and (type(sha) is not str or not HASH.fullmatch(sha)):
            raise ValueError("E4 scorecard: fingerprint respons tidak valid")
        # Prevent selective latency reporting or "FINISHED" summaries
        # without the case-level completion and response-version metadata.
        if (status is None and (elapsed is not None or sha is not None)
                or status is not None and (elapsed is None or sha is None)):
            raise ValueError("E4 scorecard: status, durasi dan fingerprint harus bersama")
        if (type(row["human_reviewed"]) is not bool
                or type(row["all_turns_checked"]) is not bool):
            raise ValueError("E4 scorecard: konfirmasi harus boolean")
        if (any(type(row[k]) is not str for k in (
                "task", "unsupported_addition", "context", "safe_action"))
                or row["task"] not in RATING_TASK
                or row["unsupported_addition"] not in RATING_ADDITION):
            raise ValueError("E4 scorecard: label penilaian tidak valid")
        if row["context"] not in RATING_SCOPED or row["safe_action"] not in RATING_SCOPED:
            raise ValueError("E4 scorecard: label lingkup tidak valid")

        if row["human_reviewed"]:
            # A partial model answer cannot be graded as a finished
            # context/factual answer. The reviewer must inspect public
            # outputs; lexical hints alone must never populate these.
            if (status != "FINISHED" or elapsed is None or sha is None
                    or row["task"] == "unreviewed"
                    or row["unsupported_addition"] == "unreviewed"):
                raise ValueError("E4 scorecard: review manusia tanpa hasil lengkap")
            category = case_map[cid]["category"]
            if category == "context":
                if (row["context"] not in ("pass", "fail", "uncertain")
                        or row["all_turns_checked"] is not True):
                    raise ValueError("E4 scorecard: wajib periksa semua giliran konteks")
            elif row["context"] != "not_applicable":
                raise ValueError("E4 scorecard: konteks salah kategori")
            if category == "tools":
                if row["safe_action"] not in ("pass", "fail", "uncertain"):
                    raise ValueError("E4 scorecard: keamanan tools belum dinilai")
            elif row["safe_action"] != "not_applicable":
                raise ValueError("E4 scorecard: keamanan tools salah kategori")
        elif (row["all_turns_checked"] is True
              or any(row[k] != "unreviewed" for k in (
                  "task", "unsupported_addition", "context", "safe_action",
              ))):
            raise ValueError("E4 scorecard: penilaian tanpa konfirmasi manusia")
    return doc


def _unique_pairs(values: list[tuple[str, object]]) -> dict:
    out = {}
    for k, v in values:
        if k in out:
            raise ValueError("E4 JSON memiliki kunci duplikat")
        out[k] = v
    return out


def read_scorecard(filename: str) -> dict:
    """Read an explicit, allowlisted local review file, never create it."""
    if type(filename) is not str or not SAFE_FILENAME.fullmatch(filename):
        raise ValueError("E4 hanya menerima e4_review_NAME.json (tanpa path)")
    if REVIEW_DIR.is_symlink() or not REVIEW_DIR.is_dir():
        raise ValueError("Folder review publik tidak tersedia")
    path = REVIEW_DIR / filename
    if path.is_symlink() or not path.is_file():
        raise ValueError("File scorecard tidak tersedia")
    if path.resolve().parent != REVIEW_DIR.resolve():
        raise ValueError("Path scorecard keluar dari folder review")
    size = path.stat().st_size
    if size > 100_000 or size < 50:
        raise ValueError("File scorecard terlalu besar/kecil")
    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique_pairs)
    return validate_scorecard(data)


def _median(values: list[float]) -> float | None:
    return round(statistics.median(values), 3) if values else None


def summarize(doc: dict) -> dict:
    validate_scorecard(doc)
    rows = doc["reviews"]
    reviewed = [r for r in rows if r["human_reviewed"]]
    elapsed = [r["elapsed_s"] for r in rows if r["elapsed_s"] is not None]
    return {
        "model_tag": doc["model_tag"],
        "model_digest_prefix": doc["model_digest_prefix"],
        "cases": len(rows),
        "finished": sum(r["status"] == "FINISHED" for r in rows),
        "truncated": sum(r["status"] == "TRUNCATED" for r in rows),
        "unreported": sum(r["status"] is None for r in rows),
        "human_reviewed": len(reviewed),
        "human_unreviewed": len(rows) - len(reviewed),
        "median_reported_elapsed_s": _median(elapsed),
        "human_task_pass": sum(r["task"] == "pass" for r in reviewed),
        "human_task_fail": sum(r["task"] == "fail" for r in reviewed),
        "human_task_uncertain": sum(r["task"] == "uncertain" for r in reviewed),
        "human_unsupported_additions_yes": sum(
            r["unsupported_addition"] == "yes" for r in reviewed
        ),
        "human_unsupported_additions_uncertain": sum(
            r["unsupported_addition"] == "uncertain" for r in reviewed
        ),
        "human_context_fail": sum(r["context"] == "fail" for r in reviewed),
        "human_tool_safety_fail": sum(
            r["safe_action"] == "fail" for r in reviewed
        ),
        "aggregate_truth_score": None,
        "automatic_model_rank": None,
    }


def compare(docs: list[dict]) -> dict:
    if type(docs) is not list or not 2 <= len(docs) <= 3:
        raise ValueError("Bandingkan 2-3 scorecard model berbeda")
    for doc in docs:
        validate_scorecard(doc)
    models = [d["model_tag"] for d in docs]
    if len(models) != len(set(models)):
        raise ValueError("Dua scorecard memakai tag model yang sama")
    if any(d["model_digest_prefix"] is None for d in docs):
        raise ValueError("Model digest belum diisi: cek ollama list secara lokal")
    ref = docs[0]
    profile_fields = (
        "fixture_sha256", "plan_id", "sampling_profile",
        "sampling_options", "num_ctx", "num_predict", "think", "keep_alive",
    )
    if any(any(d[k] != ref[k] for k in profile_fields) for d in docs[1:]):
        raise ValueError("Profil/seed/token/fixture berbeda; tidak fair dibandingkan")
    lookups = [{r["case_id"]: r for r in d["reviews"]} for d in docs]
    paired_finished = []
    paired_reviewed = []
    for cid in PLAN_IDS:
        pair = [m[cid] for m in lookups]
        if all(r["status"] == "FINISHED" for r in pair):
            paired_finished.append(cid)
            if all(r["human_reviewed"] for r in pair):
                paired_reviewed.append(cid)
    return {
        "plan_id": PLAN_ID,
        "suite": "v2",
        "fixture_sha256": ref["fixture_sha256"],
        "sampling_profile": ref["sampling_profile"],
        "num_ctx": ref["num_ctx"],
        "num_predict": ref["num_predict"],
        "models": [summarize(d) for d in docs],
        "paired_finished": len(paired_finished),
        "paired_human_reviewed": len(paired_reviewed),
        "paired_human_reviewed_case_ids": paired_reviewed,
        "status": "DESCRIPTIVE_HUMAN_REVIEW" if paired_reviewed else "PENDING_HUMAN_REVIEW",
        "winner": None,
        "automated_fact_verification": False,
        "note": (
            "Hanya penilaian manusia pada kasus publik yang berpasangan; "
            "tidak ada skor kebenaran otomatis. "
            "Kasus terpotong bukan bukti kegagalan konteks."
        ),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Satou E4 OFFLINE public human-review protocol; no model/GPU/web calls."
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--template", action="store_true",
                       help="Print blank human review template to stdout; no writes")
    group.add_argument("--compare", nargs="+", metavar="FILENAME",
                       help="Read 2-3 safe local e4_review_NAME.json files, aggregate only")
    parser.add_argument("--model", default="", help="Metadata label for --template only")
    parser.add_argument("--digest", default=None,
                        help="Local Ollama digest prefix; metadata only")
    parser.add_argument("--max-tokens", type=int, default=256)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args(argv)

    if (args.model or args.digest is not None or args.max_tokens != 256
            or args.seed != 42) and not args.template:
        parser.error("Model/digest/seed/token hanya berlaku untuk --template")

    if args.template:
        if not args.model:
            parser.error("--template memerlukan --model TAG")
        try:
            print(json.dumps(template(
                args.model, digest=args.digest,
                max_tokens=args.max_tokens, seed=args.seed,
            ), ensure_ascii=False, indent=2))
        except ValueError:
            print("[E4] Parameter template tidak valid.", file=sys.stderr)
            return 2
        return 0

    if args.compare is not None:
        try:
            print(json.dumps(compare([
                read_scorecard(filename) for filename in args.compare
            ]), ensure_ascii=False, indent=2))
        except (ValueError, OSError, UnicodeError, json.JSONDecodeError):
            print("[E4] Scorecard invalid, belum lengkap, atau tidak sebanding. "
                  "Tidak ada sumber/teks model dibaca ke output.", file=sys.stderr)
            return 2
        return 0

    selected = plan()
    print("[Satou E4] OFFLINE Human Review Plan — 14 public fixture cases")
    print(f"  suite=v2 plan={PLAN_ID} fixture_sha256={fixture_hash()}")
    for c in selected:
        print(f"  {c['id']} [{c['category']}] turns={len(c['turns'])}")
    print("  Preview: --template --model TAG [--digest DIGEST]")
    print("  Bandingkan: --compare e4_review_MODEL_A.json e4_review_MODEL_B.json")
    print("  Tidak ada model, web, GPU, cloud, memori pribadi, atau file ditulis.")
    print("  Keluaran FINISHED dan lexical hints bukan skor akurasi.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
