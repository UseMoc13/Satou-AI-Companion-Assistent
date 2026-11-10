# Satou S6e — Privacy-preserving voice latency audit

## Baseline

Windows run of S6c/S6d: 23/23 focused tests and **582/582 full tests
passed**. Live microphone correction F7 changed `Hello.` to `Halo`,
which reached Satou only after F8. Whisper took **3.23 s**, compact
Piper confirmation playback **6.56 s**, and live response+TTS **5.99 s**.
No Tkinter error in this run.

The above is a single real-world scenario, not proof that the latency
will be stable or that all Whisper errors are eliminated.

## Why this step?

To make performance decisions from multiple turns instead of occasional
console excerpts. The new analysis command **does not record audio,
transcripts, answers, paths, model prompts, tokens, or memory**.
It reads an existing console log and prints only numerical aggregates and
counts. The input log itself is still sensitive: it contains actual
speech and answer text and must stay private.

No changes to the live inference or audio pipeline in S6e.

## Run on Windows

```powershell
git fetch origin
git switch feature/voice-latency-audit-s6e
git pull origin feature/voice-latency-audit-s6e
python -m unittest tests.test_voice_latency_audit_s6e tests.test_voice_profile_recorder_s6e -v
python -m unittest discover -s tests -v
```

In the project's PowerShell terminal:

```powershell
# S6e.1: capture stdout+warnings within Python (instead of PowerShell stderr pipeline).
# This RAW log includes conversations; keep it private.
python -m scripts.record_voice_profile --output .\voice-local-test.log
```

**Windows PowerShell fix:** The previous `python main.py --voice 2>&1 | Tee-Object`
could report a Python `RequestsDependencyWarning` as a red `NativeCommandError`.
The new Python recorder merges stderr internally, preserving the warning
as readable text without PowerShell reclassifying it as an error.
This does not fix the underlying package mismatch or silence other warnings.
The recorder refuses to overwrite an existing log. Use a new output name.
Stdin is inherited for terminal F7 editing; keyboard hotkeys are unchanged.

Speak approximately **five casual requests** and **five distinct short
technical questions**; approve or edit with F7/F8 as appropriate.
Exit with Ctrl+C. Then:

```powershell
python -m scripts.analyze_voice_profile --input .\voice-local-test.log
```

**Do not upload the full voice log** without checking/removing any
personal conversation content. The summary produced by the script
contains only numeric metrics and known warning counts, and is the
preferred sharing format.

The audit reports independent groups with median/p90/max:
STT, Ollama first token, Ollama-to-Piper first audio, LLM complete,
live TTS elapsed, live response + TTS, confirmation Piper playback,
Piper synthesis, per-chunk synthesis/playback, and output tokens.
A histogram or matched-turn comparison is out of scope.

**Do not sum metric rows.** Many elapsed measures overlap
(e.g., live response + TTS already includes streaming and playback).
With small sample sizes p90 is an approximate descriptive order
statistic, not a population performance guarantee.

## Next decision after 10 turns

- If confirmation playback dominates, compare
  `SATOU_VOICE_COMPACT_CONFIRMATION=true` vs
  `SATOU_VOICE_SPOKEN_CONFIRMATION=false` (audio confirmation off
  while terminal confirmation remains mandatory).
- If long responses dominate, investigate response structure/actual
  spoken duration; don't silently cut generated or spoken content.
- If STT is consistently slow or mistranscribes bilingual speech,
  expand the labeled ID/EN/mixed benchmark before changing default.
- If initial Ollama load is slow, distinguish cold vs warm runs.
- If crashes occur, capture only the error type and reproducible
  interaction sequence for an isolated regression test.

## Future visual companion

Subtitle, avatar interaction, and inline edit controls remain deferred.
The terminal F7 remains the current reliable correction mechanism.
