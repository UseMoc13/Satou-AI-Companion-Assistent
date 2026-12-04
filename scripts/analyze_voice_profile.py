"""S6e: offline aggregate voice profile timings without collecting transcripts.

Reads an existing Satou console log, prints metrics only. Never sends network
requests, writes an output file, or includes user/assistant message text.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from pathlib import Path
import re
import statistics


METRICS = (
    ("stt", re.compile(r"^\[Profile\] STT: (\d+(?:\.\d+)?)s\s*$")),
    ("first_token", re.compile(r"^\[Profile\] Ollama first token: (\d+(?:\.\d+)?)s")),
    ("first_audio", re.compile(r"^\[Profile\] Ollama-to-Piper first audio: (\d+(?:\.\d+)?)s")),
    ("llm_complete", re.compile(r"^\[Profile\] Ollama streaming complete: (\d+(?:\.\d+)?)s")),
    ("live_tts_elapsed", re.compile(r"^\[Profile\] Live TTS elapsed: (\d+(?:\.\d+)?)s")),
    ("live_response", re.compile(r"^\[Profile\] Live response \+ TTS: (\d+(?:\.\d+)?)s")),
    ("confirmation_playback", re.compile(r"^\[Profile\] Piper playback cumulative: (\d+(?:\.\d+)?)s")),
    ("confirmation_synth", re.compile(r"^\[Profile\] Piper synth cumulative: (\d+(?:\.\d+)?)s")),
    ("live_chunk_playback", re.compile(r"^\[Profile\] Live TTS chunk \d+: synth=\d+(?:\.\d+)?s, playback=(\d+(?:\.\d+)?)s")),
    ("live_chunk_synth", re.compile(r"^\[Profile\] Live TTS chunk \d+: synth=(\d+(?:\.\d+)?)s, playback=\d+(?:\.\d+)?s")),
    ("output_tokens", re.compile(r"^\[Profile\] Ollama streaming complete: .*?output=(\d+) tokens")),
)
WARNINGS = {
    "tk_thread_error": "Tcl_AsyncDelete:",
    "requests_dependency_warning": "RequestsDependencyWarning:",
    "llm_stream_length_error": "done_reason=length",
}


def analyze_lines(lines) -> dict:
    """Collect only pre-approved numerical timing metrics and warning counts."""
    timings: dict[str, list[float]] = defaultdict(list)
    counts = defaultdict(int)
    for raw_line in lines:
        line = raw_line.strip()
        for key, pattern in METRICS:
            match = pattern.search(line)
            if match:
                value = float(match.group(1))
                if 0 <= value <= 36000:
                    timings[key].append(value)
        for key, marker in WARNINGS.items():
            if marker in line:
                counts[key] += 1
        if line.startswith("Kamu (mic) >"):
            counts["utterances"] += 1
        if line.startswith("Kamu (confirmed) >"):
            counts["confirmed"] += 1
    return {"metrics": dict(timings), "counts": dict(counts)}


def summarize(values: list[float]) -> dict[str, float | int]:
    """Nearest-rank p90 to avoid interpolated precision on tiny samples."""
    if not values:
        raise ValueError("Cannot summarize empty values")
    ordered = sorted(values)
    from math import ceil
    return {
        "n": len(ordered),
        "median": round(statistics.median(ordered), 2),
        "p90": round(ordered[ceil(0.9 * len(ordered)) - 1], 2),
        "max": round(ordered[-1], 2),
    }


def format_report(result: dict) -> str:
    lines = [
        "Satou S6e Voice Latency Audit — offline metrics only",
        "Timing groups describe different events; do NOT sum them as total latency.",
        "No transcripts, answers, paths, or model prompts are included.",
    ]
    counts = result["counts"]
    lines.append(f"Transcribed utterances: {counts.get('utterances', 0)} | Confirmed: {counts.get('confirmed', 0)}")
    for key, _ in METRICS:
        values = result["metrics"].get(key, [])
        if values:
            stats = summarize(values)
            unit = "tokens" if key == "output_tokens" else "s"
            lines.append(
                f"{key}: n={stats['n']} median={stats['median']}{unit} "
                f"p90={stats['p90']}{unit} max={stats['max']}{unit}"
            )
    for key in WARNINGS:
        if counts.get(key, 0):
            lines.append(f"WARNING {key}: {counts[key]}")
    if not result["metrics"]:
        lines.append("No recognized [Profile] timing lines. Enable SATOU_PROFILE=true.")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path, help="Existing console log (UTF-8)")
    args = parser.parse_args(argv)
    if not args.input.is_file():
        parser.error("Input log file does not exist")
    with args.input.open("r", encoding="utf-8-sig", errors="replace") as stream:
        report = format_report(analyze_lines(stream))
    print(report)


if __name__ == "__main__":
    main()
