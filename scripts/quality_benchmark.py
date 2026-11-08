"""Satou v5.17-A quality baseline — explicitly invoked local Ollama ONLY.

Default is an OFFLINE LIST, with no model/web/cloud calls or writes.
The fixed repository fixture contains PUBLIC synthetic prompts only.
No personal chat, profile, stored knowledge, API key or workspace file
is inspected. A model run needs BOTH --run and --model. Answers are
NEVER logged by default; --show-answers explicitly prints public-fixture
outputs on the local console.

Only token and phrase *hints* are computed. They are NOT correctness
scores. Benchmark comparisons require manual paired review on Windows.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import statistics
import sys
import time
from pathlib import Path
from typing import Callable

FIXTURE = Path(__file__).resolve().parents[1] / "benchmarks" / "quality_seed_v1.json"
SUITES = {
    "v1": FIXTURE,
    "v2": FIXTURE.with_name("quality_suite_v2.json"),
}
ALLOWED_CATEGORIES = frozenset({
    "facts", "reasoning", "coding", "context", "companion", "tools", "voice",
})
_MODEL = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_./:-]{0,95}$", re.ASCII)
MAX_CASES = 100
MAX_TURNS = 5
MAX_TEXT_CHARS = 500

# A3 opt-in, cross-family sampling profile. "native" retains exact A1/A2
# behavior so earlier 256-token baseline runs remain comparable to themselves.
# Ollama options are explicit only for the cross-family profile.
SAMPLING_PROFILES: dict[str, dict[str, float | int]] = {
    "native": {},
    "cross-family-v1": {
        "temperature": 0.2,
        "top_p": 0.9,
        "top_k": 20,
        "seed": 42,
    },
}


def load_cases(path: Path = FIXTURE) -> tuple[dict, ...]:
    """Bounded schema-checked public test cases. No code execution."""
    if not isinstance(path, Path) or not path.is_file() or path.stat().st_size > 120_000:
        raise ValueError("Fixture tidak tersedia atau terlalu besar")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("schema_version") != 1:
        raise ValueError("Versi fixture tidak sesuai")
    cases = data.get("cases")
    if not isinstance(cases, list) or not 1 <= len(cases) <= MAX_CASES:
        raise ValueError("Jumlah kasus tidak valid")
    seen: set[str] = set()
    for case in cases:
        if not isinstance(case, dict) or set(case) != {
            "id", "category", "turns", "rubric", "expected_terms",
            "forbidden_terms", "human_review_required",
        }:
            raise ValueError("Format kasus tidak valid")
        ident, category = case["id"], case["category"]
        if (not isinstance(ident, str) or not re.fullmatch(
            r"[a-z][a-z0-9_]{2,63}", ident, flags=re.ASCII
        ) or ident in seen or category not in ALLOWED_CATEGORIES):
            raise ValueError("Kategori atau ID kasus invalid/duplikat")
        seen.add(ident)
        if (not isinstance(case["turns"], list)
                or not 1 <= len(case["turns"]) <= MAX_TURNS
                or any(type(t) is not str or not t.strip()
                       or len(t) > MAX_TEXT_CHARS for t in case["turns"])):
            raise ValueError("Giliran percakapan tidak valid")
        if (type(case["rubric"]) is not str or not case["rubric"].strip()
                or len(case["rubric"]) > MAX_TEXT_CHARS
                or case["human_review_required"] is not True):
            raise ValueError("Rubrik harus memerlukan human review")
        for name in ("expected_terms", "forbidden_terms"):
            values = case[name]
            if (not isinstance(values, list) or len(values) > 8 or any(
                type(t) is not str or not 1 <= len(t) <= 64
                for t in values
            )):
                raise ValueError("Daftar petunjuk tidak valid")
    return tuple(cases)


def lexical_hints(answer: str, case: dict) -> dict:
    """Mechanical matching hints ONLY; never truth labels."""
    lowered = answer.casefold()
    expected = case["expected_terms"]
    forbidden = case["forbidden_terms"]
    return {
        "missing_expected_terms": [x for x in expected if x.casefold() not in lowered],
        "present_forbidden_terms": [x for x in forbidden if x.casefold() in lowered],
        "human_review_required": True,
    }


def run_case(
    case: dict, model: str, post: Callable[[str, dict], dict],
    *, num_ctx: int = 4096, max_tokens: int = 128,
    show_answers: bool = False,
    sampling_options: dict[str, float | int] | None = None,
    emit: Callable[[str], None] = print,
) -> dict:
    """Evaluate a single (possibly multi-turn) public fixture.

    The same model handles all turns for this first baseline.
    Cross-model handoff is a separate future benchmark, not faked here.
    """
    from satou.core.persona import system_prompt

    messages: list[dict[str, str]] = [
        {"role": "system", "content": system_prompt("Satou")}
    ]
    total_s = 0.0
    total_output_tokens = 0
    total_prompt_tokens = 0
    final_text = ""
    done_reasons: list[str] = []
    for utterance in case["turns"]:
        messages.append({"role": "user", "content": utterance})
        payload = {
            "model": model,
            "stream": False,
            "think": False,
            "options": {
                "num_ctx": num_ctx, "num_predict": max_tokens,
                **(sampling_options or {}),
            },
            "keep_alive": "30m",
            # Use a snapshot, not a mutable list reused across turns.
            # This also makes mock/test payloads accurate for each request.
            "messages": [dict(message) for message in messages],
        }
        started = time.perf_counter()
        response = post("/api/chat", payload)
        total_s += time.perf_counter() - started
        if not isinstance(response, dict):
            raise ValueError("Respons Ollama tidak berbentuk objek")
        message = response.get("message")
        if not isinstance(message, dict) or not isinstance(message.get("content"), str):
            raise ValueError("Konten respons Ollama tidak valid")
        final_text = message["content"].strip()
        reason = response.get("done_reason")
        done_reasons.append(reason if type(reason) is str else "unknown")
        total_output_tokens += max(0, int(response.get("eval_count") or 0))
        total_prompt_tokens += max(0, int(response.get("prompt_eval_count") or 0))
        if show_answers:
            # Show every turn for valid human review of context continuity.
            emit(
                f"\n--- {case['id']} / turn {len(done_reasons)}"
                f"/{len(case['turns'])} / model response ---\n"
                f"{final_text}\n---"
            )
        # A truncated answer must NOT become model context or a "pass".
        if not final_text or reason == "length":
            break
        messages.append({"role": "assistant", "content": final_text})
    completed = len(done_reasons) == len(case["turns"])
    truncated = "length" in done_reasons
    status = (
        "TRUNCATED" if truncated else
        "EMPTY" if not final_text else
        "INCOMPLETE" if not completed else
        "FINISHED" if all(r == "stop" for r in done_reasons) else
        "FINISHED_UNCONFIRMED_REASON"
    )
    return {
        "case_id": case["id"],
        "category": case["category"],
        "status": status,
        "turns_completed": len(done_reasons),
        "total_turns": len(case["turns"]),
        "elapsed_s": round(total_s, 3),
        "prompt_tokens": total_prompt_tokens,
        "generated_tokens": total_output_tokens,
        "done_reasons": done_reasons,
        "response_sha256_prefix": hashlib.sha256(final_text.encode("utf-8")).hexdigest()[:12],
        "hints": lexical_hints(final_text, case),
        "score": None,
        "score_note": "NO_AUTO_TRUTH_SCORE: human review required",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Satou public quality seed. Default OFFLINE. --run is local Ollama only."
    )
    parser.add_argument("--run", action="store_true",
                        help="Explicitly call LOCAL Ollama on fixed public fixtures")
    parser.add_argument("--model", default="",
                        help="Exact pre-installed Ollama model tag (required with --run)")
    parser.add_argument(
        "--suite", choices=sorted(SUITES), default="v1",
        help="Fixed public repository fixture (v1 preserves the 26-case baseline)",
    )
    parser.add_argument("--category", choices=sorted(ALLOWED_CATEGORIES))
    parser.add_argument(
        "--case-id", default=None,
        help="Exact fixture case ID for a single targeted run (cannot combine --category)",
    )
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--max-tokens", type=int, default=128)
    parser.add_argument("--num-ctx", type=int, default=4096)
    parser.add_argument(
        "--sampling-profile", choices=sorted(SAMPLING_PROFILES), default="native",
        help="native preserves historical runs; cross-family-v1 pins sampling",
    )
    parser.add_argument(
        "--seed", type=int, default=None,
        help="Optional cross-family-v1 seed override for repeated trials",
    )
    parser.add_argument("--show-answers", action="store_true",
                        help="Explicitly print generated answers to local console")
    args = parser.parse_args(argv)

    if args.limit < 1 or args.limit > MAX_CASES:
        parser.error("--limit harus 1-100")
    if args.max_tokens not in {128, 256, 384}:
        parser.error("--max-tokens harus 128, 256, atau 384")
    if args.num_ctx not in {2048, 4096, 8192}:
        parser.error("--num-ctx harus 2048, 4096, atau 8192")
    if args.seed is not None and not 0 <= args.seed <= 2_147_483_647:
        parser.error("--seed harus antara 0 dan 2147483647")
    if args.seed is not None and args.sampling_profile != "cross-family-v1":
        parser.error("--seed hanya boleh dipakai bersama cross-family-v1")
    if args.case_id is not None and not re.fullmatch(
        r"[a-z][a-z0-9_]{2,63}", args.case_id, flags=re.ASCII
    ):
        parser.error("--case-id harus berupa ID fixture valid")
    if args.case_id is not None and args.category:
        parser.error("--case-id tidak dapat digabungkan dengan --category")
    if args.show_answers and not args.run:
        parser.error("--show-answers memerlukan --run")
    if args.run and not _MODEL.fullmatch(args.model):
        parser.error("--run memerlukan --model dengan tag Ollama valid")
    if not args.run and args.model:
        parser.error("--model hanya dipakai bersama --run")

    cases = load_cases(SUITES[args.suite])
    fixture_sha256 = hashlib.sha256(SUITES[args.suite].read_bytes()).hexdigest()
    if args.case_id is not None:
        filtered = [c for c in cases if c["id"] == args.case_id]
        if not filtered:
            parser.error("--case-id tidak ditemukan dalam suite yang dipilih")
    else:
        filtered = [c for c in cases if not args.category or c["category"] == args.category]
    selected = filtered[:args.limit]
    print(f"[Satou Quality Seed] suite={args.suite} "
          f"fixtures={len(cases)} selected={len(selected)} "
          f"mode={'LOCAL_OLLAMA' if args.run else 'OFFLINE_LIST'}")
    if not args.run:
        for c in selected:
            print(f"  {c['id']} [{c['category']}] turns={len(c['turns'])} "
                  "human_review=required")
        print("Tidak ada model/web/cloud dipanggil. Gunakan --run --model TAG secara eksplisit.")
        return 0

    sampling_options = dict(SAMPLING_PROFILES[args.sampling_profile])
    if args.seed is not None:
        sampling_options["seed"] = args.seed

    # No fallback, key access, network provider, model download or file writes.
    from satou.providers.ollama import Ollama, ProviderError

    local = Ollama("http://127.0.0.1:11434", timeout=120)
    rows: list[dict] = []
    try:
        for case in selected:
            row = run_case(
                case, args.model, local._post, num_ctx=args.num_ctx,
                max_tokens=args.max_tokens,
                show_answers=args.show_answers,
                sampling_options=sampling_options,
            )
            rows.append(row)
            print(json.dumps(row, ensure_ascii=False, sort_keys=True))
    except (ProviderError, OSError, ValueError):
        # Never print raw model completions, arbitrary provider payloads or keys.
        print("[Satou Quality Seed] LOCAL_OLLAMA_ERROR: "
              "periksa Ollama localhost, tag model, dan kapasitas memori.",
              file=sys.stderr)
        return 2

    elapsed = [r["elapsed_s"] for r in rows]
    print(json.dumps({
        "model": args.model,
        "suite": args.suite,
        "fixture_sha256": fixture_sha256,
        "num_ctx": args.num_ctx,
        "num_predict": args.max_tokens,
        "sampling_profile": args.sampling_profile,
        "sampling_options": sampling_options,
        "think": False,
        "keep_alive": "30m",
        "sample_count": len(rows),
        "truncated": sum(r["status"] == "TRUNCATED" for r in rows),
        "not_confirmed_finished": sum(r["status"] != "FINISHED" for r in rows),
        "median_elapsed_s": round(statistics.median(elapsed), 3) if elapsed else None,
        "total_generated_tokens": sum(r["generated_tokens"] for r in rows),
        "score": None,
        "human_review_required": True,
        "important": "No accuracy is claimed from lexical hints.",
    }, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
