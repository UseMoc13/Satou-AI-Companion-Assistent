"""E4d: opt-in, EXACT scored-response capture for PUBLIC E4 Ollama fixtures.

Writes model responses only to a Git-ignored local capture file, separate
from E4 metadata-only scorecards. All execution and writes require explicit
--run --save --save-answers. Does not rate, verify truth, or change the router.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path

from scripts import e4_human_review as e4
from scripts.e4_run_capture import capture_case, save_if_unchanged

CAPTURE_DIR = Path(__file__).resolve().parents[1] / "benchmarks" / "e4_captures"
MAX_CAPTURE_BYTES = 120_000
ARTIFACT_FIELDS = frozenset({
    "schema_version", "scorecard", "plan_id", "fixture_sha256",
    "model_tag", "model_digest_prefix", "sampling_options",
    "num_ctx", "num_predict", "case_id", "status",
    "response_sha256_prefix", "turn_responses",
})


def capture_name(scorecard: str, case_id: str) -> str:
    """Derive a local filename; arbitrary paths are never accepted."""
    if (type(scorecard) is not str or not e4.SAFE_FILENAME.fullmatch(scorecard)
            or type(case_id) is not str or case_id not in e4.PLAN_IDS):
        raise ValueError("Nama scorecard atau case tidak aman")
    return f"{scorecard[:-5]}__{case_id}.json"


def capture_exact(doc: dict, case_id: str, post, *,
                  show_answers: bool = False, emit=print) -> tuple[dict, dict, dict]:
    """Capture the SAME stripped Ollama text used by run_case's SHA, not terminal text."""
    e4.validate_scorecard(doc)
    answers: list[str] = []

    def recording_post(endpoint: str, payload: dict) -> dict:
        response = post(endpoint, payload)
        if (isinstance(response, dict) and isinstance(response.get("message"), dict)
                and type(response["message"].get("content")) is str):
            answers.append(response["message"]["content"].strip())
        return response

    updated, result = capture_case(doc, case_id, recording_post,
                                   show_answers=show_answers, emit=emit)
    if (len(answers) != result["turns_completed"] or len(answers) > 3
            or not answers or
            hashlib.sha256(answers[-1].encode("utf-8")).hexdigest()[:12]
            != result["response_sha256_prefix"]):
        raise ValueError("Respons capture tidak konsisten dengan runner")
    artifact = {
        "schema_version": 1,
        "scorecard": None,  # added at the explicit save boundary
        "plan_id": doc["plan_id"],
        "fixture_sha256": doc["fixture_sha256"],
        "model_tag": doc["model_tag"],
        "model_digest_prefix": doc["model_digest_prefix"],
        "sampling_options": doc["sampling_options"],
        "num_ctx": doc["num_ctx"],
        "num_predict": doc["num_predict"],
        "case_id": case_id,
        "status": result["status"],
        "response_sha256_prefix": result["response_sha256_prefix"],
        "turn_responses": [{"turn": i, "answer": answer}
                           for i, answer in enumerate(answers, 1)],
    }
    return updated, result, artifact


def validate_artifact(artifact: dict, doc: dict, row: dict, scorecard: str) -> list[tuple[int, int, str]]:
    """Check all pinned manifest fields and final SHA. Never infer human ratings."""
    e4.validate_scorecard(doc)
    if type(artifact) is not dict or frozenset(artifact) != ARTIFACT_FIELDS:
        raise ValueError("Skema capture tidak valid")
    expected = {
        "schema_version": 1,
        "scorecard": scorecard,
        "plan_id": doc["plan_id"],
        "fixture_sha256": doc["fixture_sha256"],
        "model_tag": doc["model_tag"],
        "model_digest_prefix": doc["model_digest_prefix"],
        "sampling_options": doc["sampling_options"],
        "num_ctx": doc["num_ctx"],
        "num_predict": doc["num_predict"],
        "case_id": row["case_id"],
        "status": row["status"],
        "response_sha256_prefix": row["response_sha256_prefix"],
    }
    if any(artifact.get(k) != v for k, v in expected.items()):
        raise ValueError("Capture tidak sesuai manifest/scorecard")
    case = next(c for c in e4.plan() if c["id"] == row["case_id"])
    answers = artifact["turn_responses"]
    if (row["status"] != "FINISHED"
            or type(answers) is not list or len(answers) != len(case["turns"])
            or len(answers) > 3):
        raise ValueError("Capture tidak lengkap atau respons terpotong")
    out: list[tuple[int, int, str]] = []
    for i, answer in enumerate(answers, 1):
        if (type(answer) is not dict or frozenset(answer) != {"turn", "answer"}
                or type(answer["turn"]) is not int or answer["turn"] != i
                or type(answer["answer"]) is not str or not answer["answer"]
                or answer["answer"] != answer["answer"].strip()
                or len(answer["answer"]) > 30_000):
            raise ValueError("Turn capture tidak valid")
        out.append((i, len(answers), answer["answer"]))
    if hashlib.sha256(out[-1][2].encode("utf-8")).hexdigest()[:12] != row["response_sha256_prefix"]:
        raise ValueError("SHA capture berbeda dengan scorecard")
    return out


