# Satou v6 S6b — Concise Live Voice Replies (opt-in)

S6a passed 554/554 tests on Windows and the real-microphone trace showed
15–22 seconds for several streamed voice responses, mostly because multiple
Piper audio chunks took several seconds each to play.

S6b reduces **unnecessary answer verbosity at generation time**.
It does **not** cut an already-generated text stream or interrupt audio at a
time threshold, and does not claim to accelerate Piper's speech rate.

## Enable for A/B experiments

```dotenv
SATOU_LLM_STREAMING=true
SATOU_TTS_BACKEND=piper
SATOU_VOICE_CONCISE=true
SATOU_VOICE_CONCISE_MAX_TOKENS=160
SATOU_VOICE_MAX_TOKENS=256
```

S6b.1 safeguard after the first real-world run: when the user explicitly
asks for details (for example `secara detail`, `secara lengkap`,
`step by step`), keep the **normal**
`SATOU_VOICE_MAX_TOKENS` budget instead of applying the 160-token
concise cap. This reduces one source of premature length errors but does
not guarantee completion, and detailed speech may still take many seconds.
The sentence-length guidance remains advisory, not a post-hoc truncation.

The default remains `SATOU_VOICE_CONCISE=false`, so existing behavior
remains unchanged until explicitly enabled. A dedicated instruction
encourages one or two short sentences for casual responses, removes
unnecessary follow-up questions, and preserves explicit user requests
for detailed explanations. Ollama receives
`min(SATOU_VOICE_MAX_TOKENS, SATOU_VOICE_CONCISE_MAX_TOKENS)`
as its output limit; it is still possible for a very long request to hit the
token limit. Ollama's existing length error prevents committing a cut-off
answer as complete, though chunks already spoken cannot be undone.

This stage applies to the **Ollama streaming + Piper** voice path. Direct
shortcuts, cloud responses, and nonstreaming fallback are not constrained
by this output budget. Text chat continues to use `SATOU_MAX_TOKENS`.

## Test

```powershell
git fetch origin
git switch feature/voice-concise-s6b
git pull origin feature/voice-concise-s6b
python -m unittest tests.test_voice_concise_s6b -v
python -m unittest discover -s tests -v
python main.py --voice
```

Compare the **same spoken prompts** with concise mode false and true:
"Hi Satou", "I'm currently playing Hollow Knight", "Apa yang kamu ingat
tentang game yang kusukai?", and an intentionally detailed request such
as "Jelaskan tiga langkah membuat proyek Laravel". Record generated
tokens, Piper chunks, first audio latency, and total voice duration.
Expect reply length to improve on simple chat but no guaranteed speedup
for a fixed-length reply. If a detailed answer ends with a length error,
turn concise off or raise `SATOU_VOICE_CONCISE_MAX_TOKENS` rather than
accepting silent truncation.

## S6b.2 — Counted short answers (experimental)

The first real-voice S6b.1 test completed with 563/563 regression tests
passing. A detailed 144-token answer still occupied 58.53 seconds of
voice output, while a 42-token answer took 17.84 seconds. The short
answer did not clearly separate the requested three benefits.

An additional **prompt-only** hint now recognizes explicit requests for
2–5 benefits/examples/reasons/tips/steps/points and asks Ollama to
give exactly that many short, separately spoken items, without filler.
It does not rewrite generated text, silently correct STT, call another
model or change Piper speed. The heuristic can miss variations of
spoken requests and cannot guarantee the model follows item counts.

After pulling this revision, rerun:
```powershell
python -m unittest tests.test_voice_concise_s6b -v
python -m unittest discover -s tests -v
```
Then compare `Jelaskan 3 manfaat Python secara singkat` against
`Jelaskan 3 manfaat Python secara detail` with concise mode enabled.
Note: 58.53 seconds for requested detail is not a TTS processing
failure—it includes the actual spoken duration.

### Rollback

Set `SATOU_VOICE_CONCISE=false` and restart Satou. S5 language controls
and S6a F8/F9/ESC confirmation remain untouched.

### Still outstanding

- Some recordings produced no transcribed words even with reasonable RMS;
  diagnose VAD / silence independently.
- F7 keyboard transcript editor.
- Tool actions from voice need an explicit, secure intent path and approval.
- Fact/memory grounding requires separate corrections. Shorter replies do
  not make unsupported claims true.
