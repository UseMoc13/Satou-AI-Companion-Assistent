"""C5.2 — local-only Supertonic timing benchmark, never conversation text.

Reads an explicitly chosen local *console log* (potentially private) but
recognizes only a small allowlist of numeric [Profile] fields. Does not
reproduce, persist, transmit or model-process raw log lines. Default output
is a numeric-only report to stdout. A JSON report may be redirected by the
owner for comparison; no file is created by this program.
"""
from __future__ import annotations

import argparse
import codecs
import json
import math
from pathlib import Path
import re
import sys
from typing import Iterable

_SCHEMA = "capri_voice_latency_c5_2_v1"
_MAX_INPUT_BYTES = 20 * 1024 * 1024
_MAX_LINES = 200_000
_MAX_TURNS = 500
_MAX_METRIC_MS = 3_600_000.0

_PREFIX = "[Profile] "
_FIRST = re.compile(r"Supertonic first phrase ready: ([0-9]{1,7})ms; chars=([0-9]{1,7})")
_SYNTH = re.compile(r"Supertonic first synthesis: ([0-9]{1,7})ms")
_READY_WAV = re.compile(
    r"Supertonic ready WAV ([0-9]{1,5}): dsp=([0-9]{1,7})ms "
    r"audio=([0-9]{1,7})ms prepare_rtf=[0-9]{1,4}(?:\.[0-9]{1,5})?"
)
_FIRST_AUDIO = re.compile(r"Ollama-to-Supertonic first audio: ([0-9]{1,6}(?:\.[0-9]{1,3})?)s")
_FIRST_PLAY = re.compile(r"Supertonic first playback callback: ([0-9]{1,6}(?:\.[0-9]{1,3})?)s")
_QUEUE = re.compile(
    r"Supertonic queue health: underruns_ge_1s=([0-9]{1,7}); "
    r"peak_wait_ms=([0-9]{1,7}); total_wait_ms=([0-9]{1,7}); "
    r"synth_vs_playback=[0-9]{1,5}(?:\.[0-9]{1,5})?x"
)
_END = re.compile(
    r"Supertonic stream chunks: ([0-9]{1,5})/([0-9]{1,5}); "
    r"synth=([0-9]{1,6}(?:\.[0-9]{1,3})?)s; "
    r"dsp=([0-9]{1,6}(?:\.[0-9]{1,3})?)s; "
    r"playback=([0-9]{1,6}(?:\.[0-9]{1,3})?)s; "
    r"elapsed=([0-9]{1,6}(?:\.[0-9]{1,3})?)s"
)

_METRICS = (
    "first_phrase_ms", "first_synthesis_ms", "first_dsp_ms",
    "first_audio_ready_ms", "first_playback_callback_ms",
    "queue_to_playback_ms", "total_synth_ms", "total_dsp_ms",
    "total_playback_ms", "total_elapsed_ms",
)
_PUBLIC_KEYS = set(_METRICS) | {
    "chunks_played", "chunks_produced", "underruns_ge_1s",
    "peak_queue_wait_ms", "total_queue_wait_ms",
    "timestamp_order_inconsistent",
}


def _ms(value: str, scale: float = 1.0) -> float | None:
    """Finite/limited nonnegative metric, not inferred from a text field."""
    try:
        n = float(value) * scale
    except (TypeError, ValueError):
        return None
    return round(n, 3) if math.isfinite(n) and 0 <= n <= _MAX_METRIC_MS else None


def _percentile(values: list[float], fraction: float) -> float:
    """Nearest-rank percentile, explicit even for small descriptive samples."""
    ordered = sorted(values)
    return ordered[max(0, math.ceil(fraction * len(ordered)) - 1)]


def _aggregate(samples: list[dict], name: str) -> dict:
    points = [
        x[name] for x in samples
        if type(x.get(name)) in (int, float)
    ]
    if not points:
        return {"count": 0, "min_ms": None, "p50_ms": None,
                "p90_ms": None, "max_ms": None}
    return {
        "count": len(points),
        "min_ms": min(points),
        "p50_ms": _percentile(points, 0.50),
        "p90_ms": _percentile(points, 0.90),
        "max_ms": max(points),
    }


