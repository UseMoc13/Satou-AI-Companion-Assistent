# Satou AI Response Quality — v3.4.1

This update is about **response correctness**, not voice recognition speed.
The user has confirmed that streaming Ollama tokens concurrently with Piper
speech works on Windows 11 (69/69 offline tests).

## What changed

- The exact Indonesian arithmetic question "Berapa satu ditambah dua puluh?"
  is now solved locally: **1 + 20 = 21**, rather than passing an elementary
  arithmetic expression to a small language model. This is a narrow, offline,
  read-only rule for unambiguous +, -, x expressions with numbers 0–999.
  General math questions still go to the model.
- `SATOU_VOICE_MAX_TOKENS` controls the **streaming voice response**
  independently of the `SATOU_MAX_TOKENS` text-chat budget. Default: 256
  voice tokens, 128 text tokens. Previously a 3-item Python answer stopped
  at exactly 128 tokens, leaving a dangling "Apakah".
- Ollama streaming reports a clear error when `done_reason=length`. Such a
  response is **not committed as a complete reply** to conversation memory.
  Audio chunks already spoken before the detection cannot be retracted.
- Persona now distinguishes Satou from the user, keeps direct self-introductions
  concise, and aims for exactly the requested number of list items.
- The terminal now renders a newline rather than a literal `\\n` before
  `Satou [stream] >`.
- Whisper/Piper CPU settings, GPU context, and clock handling are unchanged.

## Update and test

```powershell
cd C:\Users\William\Desktop\Satou-AI-Companion-Assistent
git switch develop
git pull origin develop
python -m unittest discover -s tests -v
python main.py --voice
```

Your existing `.env` is never overwritten by `git pull`. Add:

```dotenv
SATOU_LLM_STREAMING=true
SATOU_VOICE_MAX_TOKENS=256
SATOU_MAX_TOKENS=128
SATOU_PROFILE=true
```

For a longer technical explanation, you may test
`SATOU_VOICE_MAX_TOKENS=320`, at the cost of longer generation,
playback, and more chance of unnecessary verbosity. Avoid increasing
`SATOU_NUM_CTX=4096` just for this: context and output budget are
different settings and changing context can trigger a model reload.

Suggested voice tests:

1. "Berapa satu ditambah dua puluh?" → `Satou [stream] > 1 + 20 = 21.`
2. "Perkenalkan dirimu." → Satou introduces itself in one or two sentences.
3. "Jelaskan tiga manfaat Python untuk pemula." → ideally three short
   points without being cut off at the old 128-token budget.

### Rollback

`SATOU_LLM_STREAMING=false` restores the v3 full-response TTS path.
The local arithmetic shortcut applies in both text and voice modes.
To return to 128 tokens for live voice, set `SATOU_VOICE_MAX_TOKENS=128`
(the old issue may recur).

## Remaining limitations

- The on-device 2B language model can still make mistakes on open-ended
  reasoning; deterministic arithmetic only handles small explicitly matched
  expressions.
- Streaming may pronounce part of a response before Ollama reports
  `done_reason=length`. The error prevents storing a partial response as
  complete, but it cannot unspeak already played audio.
- Occasional STT misrecognition remains possible; no aggressive word-replacement
  rules were introduced.
- System clock and time-zone tool expansion is deferred to future AI Tool
  Calling development, as requested.
