# S6g.4 — Clock intent after STT typo; topic-specific voice guidance

## Observed Windows behavior (Nov 10, 2026)
- The S6g.3 branch passed 607/607 tests, `pip check` clean.
- STT produced `Jam terapa sekarang ya?` for an intended clock question.
- Existing deterministic clock parser rejected it and passed it to Qwen, which
  incorrectly claimed it could not read local time and mentioned sleep.
- A subsequent `Sekarang jam berapa?` correctly took the local clock shortcut.
- For a sleep question, STT rendered `Normalnya orang tidur jamra, Pak.`.
  The model still produced an appropriate but imperfect answer.
- `Apa itu JavaScript?` was clear but too lengthy in audio.

## Minimal code changes
1. Only the *standalone clock question pattern* recognizes the observed typo
   `jam terapa`, plus polite trailing `ya`; it does not rewrite the
   actual transcript and cannot intercept longer questions about other topics.
2. Voice-specific sleep advice from S6g.3 is no longer placed in every
   local voice prompt. It is included **only** when the current user text
   explicitly mentions `tidur`, `sleep`, or `bedtime`.
3. No STT model, auto language mode, voice confirmation policy, tools,
   workspace, memory, TTS output processing, or system clock source changed.

Important: this deliberately does not auto-correct `jamra` or general typos.
The sleep guidance remains prompt-level advice, not verified medical guidance.
The model may still make errors; a recognized clock intent uses deterministic
local time instead of an LLM.

## Windows verification
```powershell
git fetch origin
git switch fix/voice-clock-typo-and-topic-s6g4
git pull origin fix/voice-clock-typo-and-topic-s6g4
.\.venv\Scripts\Activate.ps1
python -m pip check
python -m unittest tests.test_voice_clock_topic_s6g4 -v
python -m unittest tests.test_voice_natural_response_s6g3 -v
python -m unittest discover -s tests -v
python main.py --voice
```

Test ordinary voice questions: `Jam berapa sekarang ya?`,
`Sekarang jam berapa?`, `Normalnya orang tidur jam berapa?`,
`Apa itu JavaScript?` and `Halo Satou`. For the observed STT typo,
run the deterministic function directly:

```powershell
python -c "from satou.tools.clock import local_clock_reply; print(local_clock_reply('Jam terapa sekarang ya?'))"
```

Expected: the first two and the typo shortcut report local computer time
without Ollama token-generation metrics; sleep and JavaScript should not
be misrouted to the clock. Do not share `.env`, private voice WAVs,
or raw personal memory.

Draft stacked on PR #64. Not merged and not yet run on the user's Windows PC.