def analyze_profile_lines(lines: Iterable[str]) -> dict:
    """Return only numeric, bounded per-turn data and aggregates.

    A turn is counted only when the matching Supertonic stream footer occurs.
    Interrupted/truncated turns are reported separately, not fabricated as
    completed samples. Lines without allowlisted [Profile] patterns are
    ignored entirely (including chat, paths, tokens and HTTP payloads).
    """
    completed: list[dict] = []
    pending: dict | None = None
    incomplete = 0
    seen_lines = 0
    recognized_starts = 0
    recognized_footers = 0
    displaced_profile_lines = 0
    for line in lines:
        seen_lines += 1
        if seen_lines > _MAX_LINES:
            raise ValueError("voice_benchmark_input_too_long")
        if type(line) is not str:
            continue
        if not line.startswith(_PREFIX):
            # Transcript may decorate native stdout with ANSI or a
            # console prompt. Count that anomaly, never parse/expose it.
            if "[Profile] Supertonic " in line or "[Profile] Ollama-to-Supertonic " in line:
                displaced_profile_lines += 1
            continue
        field = line[len(_PREFIX):].strip()
        match = _FIRST.fullmatch(field)
        if match:
            recognized_starts += 1
            if pending is not None:
                incomplete += 1
            pending = {}
            ms = _ms(match.group(1))
            if ms is not None:
                pending["first_phrase_ms"] = ms
            continue
        if pending is None:
            continue

        if match := _SYNTH.fullmatch(field):
            value = _ms(match.group(1))
            if value is not None and "first_synthesis_ms" not in pending:
                pending["first_synthesis_ms"] = value
        elif match := _READY_WAV.fullmatch(field):
            if int(match.group(1)) == 1:
                value = _ms(match.group(2))
                if value is not None and "first_dsp_ms" not in pending:
                    pending["first_dsp_ms"] = value
        elif match := _FIRST_AUDIO.fullmatch(field):
            value = _ms(match.group(1), 1000.0)
            if value is not None and "first_audio_ready_ms" not in pending:
                pending["first_audio_ready_ms"] = value
        elif match := _FIRST_PLAY.fullmatch(field):
            value = _ms(match.group(1), 1000.0)
            if value is not None and "first_playback_callback_ms" not in pending:
                pending["first_playback_callback_ms"] = value
        elif match := _QUEUE.fullmatch(field):
            for name, value in (
                ("underruns_ge_1s", match.group(1)),
                ("peak_queue_wait_ms", match.group(2)),
                ("total_queue_wait_ms", match.group(3)),
            ):
                integer = int(value)
                if integer <= _MAX_METRIC_MS:
                    pending[name] = integer
        elif match := _END.fullmatch(field):
            recognized_footers += 1
            played, produced = int(match.group(1)), int(match.group(2))
            if played > produced:
                incomplete += 1
                pending = None
                continue
            pending["chunks_played"] = played
            pending["chunks_produced"] = produced
            for name, raw in (
                ("total_synth_ms", match.group(3)),
                ("total_dsp_ms", match.group(4)),
                ("total_playback_ms", match.group(5)),
                ("total_elapsed_ms", match.group(6)),
            ):
                value = _ms(raw, 1000.0)
                if value is not None:
                    pending[name] = value
            ready = pending.get("first_audio_ready_ms")
            playing = pending.get("first_playback_callback_ms")
            if ready is not None and playing is not None:
                # Log timestamps are rounded to 0.01s: tiny negative gaps
                # may be rounding; a larger reversed order is inconsistent.
                if playing + 20.0 < ready:
                    pending["timestamp_order_inconsistent"] = True
                else:
                    pending["queue_to_playback_ms"] = max(
                        0.0, round(playing - ready, 3))
            # Strictly whitelist output keys, even if parser evolves.
            completed.append({
                k: v for k, v in pending.items() if k in _PUBLIC_KEYS
            })
            if len(completed) > _MAX_TURNS:
                raise ValueError("voice_benchmark_turn_limit")
            pending = None

    if pending is not None:
        incomplete += 1

    metrics = {name: _aggregate(completed, name) for name in _METRICS}
    seen_queue = [x for x in completed if "underruns_ge_1s" in x]
    measured_peak_waits = [
        x["peak_queue_wait_ms"] for x in completed
        if "peak_queue_wait_ms" in x
    ]
    output = {
        "schema": _SCHEMA,
        "source": "owner_selected_local_profile_log",
        "contains_conversation_text": False,
        "unit": "milliseconds",
        "completed_turns": len(completed),
        "incomplete_or_interrupted_turns": incomplete,
        "recognized_profile_starts": recognized_starts,
        "recognized_profile_footers": recognized_footers,
        "unparsed_prefixed_profile_lines": displaced_profile_lines,
        "metrics": metrics,
        "queue": {
            "turns_with_metrics": len(seen_queue),
            "turns_with_underrun_ge_1s": sum(
                x["underruns_ge_1s"] > 0 for x in seen_queue
            ),
            "underruns_ge_1s_total": sum(
                x["underruns_ge_1s"] for x in seen_queue
            ),
            "max_peak_wait_ms": max(measured_peak_waits, default=None),
        },
        "chunks": {
            "played": sum(x.get("chunks_played", 0) for x in completed),
            "produced": sum(x.get("chunks_produced", 0) for x in completed),
        },
        "timing_order_inconsistent_turns": sum(
            x.get("timestamp_order_inconsistent") is True for x in completed
        ),
        "sample_quality": (
            "no_complete_turns" if not completed
            else "small_sample_descriptive_only" if len(completed) < 5
            else "descriptive_not_causal"
        ),
        # Numeric only. No file path, log excerpts, prompt, speaker, URL,
        # response text, character name or memory contents in these records.
        "turns": [
            {"index": i + 1, **row}
            for i, row in enumerate(completed)
        ],
    }
    return output


