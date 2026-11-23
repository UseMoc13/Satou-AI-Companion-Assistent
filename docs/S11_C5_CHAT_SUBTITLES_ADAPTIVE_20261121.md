# S11-C5 — Shared voice subtitles and adaptive chat

## Chat settings
- **Instant saat suara mulai** (default): full generated answer displayed when playback starts; live microphone streams show available spoken chunks until final.
- **Sinkron suara**: subtitle follows actual audio chunk boundaries when Piper/Supertonic live playback is enabled; non-streaming output uses adjustable approximate grapheme rate, not forced alignment. Final raw answer is restored at idle.
- **Typewriter**: gradual Unicode character reveal at configured speed from audio start, with final answer restored at idle; not phoneme-level timing.
- **Setelah suara selesai**: reveal final answer at idle, including after ESC or TTS failure.
- **Langsung saat teks tersedia**: old immediate display.
- Fixed: width and height manual, drag window border/corners. Adaptive: width manual, height follows contents with working-area cap; Show All uses fixed height with scrollbar.
- Auto-open on F9 is optional, passive (no input focus stealing). F7/F8/ESC still work in terminal. Preview is not an accepted question; only ordinary accepted voice Q&A enters history. Tool outputs remain terminal-only.
- Settings > Chat > Apply updates locally without Python restart. Preferences only in workspace/avatar/chat-preferences.json. Chat history remains in RAM.
- Typed answers use configured live Supertonic/Piper TTS on the already-generated answer when enabled; no extra inference. Other backends keep existing speak path.

## Manual test
1. Pull/build, run voice + avatar, open Settings > Chat. Try each reveal mode on short and long typed answers.
2. F9 opens chat, record and stop, verify transcript and voice answer in shared history. Exercise F7 correction and F8 acceptance, ESC cancel during confirmation/response.
3. Confirm ESC during TTS retains finished typed text; aborted live answer marked incomplete.
4. Drag borders in fixed mode, choose adaptive and test short/long answer and Show All.
5. Restart and check preferences persistence. Toggle auto-open off and verify manual opening still shows voice history.
6. Run GUI text unit tests, desktop smoke checks and full suite. Real Windows playback/resize requires manual validation.
