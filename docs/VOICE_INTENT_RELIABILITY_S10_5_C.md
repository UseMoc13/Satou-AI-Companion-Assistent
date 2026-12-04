# S10.5-C — STT-aware Intent Reliability (experimental)

## Baseline and scope

The 2026-11-14 Windows S10.5-B evaluation passed **64/64** curated
offline policy gates, **63/64** local Qwen3.5:2B proposals, and **983**
unit tests (**1 skipped**, no failures). Only **S10B-022** remains:
the synthetic noisy text \`Cari pegs error di layar\` produced
\`screen_find\` but with a mismatched text target.

This is not proof of a Whisper error on the user's microphone: it is
a **synthetic STT-like transcript**. A 63/64 score on a curated corpus
is not general accuracy or measured word error rate.

The goal of S10.5-C is **conservative user correction**, not making
Qwen guess what a misheard word meant. It adds an opt-in voice-only
target clarity guard, aggregate timing, and a separate, read-only
human-transcript-pair benchmark. No new tool permissions or model
weights are introduced.

## Optional runtime guard

Add the following to your *private* \`.env\`:

\`\`\`dotenv
SATOU_VOICE_INTENT_CLARITY_GUARD_ENABLED=true
SATOU_STRUCTURED_TOOL_ROUTER_ENABLED=true
SATOU_VOICE_STRUCTURED_ROUTER_ENABLED=true
SATOU_VOICE_CONFIRMATION=true
\`\`\`

Restart \`python main.py --voice\`. S10.5-C is **OFF by default**.

- For an explicit target, e.g. \`Cari teks Error di layar\` or
  \`Where is the Settings menu?\`, Satou still uses **F8** to confirm
  words and (for a screen search) typed **TARGET**, then a second typed
  **YA** to authorize that particular UIA/screenshot/OCR scan.
- For \`Cari pegs error di layar\`, the screen domain is plausible,
  but the words do **not** explicitly identify a search label in a
  supported form. Before F8, Satou displays a reminder to **F7-edit
  the entire transcript** or **F9 re-record**. If the user simply
  presses F8 without fixing it, no model proposal or screen read
  occurs. Users can still decline/cancel with ESC.
- When Qwen proposes a target **not literally present** in the
  F8-confirmed words, the voice guard drops the proposal. Do not
  infer or translate UI labels automatically.
- The rule is a **heuristic, not a classifier calibrated to Whisper
  confidence**. A correctly spelled but *wrong* target that appears
  verbatim in the STT hypothesis may escape this check (for example
  \`Save\` becoming \`Safe\`). This is why F8 review remains essential.
- S10.5-A explicit short-lived contextual \`yang tadi\` references
  still use their own expiring label and must obtain fresh TARGET/YA;
  they are not considered an ungrounded literal target.
- \`SATOU_VOICE_INTENT_CLARITY_GUARD_ENABLED=false\` preserves the
  existing S10.4 behavior. Typed \`/route\` retains its own policy.

If \`SATOU_PROFILE=true\`, S10.5-C also reports aggregated step
durations: transcript review time (human/terminal F7 + TTS included)
and proposal preparation time. Neither diagnostic automatically
stores the words or window contents. Existing \`[Profile] STT\` still
reports Whisper duration. Human review duration is **not** model
latency and should not be conflated with it.

## Offline STT-to-intent impact benchmark

The benchmark does NOT record audio and does NOT call Whisper, Ollama,
cloud providers, PC tools or the Windows display. It compares
**reference** (what a person actually said) with a **hypothesis**
(manually copied Whisper transcript) to estimate WER/CER and count
intent-category changes, named target drift, review warnings and
uncaught drift.

Start with the unmistakably synthetic demonstration:

\`\`\`powershell
python -m scripts.benchmark_stt_intents_s10_5 --demo
\`\`\`

To evaluate private, manually curated real recordings/transcripts,
generate a template outside the repository:

\`\`\`powershell
$manifest = Join-Path $env:TEMP "satou-stt-intent-private.json"
python -m scripts.benchmark_stt_intents_s10_5 --init-template "$manifest"
notepad "$manifest"
\`\`\`

Edit the file to include at least one **actual** pair, for example:

\`\`\`json
{
  "schema": "satou.stt_intent_pairs.s10.5-c.v1",
  "samples": [
    {
      "id": "mic-01",
      "language": "id",
      "reference": "Cari teks Error di layar",
      "hypothesis": "Cari pegs error di layar",
      "avg_logprob": -0.55,
      "stt_seconds": 2.31
    }
  ]
}
\`\`\`

Replace the illustrative words, scores and timing with **observations
from a real test**. The reference must record what you *actually
spoke*, not a sentence invented after inspecting Whisper output.
Optional score/timing fields may be omitted. Do not include real
passwords, private customer data, or screen text; prefer safe
dummy words. The manifest may contain sensitive voice content: keep
it outside Git and do not upload it. The benchmark reads it without
saving a new copy or printing the raw transcript. Output contains
aggregate metrics and sample IDs only.

Then run:

\`\`\`powershell
python -m scripts.benchmark_stt_intents_s10_5 --manifest "$manifest"
\`\`\`

WER/CER here measure the supplied text pair, **not the waveform**.
A synthetic demo score is never a real microphone score. For
representative evaluation, gather multiple id/en/mixed utterances
and manually check F7/F8 corrections before authorizing any tools.

## Windows tests

\`\`\`powershell
git pull origin feature/s8-3-supertonic-local-backend
python -m py_compile satou/voice/intent_clarity_s10.py satou/voice/engine.py scripts/benchmark_stt_intents_s10_5.py
python -m unittest tests.test_voice_intent_clarity_s10_5 tests.test_voice_structured_router_s10_4 tests.test_screen_followup_s10_5 -v
python -m unittest discover -s tests -q
python -m scripts.benchmark_intents_s10_5 --show-misses
python -m scripts.benchmark_stt_intents_s10_5 --demo
python main.py --voice
\`\`\`

Suggested live checks (after enabling the flag):

1. Speak \`Cari teks Error di layar\`. F8 should propose target
   \`Error\`; deny **TARGET** first to ensure no screen read.
2. Record again. On the F7 transcript editor, intentionally type
   \`Cari pegs error di layar\`, then F8. The request should be
   refused without any model-generated target or terminal TARGET/YA.
3. Record again, then F7-replace the words with
   \`Cari teks Error di layar\`, F8, and approve TARGET and YA
   **only if you actually want this single local screen scan**.
4. Ask \`Where is the Settings menu?\` to confirm the English
   grounded label and typed permissions.
5. Within the existing 120-second S10.5-A window, test
   \`Cari yang tadi di jendela ini\` for fresh F8/TARGET/YA.
6. Confirm F9/ESC cancellation, and verify that a model proposing
   a different tool category never opens an approval prompt.

The new tests are mocked; the complete updated S10.5-C branch has
**not yet received a live Windows test** from the user.


## S10.5-C2 Hardening — Observed Windows 2026-11-14

The user's latest Windows run after S10.5-C:
- focused unit tests **40/40**, full regression **996 tests, 1 skipped**,
  no failures before these C2 changes;
- synthetic-only STT demonstration **8 pairs**, WER **20%**, CER
  **10.44%**; these are **NOT microphone accuracy**;
- Whisper heard "Cari pack error di layar" and after F8 the program
  printed the generic S10.4 no-proposal message, not the S10.5-C
  guidance. The precise status of the opt-in flag was not printed,
  so a disabled flag is a plausible explanation, **not confirmed**;
- "Cari text error di layar" successfully requested TARGET and YA
  and found four local Tesseract matches. This path must remain intact;
- --init-template created an empty manifest, and immediate --manifest
  execution produced a ValueError traceback because it requires at
  least one manually entered pair.

### New startup clarity status

```text
[Satou] S10.5-C Clarity Guard: AKTIF. Target layar ambigu memerlukan koreksi F7/F9; F8 bukan izin tool.
```

If disabled, voice startup prints NONAKTIF. If the opt-in flag is
true but S10.3/S10.4/F8 prerequisites are false, it prints BELUM AKTIF
and names missing config flag(s). This helps distinguish a disabled
feature from a bad transcript, not automatically infer that code is
broken.

To test without scanning the screen:

1. Edit the private .env, setting
   `SATOU_VOICE_INTENT_CLARITY_GUARD_ENABLED=true` (alongside
   the existing router/confirmation flags), then restart voice mode.
2. **Verify the AKTIF banner.**
3. Speak a harmless sentence, or use F7 to replace it with
   "Cari pack error di layar". Before F8, the transcript review should
   warn about missing/unclear screen labels.
4. Press F8 on that still-ambiguous phrase: **no target proposal**,
   no TARGET/YA prompt, and no screen scan.
5. Repeat and use F7 to enter "Cari text error di layar".
   F8 may propose the literal target "error"; deny TARGET on the
   first pass. Only type both TARGET then YA if a real, local scan is
   specifically desired.

An STT error that becomes a *different, valid-looking word* (Save ->
Safe) is not reliably catchable from the transcript alone. F8 review
is mandatory; **do not claim calibrated voice accuracy** from the guard.

### Guided private transcript-pair entry

To avoid manual JSON edits, the benchmark now accepts
`--append-pair`.
It prompts for an ID, language and **actual words spoken** versus
**Whisper's displayed text**, then validates the manifest and writes
the new sample atomically. It never records audio or calls a model.

```powershell
$manifest = Join-Path $env:TEMP "satou-stt-intent-private.json"

