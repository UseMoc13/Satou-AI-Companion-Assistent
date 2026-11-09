# Satou v5.17-E5g-d1 — Show Answer Text After ESC

**2026-11-09 | Draft stacked on PR #46 | No new models or TTS | Default OFF**

## Owner Windows evidence

- Owner tested E5g-d0: **23/23 focused tests OK** and **1,659 full-suite tests, OK (skipped=6)**.
- Voice test validated F7 typed correction, F8 acceptance, F9 re-recording, and ESC during Piper playback.
- In the final turn, Ollama finished generation before ESC (`Ollama streaming complete: 6.44s, output=59 tokens`), but only **1 of 3** queued TTS chunks played and no answer text appeared. Existing `VoiceEngine` prints the raw answer only when `result['complete']` is True, while `speak_token_stream` marks the response incomplete when audio playback is interrupted.
- Owner requests that pressing ESC to skip the rest of Satou's speech leaves the answer text visible in the Windows terminal.

## New feature

```dotenv
SATOU_VOICE_SHOW_INTERRUPTED_TEXT=false
```

Set `SATOU_VOICE_SHOW_INTERRUPTED_TEXT=true` for a voluntary user-initiated voice session. The flag is read only at startup and does not affect CLI text chats.

- **ESC before LLM has emitted any text:** no fabricated answer shown.
- **ESC after part of LLM text:** terminal displays `Satou [teks parsial; respons dibatalkan] > ...` using only model tokens actually received.
- **ESC after LLM completed but before Piper playback completed:** terminal displays `Satou [teks lengkap; audio dihentikan] > ...`. The system distinguishes completion of text generation from completion of audio playback; it does not claim that the audio finished.
- **Normal voice completion:** exactly the existing `Satou [stream] > ...` output, without duplication.
- **ESC during mic recording or STT confirmation:** preserves the existing discard behavior; it does **not** forward the unconfirmed transcript or display an invented LLM answer.
- **Nonstreaming TTS:** the complete text was already printed before `_speak`; its current behavior stays unchanged.

The preview is terminal-only and is bounded to 4,000 visible response characters (8,000-character input scan). Terminal control and bidi-format characters are stripped from the output. It does not call the model again, resume playback, start a new speech synthesis job, write a lexicon, save a file, or add a new history-commit operation. Note that the **existing assistant streaming implementation** independently controls its normal conversation history, which this PR does not rewrite.

**Privacy:** text shown on the local terminal may contain sensitive content. Screenshots or shared logs should be reviewed. The optional flag remains OFF by default.

## Offline Windows tests

```powershell
git fetch origin
git switch --track origin/feature/v5-17-e5gd1-interrupted-voice-text
python -m unittest discover -s tests -p "test_v517_e5gd1_interrupted_voice_text.py" -v
python -m unittest discover -s tests -v
```

Adds **15 offline tests**; expected total **1,674** (previous 1,659, with six Windows symlink skips). This is **not yet tested on the owner's Windows machine**. Tests cover sanitization, bounded output, partial-vs-finished generation, first-chunk ESC, final-playback ESC, default-OFF behavior, no duplicate normal answer and confirmation cancellation.

## Optional user-triggered voice smoke

After tests pass:

```powershell
$env:SATOU_VOICE_SHOW_INTERRUPTED_TEXT="true"
$env:SATOU_VOICE_CONFIRMATION="true"
$env:SATOU_VOICE_TYPED_CORRECTION_ENABLED="true"
$env:SATOU_VOICE_REVIEW_ALL="true"
$env:SATOU_PIPER_SPEED="0.85"
python main.py --voice
```

Ask a benign short question, confirm with F8 or F7+Enter, wait until Satou starts speaking and press ESC. The synthesized WAV should stop; only the already-generated answer should appear in the terminal, labeled clearly as full or partial. If ESC occurs before any model token, there is nothing to show. Avoid sharing voice logs that contain private questions.

To return to the old behavior: unset the temporary environment variable or set `SATOU_VOICE_SHOW_INTERRUPTED_TEXT=false` and restart voice mode. No private `.env` modification is performed by this PR.

## Acceptance gates

- [ ] Fifteen E5g-d1 offline tests pass on Windows.
- [ ] Full repository regression passes.
- [ ] ESC stops further TTS while preserving only already-generated text.
- [ ] Full vs partial labels are accurate; no made-up completion.
- [ ] Flag OFF is backward-compatible; normal completed answer printed once.
- [ ] No new model, network call, file/lexicon write, or side-effect.
- [ ] Draft remains unmerged without owner approval.

## Next

Continue the separate E5g-d1 contextual STT / E5g-e verified vocabulary design once this text-visibility refinement passes. Neither lexical learning nor a speech accuracy guarantee is introduced here.