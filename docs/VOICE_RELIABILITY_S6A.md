# S6a — Voice Reliability: Auto-Language Confirmation Guard

S5 results from three local clips repeatedly showed that fixed English could
transcribe ID / EN / mixed clips exactly, while Whisper auto often interpreted
an English sentence as Indonesian. Three clips are not enough to change the
default mode or establish general accuracy.

S6a adds a **conservative confirmation gate** for the optional `auto` mode.
It performs no second STT pass, no additional LLM calls and no internet
requests. Auto remains opt-in.

## Configuration

```dotenv
SATOU_LANGUAGE=id
SATOU_STT_LANGUAGE_MODE=fixed
SATOU_VOICE_CONFIRMATION=true
SATOU_STT_AUTO_LANGUAGE_CONFIRMATION=true
```

Fixed-mode behavior is unchanged. To explore auto, set only
`SATOU_STT_LANGUAGE_MODE=auto` and restart voice mode.

When auto is enabled, if Whisper detects a language other than `id` or
`en`, reports missing/invalid detection metadata, or a detection score
below 0.45, Satou **holds the transcript** for review even when normal
avg-logprob confidence is high. The language score is a heuristic, not
calibrated transcript accuracy. It can flag correct speech and can miss
incorrect speech.

- F8: approve the *shown* transcript (not a correction).
- F9: discard and record again.
- ESC: discard and do not send the text to AI.

If `SATOU_VOICE_CONFIRMATION=false`, the S6a gate also turns off.
`SATOU_STT_AUTO_LANGUAGE_CONFIRMATION=false` disables only S6a.

The F7 text editor is not implemented by this stage; F8 still accepts
the displayed transcript exactly. Neither the original voice command
handler nor tool authorization is modified.

## Tests

```powershell
git fetch origin
git switch feature/voice-reliability-s6a
git pull origin feature/voice-reliability-s6a
python -m unittest tests.test_voice_language_reliability -v
python -m unittest discover -s tests -v
```

Optional real-world test with `auto` in `.env`: speak English names,
then check whether an uncertain detected language triggers the F8/F9/ESC
confirmation **before** the LLM responds. Re-run in `fixed` and confirm
that the new gate does not interrupt ordinary voice turns.

## Planned follow-ups

- Full labeled dataset (at least 10 clips/category) to choose ID/EN/auto
- F7 keyboard editing and end-to-end voice input correctness
- Shorter voice replies and Piper duration budget
- Desktop application action routing with explicit permission
