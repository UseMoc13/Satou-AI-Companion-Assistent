"""C5.3 opt-in Capri-only Supertonic inference-step experiment.

The default worker step count (normally 8) stays byte-for-byte unchanged.
Lower steps may change voice quality, so 7/6 are never activated without
an explicit owner configuration. This policy does not touch voice identity,
text, speed, waveform, silence, memory, cloud routing or gesture control.
"""
from __future__ import annotations


def select_supertonic_steps(settings) -> int:
    baseline = getattr(settings, "supertonic_steps", 8)
    if type(baseline) is not int or not 2 <= baseline <= 16:
        raise ValueError("Invalid Supertonic baseline steps (2..16)")

    # Never allow an experiment intended for Capri to affect Satou.
    if getattr(settings, "character_id", "") != "capri":
        return baseline

    mode = getattr(settings, "capri_supertonic_step_experiment", "off")
    if type(mode) is not str or mode not in ("off", "7", "6"):
        raise ValueError("C5.3 Capri step experiment must be off, 7 or 6")
    if mode == "off":
        return baseline
    if baseline != 8:
        # Avoid silently replacing an existing owner custom step choice.
        raise ValueError("C5.3 requires baseline steps=8; disable experiment first")
    return int(mode)
