"""Satou E5d: explicit, public-prompt, paired local Ollama latency probe.

Default invocation is DRY-RUN: no model discovery, inference, file write,
GPU probing, model pull/stop, cloud, or Satou tool execution.
A user must pass --run to make bounded loopback-only Ollama calls.

This probe is *not* a quality benchmark or an automatic router.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from statistics import median
import sys
import time
from typing import Callable

from satou.core.local_model_latency import _parse_stats
from satou.core.multimodel_handoff import E5_CHAT_MODEL, E5_FAST_MODEL
from satou.providers.ollama import Ollama, ProviderError

# Deliberately identical, PUBLIC, non-sensitive input on every request.
# No user text, conversation memory, files, web results, or TaskFrames.
PUBLIC_PROMPT = "Jelaskan fungsi primary key pada tabel SQL dalam satu kalimat sederhana."
FIXED_MESSAGES = (
    {"role": "user", "content": PUBLIC_PROMPT},
)
LOCAL_URL = "http://127.0.0.1:11434"
NUM_CTX = 4096
NUM_PREDICT = 96
TIMEOUT_S = 75
MAX_WALL_SECONDS = 90.0
MODEL_SET = frozenset({E5_CHAT_MODEL, E5_FAST_MODEL})
ORDER_CHOICES = ("grouped-first", "alternating-first")
KEEP_ALIVE_CHOICES = ("0", "15s", "30s")


@dataclass(frozen=True)
class Observation:
    block: str
    model: str
    load_s: float
    prompt_s: float
    generate_s: float
    total_s: float
    wall_s: float
    generated_tokens: int | None


def planned_calls(*, rounds: int = 3, order: str = "grouped-first") -> tuple[tuple[str, str], ...]:
    """Two equal-sized blocks, 2/3 consecutive samples per candidate.

    Grouped block uses CHAT...CHAT, FAST...FAST; alternating block
    uses FAST,CHAT,FAST,CHAT. Same public prompt, no context carryover.
    """
    if type(rounds) is not int or rounds not in (2, 3):
        raise ValueError("E5d membutuhkan --rounds 2 atau 3.")
    if type(order) is not str or order not in ORDER_CHOICES:
        raise ValueError("Urutan pengujian E5d tidak valid.")
    grouped = tuple([("grouped", E5_CHAT_MODEL)] * rounds +
                    [("grouped", E5_FAST_MODEL)] * rounds)
    alternate = tuple(
        entry for _ in range(rounds)
        for entry in (("alternating", E5_FAST_MODEL),
                      ("alternating", E5_CHAT_MODEL))
    )
    return grouped + alternate if order == "grouped-first" else alternate + grouped


def _tokens(stats: object) -> int | None:
    if type(stats) is not dict:
        return None
    n = stats.get("eval_count")
    return n if type(n) is int and 0 <= n <= 10000 else None


def summarize(observations: tuple[Observation, ...], *,
              rounds: int, order: str) -> tuple[str, ...]:
    """Descriptive within-block medians; no winner or inferred VRAM state."""
    lines = [
        "[Satou] E5d hasil observasi Ollama lokal (bukan benchmark akurasi):",
        f"  rounds={rounds}, order={order}, completed={len(observations)}.",
        "  Setiap model menerima prompt publik identik tanpa history.",
    ]
    for block in ("grouped", "alternating"):
        rows = tuple(x for x in observations if x.block == block)
        switches = sum(
            a.model != b.model for a, b in zip(rows, rows[1:])
        )
        lines.append(f"  {block}: completed={len(rows)}, switches={switches} (dalam blok).")
        for model in (E5_CHAT_MODEL, E5_FAST_MODEL):
            subset = tuple(x for x in rows if x.model == model)
            if len(subset) != rounds:
                lines.append(f"    {model}: data tidak lengkap ({len(subset)}/{rounds}).")
                continue
            load = median(x.load_s for x in subset)
            total = median(x.total_s for x in subset)
            wall = median(x.wall_s for x in subset)
            prompt = median(x.prompt_s for x in subset)
            generation = median(x.generate_s for x in subset)
            tokens = tuple(x.generated_tokens for x in subset)
            token_text = (
                str(median(tokens)) if all(x is not None for x in tokens)
                else "N/A"
            )
            lines.append(
                f"    {model}: n={len(subset)}, median load={load:.2f}s, "
                f"prompt={prompt:.2f}s, generate={generation:.2f}s, "
                f"Ollama total={total:.2f}s, wall={wall:.2f}s, "
                f"eval_tokens={token_text}."
            )
    lines.extend((
        "  Ini dua pola eksekusi berurutan, bukan eksperimen acak; "
        "urutan blok, suhu, dan residensi model dapat memengaruhi hasil.",
        "  Median n=2/3 hanya indikatif, bukan bukti performa stabil.",
        "  Tidak ada peringkat kualitas, pemenang otomatis, atau "
        "pengubahan kebijakan router.",
        "  Tidak ada isi prompt/response yang disimpan ke disk; "
        "report hanya berisi model dan metrik numerik.",
    ))
    return tuple(lines)


def run_probe(client: Ollama, *, rounds: int = 3,
              order: str = "grouped-first", keep_alive: str = "15s",
              clock: Callable[[], float] = time.perf_counter,
              emit: Callable[[str], None] = print) -> tuple[Observation, ...]:
    """Run only when caller has explicitly passed --run.

    If any request fails, abort without retry or another model call.
    The response text is intentionally discarded without printing.
    """
    calls = planned_calls(rounds=rounds, order=order)
    if type(keep_alive) is not str or keep_alive not in KEEP_ALIVE_CHOICES:
        raise ValueError("keep_alive E5d tidak valid.")
    installed = client.models()
    if type(installed) is not list or not all(type(x) is str for x in installed):
        raise ValueError("Daftar model Ollama tidak valid.")
    if not MODEL_SET.issubset(set(installed)):
        raise ValueError("Dua model kandidat harus sudah terpasang; tidak ada auto-pull.")
    observations: list[Observation] = []
    emit(f"[Satou] E5d --run: {len(calls)} panggilan lokal, "
         f"num_ctx={NUM_CTX}, num_predict={NUM_PREDICT}, keep_alive={keep_alive}.")
    for index, (block, model) in enumerate(calls, 1):
        # Distinct list of PUBLIC message dicts; do not carry prior answers.
        messages = [dict(item) for item in FIXED_MESSAGES]
        # Clear any previous provider completion metadata before the request.
        client.last_stats = {}
        client.last_done_reason = None
        t0 = clock()
        response = client.chat(
            model, messages, num_ctx=NUM_CTX,
            max_tokens=NUM_PREDICT, keep_alive=keep_alive,
        )
        elapsed = clock() - t0
        if type(response) is not str or not response.strip():
            raise ProviderError("Respons E5d tidak lengkap.")
        # A provider may return content with an unconfirmed done_reason.
        if client.last_done_reason != "stop":
            raise ProviderError("Penyelesaian Ollama E5d tidak terkonfirmasi.")
        stat = getattr(client, "last_stats", None)
        parsed = _parse_stats(stat)
        if parsed is None or not 0 < elapsed <= MAX_WALL_SECONDS:
            raise ProviderError("Metrik waktu Ollama E5d tidak lengkap.")
        sample = Observation(
            block=block, model=model, load_s=parsed.load_s,
            prompt_s=parsed.prompt_s, generate_s=parsed.generate_s,
            total_s=parsed.total_s, wall_s=elapsed,
            generated_tokens=_tokens(stat),
        )
        observations.append(sample)
        emit(f"  {index:02d}/{len(calls)} {block} {model}: "
             f"load={sample.load_s:.2f}s, total={sample.total_s:.2f}s, "
             f"wall={sample.wall_s:.2f}s.")
    return tuple(observations)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="E5d grouped-vs-alternating local Ollama timing; dry-run by default")
    parser.add_argument("--run", action="store_true",
                        help="Explicitly contact local Ollama and invoke the two installed models")
    parser.add_argument("--rounds", type=int, choices=(2, 3), default=3)
    parser.add_argument("--order", choices=ORDER_CHOICES, default="grouped-first")
    parser.add_argument("--keep-alive", choices=KEEP_ALIVE_CHOICES, default="15s")
    args = parser.parse_args(argv)
    planned = planned_calls(rounds=args.rounds, order=args.order)
    print(f"[Satou] E5d: {len(planned)} prompt publik identik; "
          f"grouped vs alternating, {args.rounds} per model/blok.")
    print(f"  Model: {E5_CHAT_MODEL} dan {E5_FAST_MODEL}.")
    print("  Tidak menguji kualitas jawaban, STT/TTS atau perintah PC.")
    if args.keep_alive == "0":
        print("  Perhatian: keep_alive=0 sengaja memuat ulang setiap respons; "
              "jangan tafsirkan sebagai biaya switch biasa.")
    if not args.run:
        print("  DRY-RUN: 0 panggilan Ollama, 0 model pull, 0 file disimpan.")
        print("  Gunakan --run hanya setelah memeriksa model terpasang dan "
              "kondisi perangkat.")
        return 0
    try:
        client = Ollama(LOCAL_URL, timeout=TIMEOUT_S)
        observations = run_probe(
            client, rounds=args.rounds, order=args.order,
            keep_alive=args.keep_alive,
        )
    except (ValueError, ProviderError, TimeoutError, OSError):
        # The provider exception might contain HTTP detail, prompt or path.
        print("[Satou] E5d dihentikan: model tidak siap, respons belum "
              "selesai, atau metrik tidak valid. Tidak ada retry otomatis.",
              file=sys.stderr)
        return 2
    for line in summarize(observations, rounds=args.rounds, order=args.order):
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