def _no_duplicate_keys(pairs: list[tuple[str, object]]) -> dict:
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("Duplicate key dalam capture")
        obj[key] = value
    return obj


def load_capture(doc: dict, row: dict, scorecard: str) -> list[tuple[int, int, str]] | None:
    """Read only the fixed E4 capture path; mismatch, missing or truncated => skip."""
    if row["status"] != "FINISHED" or row["human_reviewed"]:
        return None
    name = capture_name(scorecard, row["case_id"])
    path = CAPTURE_DIR / name
    try:
        if (CAPTURE_DIR.is_symlink() or path.is_symlink()
                or not path.is_file() or path.stat().st_size > MAX_CAPTURE_BYTES):
            return None
        data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_no_duplicate_keys)
        return validate_artifact(data, doc, row, scorecard)
    except (OSError, ValueError, UnicodeError, TypeError):
        return None


def _atomic_no_overwrite(path: Path, payload: bytes) -> None:
    """Write a complete file locally, never overwrite or follow a destination symlink."""
    if len(payload) > MAX_CAPTURE_BYTES:
        raise ValueError("Respons terlalu panjang untuk disimpan")
    if CAPTURE_DIR.is_symlink():
        raise ValueError("Folder capture tidak aman")
    CAPTURE_DIR.mkdir(parents=True, exist_ok=True)
    if CAPTURE_DIR.is_symlink() or path.exists() or path.is_symlink():
        raise ValueError("Capture sudah ada atau lokasi tidak aman")
    fd, temporary = tempfile.mkstemp(prefix=".e4_exact_", suffix=".tmp", dir=CAPTURE_DIR)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        # link() is atomic, fails if destination exists, and never replaces prior captures.
        os.link(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def save_pair(scorecard: str, original: bytes, updated: dict, artifact: dict) -> str:
    """Save exact public answers first, then E4 metadata. Roll back on stale scorecard."""
    name = capture_name(scorecard, artifact["case_id"])
    path = CAPTURE_DIR / name
    populated = dict(artifact, scorecard=scorecard)
    row = next(r for r in updated["reviews"] if r["case_id"] == artifact["case_id"])
    # For TRUNCATED records, record the evidence but never allow a human rating.
    if row["status"] == "FINISHED":
        validate_artifact(populated, updated, row, scorecard)
    elif row["status"] != artifact["status"]:
        raise ValueError("Status capture dan scorecard berbeda")
    payload = json.dumps(populated, ensure_ascii=False, indent=2).encode("utf-8")
    _atomic_no_overwrite(path, payload)
    try:
        save_if_unchanged(scorecard, original, updated)
    except Exception:
        path.unlink(missing_ok=True)
        raise
    return name


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="E4d: capture public Ollama responses exactly as scored, locally")
    parser.add_argument("--scorecard", required=True)
    parser.add_argument("--case-id", choices=e4.PLAN_IDS)
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--save", action="store_true")
    parser.add_argument("--save-answers", action="store_true",
                        help="Explicitly persist PUBLIC model answers locally")
    parser.add_argument("--show-answers", action="store_true")
    args = parser.parse_args(argv)
    if any((args.run, args.save, args.save_answers, args.show_answers)):
        if not (args.run and args.save and args.save_answers and args.case_id):
            parser.error("Capture perlu --run --save --save-answers --case-id")
    try:
        doc = e4.read_scorecard(args.scorecard)
        if not args.run:
            for row in doc["reviews"]:
                print(f'{row["case_id"]}: {row["status"] or "pending"}')
            return 0
        name = capture_name(args.scorecard, args.case_id)
        if (CAPTURE_DIR.is_symlink() or (CAPTURE_DIR / name).exists()
                or (CAPTURE_DIR / name).is_symlink()):
            raise ValueError("Capture sudah ada/tidak aman")
        original = (e4.REVIEW_DIR / args.scorecard).read_bytes()
        if len(original) > 100_000:
            raise ValueError("Scorecard terlalu besar")
        if e4.read_scorecard(args.scorecard) != doc:
            raise ValueError("Scorecard berubah")
        # Reject previously completed cases BEFORE any local model call.
        row = next(r for r in doc["reviews"] if r["case_id"] == args.case_id)
        if row["status"] is not None:
            raise ValueError("Kasus telah dicatat; tidak akan dijalankan ulang")
        from satou.providers.ollama import Ollama, ProviderError
        try:
            local = Ollama("http://127.0.0.1:11434", timeout=120)
            updated, result, artifact = capture_exact(
                doc, args.case_id, local._post, show_answers=args.show_answers
            )
        except (ProviderError, OSError, ValueError) as exc:
            raise ValueError("Inferensi lokal gagal") from exc
        name = save_pair(args.scorecard, original, updated, artifact)
        print(json.dumps({
            "case_id": args.case_id,
            "status": result["status"],
            "response_sha256_prefix": result["response_sha256_prefix"],
            "metadata_saved": True,
            "exact_capture_saved": True,
            "capture_file": name,
            "human_reviewed": False,
        }, ensure_ascii=False, sort_keys=True))
        return 0
    except (ValueError, OSError, UnicodeError, TypeError):
        print("[E4d] Gagal/ditolak; tidak ada penilaian manusia otomatis.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