def compare_reports(report: dict, baseline: dict) -> dict:
    """Optional, informational comparison of two *numeric-only* summaries."""
    if (
        type(baseline) is not dict
        or baseline.get("schema") != _SCHEMA
        or type(baseline.get("completed_turns")) is not int
        or type(baseline.get("metrics")) is not dict
    ):
        raise ValueError("voice_benchmark_invalid_baseline")
    b = baseline.get("metrics", {}).get("first_playback_callback_ms", {})
    c = report["metrics"]["first_playback_callback_ms"]
    if type(b) is not dict:
        raise ValueError("voice_benchmark_invalid_baseline")
    n = b.get("count")
    v = b.get("p50_ms")
    if type(n) is not int or n < 0 or type(v) not in (float, int, type(None)):
        raise ValueError("voice_benchmark_invalid_baseline")
    if n < 5 or c["count"] < 5 or v is None or c["p50_ms"] is None:
        return {"status": "insufficient_comparable_samples",
                "minimum_per_run": 5}
    if not math.isfinite(float(v)) or v <= 0 or v > _MAX_METRIC_MS:
        raise ValueError("voice_benchmark_invalid_baseline")
    return {
        "status": "descriptive_only",
        "baseline_p50_ms": v,
        "current_p50_ms": c["p50_ms"],
        "delta_p50_ms": round(c["p50_ms"] - v, 3),
        "delta_p50_percent": round((c["p50_ms"] - v) / v * 100, 2),
        "improvement_not_proven": True,
    }


def _profile_log_encoding(path: Path) -> str:
    """Detect Unicode BOMs used by PowerShell, without reading log content."""
    with path.open("rb") as handle:
        start = handle.read(64)
    if start.startswith((codecs.BOM_UTF32_LE, codecs.BOM_UTF32_BE)):
        raise ValueError("voice_benchmark_unsupported_encoding")
    if start.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return "utf-16"
    if start.startswith(codecs.BOM_UTF8):
        return "utf-8-sig"
    # Some Windows-native log redirection writes UTF-16 without a BOM.
    # Accept only a strong alternating NUL-byte signature, not guesswork.
    if len(start) >= 16 and start[1::2].count(0) >= len(start[1::2]) * 3 // 4:
        return "utf-16-le"
    if len(start) >= 16 and start[::2].count(0) >= len(start[::2]) * 3 // 4:
        return "utf-16-be"
    return "utf-8-sig"


def _no_complete_sample_message(report: dict) -> str:
    """Owner-facing diagnosis without any source text or private path."""
    if report["unparsed_prefixed_profile_lines"] > 0:
        return ("C5.2: ada baris profil dengan awalan/format terminal tambahan. "
                "Gunakan baris [Profile] asli tanpa prefix prompt/ANSI. "
                "Tidak ada data yang diubah.")
    if report["recognized_profile_starts"] == 0:
        return ("C5.2: file terbaca tetapi tidak memuat awal profil Supertonic. "
                "Start-Transcript pada Windows mungkin tidak merekam output "
                "native .cmd/Python. Periksa isi file lokal atau salin output "
                "terminal ke file UTF-8. Tidak ada data yang diubah.")
    if report["recognized_profile_footers"] == 0:
        return ("C5.2: awal profil ditemukan, tetapi baris akhir "
                "'Supertonic stream chunks' tidak ada. Respons belum lengkap "
                "atau rekaman terpotong. Tidak ada data yang diubah.")
    return ("C5.2: baris awal/akhir profil ada, tetapi tidak membentuk "
            "respons lengkap yang valid. Tidak ada data yang diubah.")


