# Satou S6g.3 — Natural Voice Response Guidance

## Why this change

Live Windows voice run after S6g.2 confirmed that short greetings can be
answered without F8 and Whisper/Piper/Ollama work. However the reply to
"Normalnya orang tidur jam berapa?" sounded unnatural ("orang mengantar
tidur") and presented a generic bedtime window as a universal norm.

A separate observed STT limitation is that a short Indonesian "Halo"
may decode to "Hello" or "Alo". Language detection scores on single-word
utterances cannot certify correct transcription.

## Implementation

- Add `VOICE_NATURALNESS_RULE` for **streaming voice responses only**. The
  guidance requests clear, natural, concise phrasing and warns against
  inventing universal timing recommendations for daily routines.
- Keep existing concise-mode toggle and token budgets unchanged. The extra
  guidance applies with or without `SATOU_VOICE_CONCISE=true`.
- The original transcript still reaches the model verbatim. In particular,
  this change **does not rewrite** `Hello`, `Halo`, or `Alo`; a one-word
  utterance does not provide enough evidence to infer the intended language.
- All confirmation gates, F7/F8/ESC, permission rules, memory and PC tool
  restrictions remain unchanged.
- Add four offline tests checking injected guidance, concise budget,
  preservation of user text and unchanged stream output.

**This is prompt guidance, not a deterministic fact-checker or a verified
improvement in response accuracy.** Evaluate quality with repeated real
prompts before judging success.

## Windows verification

```powershell
git fetch origin
git switch feature/voice-natural-response-s6g3
git pull origin feature/voice-natural-response-s6g3
.\.venv\Scripts\Activate.ps1
python -m pip check
python -m unittest tests.test_voice_natural_response_s6g3 -v
python -m unittest discover -s tests -v
python main.py --voice
```

Use the same spoken tests before and after:
1. "Halo Satou" — distinguish STT text from appropriateness of reply.
2. "Normalnya orang tidur jam berapa?" — evaluate naturalness and avoidance
   of one universal bedtime.
3. "Apa itu JavaScript?" — verify clear, short explanation.
4. "Jelaskan tiga manfaat Python secara detail" — ensure explicit detailed
   requests remain respected, especially with concise mode opted in.

Record only durations and qualitative observations when sharing diagnostics;
private raw audio and `.env` should stay local. If a transcript is wrong,
use F7 or F9 rather than treating a fluent LLM reply as proof of correct STT.

Stacked on S6g.0 (PR #63). Do not merge until Windows tests and voice
smoke test are reviewed.
