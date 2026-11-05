# Satou Voice v3.3 — Minor STT and greeting corrections

## What changed

The recording pipeline remains Fast-Whisper base CPU int8, Whisper beam size 5,
Piper CPU cached, and Ollama Qwen3.5 2B. No GPU allocation changes.

- A narrowly scoped, optional post-transcription correction handles exact
  common Indonesian phrases such as `para kanalkan dirimu` →
  `perkenalkan dirimu`.
- When a correction applies, the console shows **original** and **corrected**
  transcript. Nothing is hidden and spoken text still goes only to AI chat,
  never to executable slash commands.
- Persona instructions favor Indonesian-only, single-sentence greetings and
  concise answers; no random time-based greetings or unrequested English.

## Setup

```powershell
git switch develop
git pull origin develop
python -m unittest discover -s tests -v
python main.py --voice
```

Optional `.env`:

```dotenv
SATOU_STT_PHRASE_CORRECTION=true
```

To disable any automatic phrase rewriting:

```dotenv
SATOU_STT_PHRASE_CORRECTION=false
```

## Accuracy limitations

The actual recorder signal was healthy in the most recent sample
(RMS 0.062, peak 0.349). The error is a *linguistic recognition* mistake,
not necessarily a quiet microphone. Raising mic gain more may increase noise.
A log-probability of -0.80 does not, by itself, imply a transcript is invalid.
The `SATOU_STT_MIN_LOGPROB=-1.2` cutoff is only a heuristic.

Do not maintain a large list of forced word replacements. For meaningful
improvement across general Indonesian conversation, conduct an A/B trial:

1. Save five typical sentences and their manually verified reference text.
2. Test `SATOU_STT_MODEL=base`, record results, and measure STT time.
3. Switch to `SATOU_STT_MODEL=small` on CPU and repeat the same phrases.
4. Compare word error rate, latency, and frequency of hallucinations.
5. Keep whichever setting matches user needs. First load of small may require
   an internet download; don't change RTX 3050 allocation by default.

Other fixes (emoji suppression for Piper, cached voice, streaming chunks) remain
in effect.
