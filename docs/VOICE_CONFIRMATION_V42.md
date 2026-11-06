# Satou Voice Reliability v4.2 — Confirm or Re-record

Voice mode now has a **conservative confidence gate** after faster-whisper
transcription and before Ollama. All existing Qwen3.5/Piper streaming,
model caching, tool permission, and GPU/CPU defaults stay unchanged.

## Usage (Windows)

```powershell
git switch develop
git pull origin develop
python -m unittest discover -s tests -v
python main.py --voice
```

Normal, high-confidence speech flows straight to Qwen3.5 as before.
On a suspicious transcription, the terminal shows:

```text
Kamu (mic) > Kelaskan 3.4R menggunakan Python.
[Satou] Aku menangkap: "Kelaskan 3.4R menggunakan Python." Apakah benar?
        Tekan F8 untuk mengonfirmasi, F9 untuk merekam ulang,
        atau ESC untuk membatalkan.
```

- **F8**: accept exactly the displayed transcript, then process it once.
- **F9**: discard the pending transcript and start a fresh microphone recording.
  Press F9 again to submit the new recording as usual.
- **ESC**: discard the transcript and return to idle.
- When no confirmation is required, F9/ESC behavior is unchanged.
- Confirmation is shown **in terminal only** for this first milestone:
  the prompt is not yet read aloud by Piper. This avoids overlapping
  confirmation speech and normal streamed speech while changing states.

Nothing awaiting confirmation is sent to `Assistant.reply` or
`reply_stream`, or saved as conversation history. Speech still cannot
invoke PC actions, and F8 is deliberately a separate physical key rather
than accepting voice-detected "yes".

## Settings

Add to your existing `.env`:

```dotenv
SATOU_VOICE_CONFIRMATION=true
SATOU_VOICE_CONFIRM_LOGPROB=-0.85
SATOU_STT_MIN_LOGPROB=-1.2
```

These are independent thresholds. With confirmation enabled, lower-quality
but nonempty transcripts that would previously be discarded at the STT
cutoff can instead be reviewed before proceeding.

Confidence is based on Whisper's average log probability, **not** a
calibrated correctness probability. Ambiguous sentences may slip through
even with a high score, and correctly transcribed technical terms may
occasionally trigger a confirmation.

To request confirmation more often, use `-0.70`; to ask less often,
use `-1.00`. Begin with `-0.85` and observe the actual behavior before
making adjustments. If you don't want confirmation, set
`SATOU_VOICE_CONFIRMATION=false` to use the original STT rejection path.

## Security and regression tests

The additional tests cover:
- Clear speech accepted automatically
- Uncertain speech withheld from AI
- F8 confirmation processed exactly once
- F9 retry and ESC discard
- Stale worker events not resetting a new turn
- No unintended AI invocation from unconfirmed text

The previous **100/100 tests passed** on Windows for AI Core v4.1.1.
Ten additional offline tests are included here; **110 tests expected**
pending validation on the user's Windows PC.

## Next steps

After these tests, add optional spoken confirmation via a dedicated,
interruptible prompt channel (to avoid overlapping Piper playback).
Then extend the tool permission pipeline to voice only after reliable
confirmation and user-initiated authorization are verified.
