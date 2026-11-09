# Satou v5.17-E5g-b — Voice Pace and Local English Pronunciation (Draft)

**2026-11-09 | No cloud | No model download | Backwards-compatible defaults**

## Why the roadmap changed

The owner tested E5g-a on Windows:
- 20/20 focused tests OK, full 1,622 tests OK (6 Windows symlink skips),
  and successful visual-only voice progress with ESC interruption.
- Three real Qwen3.5 4B voice turns began playback (callback, not
  acoustic measurement) in **4.76s, 3.72s, 4.56s** after streaming
  started, and the owner describes current latency/loading as
  *comfortable*. More first-audio work is **not** the priority.
- Owner's direct feedback is to **increase speaking pace** and fix
  English speech pronounced as Indonesian. The STT `jafah`
  transcription is a **separate Whisper input issue** and must
  not be confused with output TTS pronunciation.

E5g-b changes focus from latency to speech quality.

## What is already available: Piper speech tempo

`SATOU_PIPER_SPEED` already flows into all Piper synthesis
paths via `SynthesisConfig(length_scale=...)`.

**IMPORTANT:** The name is misleading: this value is the *phoneme
length scale*, NOT a conventional playback speed multiplier.

| Value | Relative voice pacing |
|---|---|
| 1.00 | Original tempo; unchanged default |
| 0.90 | Slightly faster (recommended first trial) |
| 0.85 | Faster; judge intelligibility, especially technical terms |
| 1.10 | Slower, NOT faster |

Only the previously-supported **0.7–1.5** range is accepted.
Do not use `1.15` to speed up speech; that slows it down.
No audio resampling, additional inference model, or pitch
shifting is introduced. Spoken duration depends on the voice,
punctuation and generated text, so percentages are approximate.

Try temporarily in PowerShell:

```powershell
$env:SATOU_PIPER_SPEED="0.90"
python main.py --voice
```

The setting applies to every Piper chunk. Leave the private
`.env` unchanged until a comfortable tempo is confirmed.

## English pronunciation: clear limitations

The existing `SATOU_PIPER_MODEL` selects a *single* Piper voice,
typically an Indonesian (id_ID) voice. Changing `length_scale`
does not switch its phoneme/language inventory. A genuine
English voice is needed to speak whole English phrases with
English-model pronunciation.

This PR provides a **separate explicitly opted-in local**
English Piper model:

```dotenv
SATOU_PIPER_ENGLISH_ENABLED=false
SATOU_PIPER_ENGLISH_MODEL=
```

If the user already has a compatible **English** (en_US/en_GB)
Piper `.onnx` model **and matching `.onnx.json`**, it can be
selected locally. No model discovery, download, cloud fallback,
installation, screen access, microphone activation or new LLM.

When explicitly ON *and* both English model files exist:
- **Indonesian is still primary**. A phrase containing
  Indonesian function words stays on the original Piper voice,
  including `Python dan Java berbeda`.
- **Clearly English complete phrases** with several high-
  confidence English words (`Python is a programming language.`)
  go to a **separately cached CPU Piper voice**, loaded only
  on the first eligible English chunk. The Indonesian voice
  remains loaded and is not replaced.
- Ambiguous short text, lone English technical terms,
  non-English foreign languages, non-string/unbounded texts,
  or missing/invalid English voice models remain on the
  primary Indonesian voice.
- If the English model cannot load, it fails back to the
  primary voice for the current session, without revealing
  private filesystem paths.
- The existing TTS streamer/chunked pipeline controls
  playback ordering, microphone permissions and ESC;
  this adapter only changes which local synthesizer creates
  WAV for each whole phrase.
- Both voices receive the same `SATOU_PIPER_SPEED` value.
  There is **no per-language tempo auto-adjustment**.

**Not solved by E5g-b:** Native pronunciation for a single
English word *inside an otherwise Indonesian phrase*,
smooth cross-voice timbre and accent matching, or generalized
code-switching among all languages. Sentence-level switching
may have audible timbre changes between voices. Avoid falsely
promising native bilingual speech from a monolingual Piper
voice. A separately evaluated multilingual TTS backend may
be a future E5g-c stage, not activated by this feature.

## Windows tests and optional real voice check

Focused **14 new mocked tests** are fully offline and need
**no real English model**:

```powershell
git fetch origin
git switch --track origin/feature/v5-17-e5gb-voice-pace-language
python -m unittest discover -s tests -p "test_v517_e5gb_voice_quality.py" -v
python -m unittest discover -s tests -v
```

Expected based on owner's previous run: 14 focused, around
**1,636** full tests (previous 1,622) with approximately 6
Windows symbolic link skips. These have **not** yet been
executed on the owner's hardware.

After tests pass, first try **only** the faster Indonesian
voice with an unchanged, real user-initiated prompt:

```powershell
$env:SATOU_PIPER_SPEED="0.90"
$env:SATOU_PIPER_ENGLISH_ENABLED="false"
$env:SATOU_NRO_LATENCY_MODE="silent"
$env:SATOU_NRO_LIVE_VISUAL_ENABLED="true"
$env:SATOU_SINGLE_PRIMARY_ENABLED="true"
$env:SATOU_E5_MULTIMODEL_ENABLED="false"
$env:SATOU_MODEL_CHAT="qwen3.5:4b-q4_K_M"
$env:SATOU_PIPER_PRIME_ENABLED="false"
python main.py --voice
```

Compare voice intelligibility and total audio playback duration,
**not** the LLM's first-token latency. If 0.90 is still too slow,
test **0.85**; don't assume faster is always clearer.

Only if an **existing, trusted** English voice is manually
available, opt into the second stage by setting a real local
model path (illustrative path only):

```powershell
$env:SATOU_PIPER_ENGLISH_ENABLED="true"
$env:SATOU_PIPER_ENGLISH_MODEL="C:\\voices\\<your-en-voice>.onnx"
python main.py --voice
```

The startup message reports whether the local English model
files are available, without printing a private file path.
Test two distinct, non-sensitive prompts: one that makes
the model answer in Indonesian containing technical English
names, and one explicitly requesting an English explanation.
The latter should produce clearly English *sentences* for the
conservative language router to use English Piper.
A missing voice file means primary Indonesian continues to
work. No silent model downloads occur.

**Rollback:** stop the voice process and unset the temporary
PowerShell environment overrides, or set
`SATOU_PIPER_ENGLISH_ENABLED=false` and
`SATOU_PIPER_SPEED=1.0`. Neither the user's private `.env`
nor `develop` is changed by this Draft PR.

## Acceptance gates

- [ ] 14 focused offline tests pass.
- [ ] Full regression passes, especially Piper, live streaming,
      ESC and E5g-a voice progress.
- [ ] Default OFF preserves original model, voice, and response.
- [ ] `0.90` demonstrably produces a comfortable faster tempo
      on a real voice sample (user subjective review).
- [ ] Optional local English voice uses correct model for full
      English sentences, never downloads or contacts cloud.
- [ ] Indonesian phrases/technical names remain unmodified by
      the optional English-language router.
- [ ] PR stays DRAFT; no merge until explicit user approval.

### Next focus

Based on user preference, **do not resume first-audio
micro-optimizations** unless new UX evidence warrants them.
The subsequent E5g-c evaluation should compare sentence-
level voice switching against a truly bilingual multilingual
local TTS voice when available, using the user's own
intelligibility and naturalness judgments. In a separate
STT task, improve the recognition of technical names
(`Java`, `JavaScript`) without silently rewriting arbitrary
user transcripts.