def _explicit_input(path: Path, max_bytes: int) -> Path:
    if path.is_symlink() or not path.is_file():
        raise ValueError("voice_benchmark_invalid_input")
    if path.stat().st_size > max_bytes:
        raise ValueError("voice_benchmark_input_too_large")
    return path


def _text_report(report: dict) -> str:
    out = [
        "C5.2 · Supertonic — benchmark lokal (metadata saja)",
        f"Respons selesai: {report['completed_turns']}; "
        f"terputus/tidak lengkap: {report['incomplete_or_interrupted_turns']}",
        "Waktu diambil dari log aplikasi, bukan sensor speaker/telinga.",
    ]
    names = (
        ("first_phrase_ms", "Frasa pertama siap"),
        ("first_synthesis_ms", "Sintesis chunk pertama"),
        ("first_dsp_ms", "DSP chunk pertama"),
        ("first_audio_ready_ms", "WAV pertama masuk antrean"),
        ("first_playback_callback_ms", "Callback mulai playback"),
        ("queue_to_playback_ms", "WAV siap → callback"),
        ("total_elapsed_ms", "Total proses streaming"),
    )
    for key, title in names:
        row = report["metrics"][key]
        if not row["count"]:
            out.append(f"{title}: tidak tercatat")
        else:
            out.append(
                f"{title}: n={row['count']} | p50={row['p50_ms']:.0f}ms "
                f"| p90={row['p90_ms']:.0f}ms | min={row['min_ms']:.0f}ms"
                f" | max={row['max_ms']:.0f}ms"
            )
    if report["timing_order_inconsistent_turns"]:
        out.append(
            "Peringatan: ada timestamp callback lebih awal dari WAV siap "
            "di luar toleransi pembulatan. Periksa sesi/log yang bercampur."
        )
    queue = report["queue"]
    out.append(
        f"Antrean: underrun ≥1s={queue['underruns_ge_1s_total']}"
        f" pada {queue['turns_with_metrics']} respons terukur; "
        f"peak wait maksimum={queue['max_peak_wait_ms']}ms"
    )
    out.append(
        f"Chunk: {report['chunks']['played']}/{report['chunks']['produced']}"
    )
    if report["sample_quality"] != "descriptive_not_causal":
        out.append(
            "Catatan: kurang dari 5 respons lengkap. "
            "Persentil hanya gambaran awal, bukan tren kinerja."
        )
    if "comparison" in report:
        comparison = report["comparison"]
        if comparison["status"] == "descriptive_only":
            out.append(
                "Perbandingan p50 callback: "
                f"{comparison['delta_p50_ms']:+.0f}ms "
                f"({comparison['delta_p50_percent']:+.2f}%). "
                "Ini bukan bukti sebab-akibat."
            )
        else:
            out.append(
                "Perbandingan ditunda: perlukan ≥5 respons "
                "dengan callback playback pada setiap sesi."
            )
    out.append(
        "Tidak ada teks percakapan, path, atau data memori "
        "yang dimasukkan ke laporan."
    )
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="C5.2: hanya agregasi waktu Supertonic dari log lokal, "
                    "tanpa mengirim atau menampilkan teks percakapan."
    )
    parser.add_argument("--log", required=True, type=Path,
                        help="file log yang dipilih secara eksplisit; tidak diubah")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument("--baseline", type=Path, default=None,
                        help="opsional: laporan JSON numerik dari pengujian sebelumnya")
    args = parser.parse_args(argv)
    try:
        chosen = _explicit_input(args.log, _MAX_INPUT_BYTES)
        with chosen.open("r", encoding=_profile_log_encoding(chosen),
                         errors="replace") as handle:
            report = analyze_profile_lines(handle)
        if report["completed_turns"] == 0:
            print(_no_complete_sample_message(report), file=sys.stderr)
            return 2
        if args.baseline is not None:
            baseline_path = _explicit_input(args.baseline, 100_000)
            with baseline_path.open("r", encoding="utf-8-sig") as handle:
                baseline = json.load(handle)
            report["comparison"] = compare_reports(report, baseline)
    except (OSError, UnicodeError, ValueError, json.JSONDecodeError):
        # Never echo the owner path or raw file bytes in an exception.
        print("C5.2: log/metrik tidak valid atau tidak tersedia. "
              "Tidak ada data yang diubah.", file=sys.stderr)
        return 2

    print(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2)
          if args.format == "json" else _text_report(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
