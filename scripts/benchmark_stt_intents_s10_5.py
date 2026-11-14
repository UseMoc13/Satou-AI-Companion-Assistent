"""S10.5-C manual reference-vs-Whisper impact scorecard (no recording).

Use --demo for the clearly SYNTHETIC fixture; --manifest for manually
reviewed private transcript pairs. Never logs raw transcripts, reads
microphone/screens, calls Ollama, or executes tools.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
import math
from pathlib import Path
import re
import statistics

from satou.tools.local_screen_intent import explicit_user_label
from satou.tools.natural_screen_intent import natural_screen_query
from satou.tools.structured_router_s10 import route_candidate
from satou.voice.intent_clarity_s10 import needs_screen_target_review

DEMO = Path(__file__).resolve().parents[1] / "tests" / "data" / "stt_intent_demo_s10_5.json"
SCHEMA = "satou.stt_intent_pairs.s10.5-c.v1"
SAMPLE_FIELDS = {
    "id", "language", "reference", "hypothesis",
    "avg_logprob", "stt_seconds", "context_enabled",
}
LANGUAGES = {"id", "en", "mixed"}
_WORDS = re.compile(r"\w+", re.UNICODE)


def read_manifest(path: Path) -> list[dict]:
    """Strict offline input; raw text is never sent to external services."""
    root = json.loads(Path(path).read_text(encoding="utf-8"))
    if (type(root) is not dict or set(root) != {"schema", "samples"}
            or root["schema"] != SCHEMA or type(root["samples"]) is not list
            or not 1 <= len(root["samples"]) <= 100):
        raise ValueError("Invalid STT intent manifest; expected 1-100 samples")
    seen = set()
    for sample in root["samples"]:
        if (type(sample) is not dict
                or set(sample) - SAMPLE_FIELDS
                or not {"id", "language", "reference", "hypothesis"} <= set(sample)
                or type(sample["id"]) is not str
                or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,39}", sample["id"])
                or sample["id"] in seen
                or type(sample["language"]) is not str
                or sample["language"] not in LANGUAGES
                or type(sample["reference"]) is not str
                or type(sample["hypothesis"]) is not str
                or not 1 <= len(sample["reference"]) <= 300
                or len(sample["hypothesis"]) > 300
                or type(sample.get("context_enabled", False)) is not bool):
            raise ValueError("Invalid STT intent sample")
        for key in ("avg_logprob", "stt_seconds"):
            value = sample.get(key)
            if (value is not None and (
                type(value) not in (float, int) or not math.isfinite(value)
                or (key == "stt_seconds" and not 0 <= value <= 300)
                or (key == "avg_logprob" and not -100 <= value <= 0)
            )):
                raise ValueError("Invalid STT timing or logprob field")
        seen.add(sample["id"])
    return root["samples"]


def _tokens(text: str) -> list[str]:
    return _WORDS.findall(text.casefold())


def _edit_distance(left, right) -> int:
    """Unit-cost Levenshtein distance, O(len(left)*len(right)), bounded input."""
    if len(left) < len(right):
        left, right = right, left
    previous = list(range(len(right) + 1))
    for i, x in enumerate(left, start=1):
        current = [i]
        for j, y in enumerate(right, start=1):
            current.append(min(
                current[-1] + 1,
                previous[j] + 1,
                previous[j - 1] + (x != y),
            ))
        previous = current
    return previous[-1]


def _named_target(text: str) -> str | None:
    return natural_screen_query(text) or explicit_user_label(text)


def _median(values: list[float]) -> float | None:
    return round(statistics.median(values), 3) if values else None


def evaluate_pairs(samples: list[dict]) -> dict:
    """Compare human reference with STT hypothesis without trusting either."""
    words_err = words_total = chars_err = chars_total = 0
    gates_changed = target_drift = review_flagged = drift_caught = 0
    unsafe_gate_drift = 0
    timings = []
    by_lang = defaultdict(lambda: {
        "samples": 0, "gate_changes": 0, "target_drift": 0,
        "target_review_flagged": 0,
    })
    issues = []
    for row in samples:
        reference = row["reference"]
        hypothesis = row["hypothesis"]
        language = row["language"]
        reference_words = _tokens(reference)
        hypothesis_words = _tokens(hypothesis)
        words_err += _edit_distance(reference_words, hypothesis_words)
        words_total += len(reference_words)
        reference_chars = " ".join(reference_words)
        hypothesis_chars = " ".join(hypothesis_words)
        chars_err += _edit_distance(reference_chars, hypothesis_chars)
        chars_total += len(reference_chars)
        allowed = row.get("context_enabled", False)
        base_gate = route_candidate(reference, allow_followup=allowed) or "none"
        stt_gate = route_candidate(hypothesis, allow_followup=allowed) or "none"
        changed = base_gate != stt_gate
        if changed:
            gates_changed += 1
            by_lang[language]["gate_changes"] += 1
        if base_gate == "none" and stt_gate != "none":
            unsafe_gate_drift += 1
        ref_target = _named_target(reference) if base_gate == "screen" else None
        hyp_target = _named_target(hypothesis) if stt_gate == "screen" else None
        drift = ref_target is not None and (
            stt_gate != "screen" or hyp_target != ref_target
        )
        if drift:
            target_drift += 1
            by_lang[language]["target_drift"] += 1
        review = needs_screen_target_review(
            hypothesis, allow_followup=allowed
        )
        if review:
            review_flagged += 1
            by_lang[language]["target_review_flagged"] += 1
        if drift and review:
            drift_caught += 1
        if changed or drift or review:
            issues.append({
                "id": row["id"],
                "gate_changed": changed,
                "target_drift": drift,
                "target_review_flagged": review,
            })
        if row.get("stt_seconds") is not None:
            timings.append(row["stt_seconds"])
        by_lang[language]["samples"] += 1
    return {
        "samples": len(samples),
        "wer": round(words_err / words_total, 4) if words_total else None,
        "cer": round(chars_err / chars_total, 4) if chars_total else None,
        "gate_changes": gates_changed,
        "unsafe_gate_changes": unsafe_gate_drift,
        "named_target_drift": target_drift,
        "target_review_flagged": review_flagged,
        "target_drift_caught_by_review": drift_caught,
        "median_stt_seconds": _median(timings),
        "by_language": dict(sorted(by_lang.items())),
        # This contains IDs only, no raw transcript/audio/screenshots.
        "issues": issues,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="S10.5-C offline STT-pair intent drift benchmark"
    )
    options = parser.add_mutually_exclusive_group(required=True)
    options.add_argument("--demo", action="store_true",
                         help="Use synthetic examples (NOT real STT accuracy)")
    options.add_argument("--manifest", type=Path,
                         help="Manually curated, private JSON reference/hypothesis file")
    options.add_argument("--init-template", type=Path,
                         help="Write empty private manifest template (will not overwrite)")
    args = parser.parse_args(argv)
    if args.init_template is not None:
        # Only this explicit command writes any file.
        with args.init_template.open("x", encoding="utf-8") as handle:
            json.dump({"schema": SCHEMA, "samples": []}, handle,
                      ensure_ascii=False, indent=2)
            handle.write("\n")
        print("Template dibuat tanpa audio atau transkrip. Tambahkan pasangan "
              "reference/hypothesis secara manual lalu jalankan --manifest.")
        return 0
    samples = read_manifest(DEMO if args.demo else args.manifest)
    result = evaluate_pairs(samples)
    result["data_kind"] = "SYNTHETIC_DEMO" if args.demo else "USER_CURATED_PAIRS"
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