# If the template already exists, SKIP this:
# python -m scripts.benchmark_stt_intents_s10_5 --init-template "$manifest"

python -m scripts.benchmark_stt_intents_s10_5 --append-pair "$manifest"
python -m scripts.benchmark_stt_intents_s10_5 --manifest "$manifest"
```

During --append-pair, type e.g. `mic-01`, `id`,
your own ground-truth sentence and Whisper's exact transcript.
Use safe dummy labels, not private screen contents. The command
does **not** infer/reference the waveform. An empty hypothesis is
permitted when Whisper recognized nothing. IDs must be unique.
Any failed validation leaves the old manifest unchanged. Pressing
Ctrl+C/EOF before saving aborts; no collected data is committed.

Running --manifest on an **empty** template now shows a short,
actionable usage error explaining --append-pair instead of a Python
traceback. The output contains aggregates and sample IDs, not the
raw sentence pairs.

C2 testing:

```powershell
git pull origin feature/s8-3-supertonic-local-backend
python -m py_compile satou/voice/engine.py satou/voice/intent_clarity_s10.py scripts/benchmark_stt_intents_s10_5.py
python -m unittest tests.test_voice_intent_clarity_s10_5 tests.test_voice_structured_router_s10_4 -v
python -m unittest discover -s tests -q
python -m scripts.benchmark_stt_intents_s10_5 --demo
python main.py --voice
```

New code and unit regression changes have been committed, but **not
yet tested on the user's Windows installation** at documentation time.
