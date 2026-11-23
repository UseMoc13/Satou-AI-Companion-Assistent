# S11-C4 — Spoken desktop text answers

In voice + avatar mode, GUI typed questions now use the existing VoiceEngine
TTS path after the full text answer is published. The model runs once.
The configured TTS backend (e.g. local Supertonic) and existing speech cleaner,
voice profile, and cancellation event are reused. No change to tool permissions,
local routing, memory, STT, or the minimal chat layout.

The answer remains visible if ESC interrupts playback or TTS fails. A model
error or empty/cancelled generation is not read aloud. The worker retains the
single turn slot through playback. GUI receives the existing speaking/idle
phase events; a new draft can be typed after the answer arrives, but Enter
while busy keeps the draft instead of sending it. No separate audio engine
or second LLM request. This is full-answer TTS, not token-to-audio streaming.

## Verify on Windows

1. Pull and build the desktop app, then run python main.py --voice --avatar.
2. Ask "halo" via typed chat. Text should appear before audio, then avatar
   enters speaking and returns to idle. Supertonic is used if configured.
3. Ask a clock question and a longer explanation. Both should be read.
4. Press ESC during playback: audio stops, answer stays, next turn works.
5. Type a draft during playback; Enter does not clear it until idle.
6. Check F9/F8 voice conversation and Settings remain functional.
7. Run python -m unittest tests.test_gui_text_chat_s11c -v.
