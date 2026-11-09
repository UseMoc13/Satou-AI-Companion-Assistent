"""E5c — optional bounded Ollama-duration observability for direct local models.

This is not a router, model profiler, GPU probe, or end-to-end voice latency
benchmark. It does not retain prompt text, response text, task IDs, source
URLs, file paths, model exception strings, or tool permission decisions.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from statistics import median

from satou.core.model_policy import ModelPolicyError
from satou.core.multimodel_handoff import E5_FAST_MODEL, E5_CHAT_MODEL

MAX_RECENT_SAMPLES = 12
MAX_COMPLETIONS = 10000
MAX_DURATION_NS = 600_000_000_000
HEAVY_LOAD_SECONDS = 2.0  # a heuristic only, not proof of model cold start
_MODELS = (E5_CHAT_MODEL, E5_FAST_MODEL)
_FIELDS = ("total_duration", "load_duration",
           "prompt_eval_duration", "eval_duration")


@dataclass(frozen=True)
class TimingSample:
    """Four duration measurements from a single confirmed Ollama completion."""

    total_s: float
    load_s: float
    prompt_s: float
    generate_s: float


def _parse_stats(stats: object) -> TimingSample | None:
    if type(stats) is not dict or not all(key in stats for key in _FIELDS):
        return None
    values = []
    for key in _FIELDS:
        value = stats[key]
        # Reject bools, negative/oversized values, floats and malformed
        # metrics instead of inventing timing data from an older provider.
        if type(value) is not int or not 0 <= value <= MAX_DURATION_NS:
            return None
        values.append(value / 1_000_000_000)
    if values[0] <= 0:
        return None
    return TimingSample(*values)


class LocalModelLatency:
    """Process-global, RAM-only, bounded observations of local Ollama replies.

    A shared GPU means timing state is global rather than per TaskFrame.
    This state never selects a model. No timer, network read or GPU polling
    is performed to add an observation: Ollama supplies the durations.
    """

    def __init__(self) -> None:
        self._samples: dict[str, deque[TimingSample]] = {
            model: deque(maxlen=MAX_RECENT_SAMPLES) for model in _MODELS
        }
        self._completed: dict[str, int] = {model: 0 for model in _MODELS}
        self._last_model: str | None = None
        self._switches = 0

    def record_completed(self, *, model: str, stats: object) -> None:
        """Invoke ONLY once, after a local reply is committed to history."""
        if type(model) is not str or model not in _MODELS:
            raise ModelPolicyError("Tag model observabilitas E5c tidak valid.")
        previous = self._last_model
        if previous is not None and previous != model:
            self._switches = min(self._switches + 1, MAX_COMPLETIONS)
        self._last_model = model
        self._completed[model] = min(
            self._completed[model] + 1, MAX_COMPLETIONS
        )
        sample = _parse_stats(stats)
        if sample is not None:
            self._samples[model].append(sample)

    def reset(self) -> None:
        for samples in self._samples.values():
            samples.clear()
        for model in _MODELS:
            self._completed[model] = 0
        self._last_model = None
        self._switches = 0

    def status_lines(self) -> tuple[str, ...]:
        """Read-only and content-free; no live Ollama/GPU API call."""
        lines = [
            "[Satou] E5c local model timing: aktif (opt-in).",
            "  Durasi dari statistik Ollama, BUKAN waktu total STT/TTS "
            "atau interaksi pengguna.",
            f"  Perpindahan antara model lokal yang selesai: {self._switches}. "
            "Urutan selesai tidak membuktikan model keluar/masuk VRAM.",
        ]
        for model in _MODELS:
            samples = tuple(self._samples[model])
            completed = self._completed[model]
            if not samples:
                lines.append(
                    f"  {model}: completed={completed}, timed=0 "
                    "(statistik Ollama belum tersedia)."
                )
                continue
            load = median(sample.load_s for sample in samples)
            prompt = median(sample.prompt_s for sample in samples)
            generate = median(sample.generate_s for sample in samples)
            total = median(sample.total_s for sample in samples)
            heavy = sum(
                sample.load_s >= HEAVY_LOAD_SECONDS for sample in samples
            )
            lines.append(
                f"  {model}: completed={completed}, timed={len(samples)}; "
                f"median load={load:.2f}s, prompt={prompt:.2f}s, "
                f"generate={generate:.2f}s, Ollama total={total:.2f}s; "
                f"load>=2s={heavy}/{len(samples)}."
            )
        lines.extend((
            "  Hanya 12 sampel valid terakhir per model tersimpan di RAM; "
            "tidak ada prompt, respons, dan izin tool.",
            "  load>=2s hanya indikator pemuatan relatif lambat, "
            "bukan klasifikasi cold start yang terverifikasi.",
            "  Tidak melakukan auto-routing, retry, preload, unload, "
            "fallback cloud, atau perubahan GPU.",
        ))
        return tuple(lines)
