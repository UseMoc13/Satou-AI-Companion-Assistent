"""Validated optional Ollama sampling options for offline local experiments.

No provider default changes unless a caller supplies sampling options.
"""
from __future__ import annotations

import math


_BOUNDS = {
    "temperature": (0.0, 2.0),
    "top_p": (0.05, 1.0),
    "repeat_penalty": (0.8, 2.0),
}


def apply_sampling_options(options: dict, sampling_options: dict | None) -> dict:
    if sampling_options is None:
        return options
    if not isinstance(sampling_options, dict) or not sampling_options:
        raise ValueError("Sampling must be a nonempty mapping")
    merged = dict(options)
    for key, value in sampling_options.items():
        if key not in _BOUNDS or type(value) not in (int, float):
            raise ValueError("Unsupported sampling option")
        if not math.isfinite(value):
            raise ValueError("Sampling values must be finite")
        lo, hi = _BOUNDS[key]
        if not lo <= value <= hi:
            raise ValueError("Sampling value is out of range")
        merged[key] = float(value)
    return merged
