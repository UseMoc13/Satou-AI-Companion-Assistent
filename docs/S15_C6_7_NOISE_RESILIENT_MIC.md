# S15-C6.7 — Noise-resilient GUI Mic speech gating

**Active branch:** `feature/s15-c6-7-noise-resilient-mic-silence`  
**Base:** `feature/s15-c6-6-mic-silence-bubble-chat-position`  
**Reason:** Owner reported that Capri's hover Mic did not stop automatically when **fans, traffic and other outside sounds** remained audible. C6.6 only checked `RMS >= 460`, so sustained environmental audio could be misclassified as voice.

## Implemented scope

This is a narrow **local audio-detection fix** only, with no new microphone device, model/provider, STT/TTS engine, network endpoint or tool permissions.

`satou/voice/mic_silence_policy.py` now uses multiple inexpensive audio features for Capri GUI-Mic captures:

- **First 0.48 seconds:** establish a moving local background noise floor (helps with fans or road rumble already audible when the mic opens).
- **Relative level:** candidate speech needs RMS above a dynamic threshold (`max(460, noise_floor * 1.85)`) rather than merely exceeding an absolute loudness threshold.
- **Frequency distribution:** reject prominent sub-180Hz engine/traffic rumble and broad high-frequency hiss by requiring at least **60% spectral power between 180 and 3400 Hz**. A spectral-flatness check supplements this.
- **Temporal modulation:** several adjacent 2048-sample / 16kHz PCM blocks must have natural variation in recent loudness or speech-band distribution. A fixed fan/motor tone inside the speech band should not count merely because it is loud. The evidence window is sliding so an initial transient cannot permanently keep Mic alive.
- **Adaptive floor:** slowly follow ordinary ambient drift and stationary noise changes without counting every burst as a new word.
- **Deadlines:** preserve C6.6's **3 seconds quiet after actual speech** `→ submit` and **8 seconds with no confirmed speech** `→ discard`. Add a **20-second maximum for GUI Mic** regardless of noise. If credible speech was detected before 20 seconds, stop and process; otherwise discard.
- **Driver callback failure:** the existing VoiceEngine main event loop polls the same deadlines after a 100ms event-queue timeout, so even if a driver stops delivering audio frames, the Gui Mic cannot stay in recording indefinitely. The PortAudio callback still only captures PCM and queues an event; it NEVER stops the stream, invokes Whisper/AI, or touches tools itself.

Python keeps the same authoritative `VoiceEngine._stop_recording(discard=...)` path and checks the specific matching policy object, so stale silence events from a previous recording cannot affect a new capture. Keyboard F9 remains **manual**; these automatic rules apply only to **Capri hover Mic** sessions. The small timer, voice bubble, Chat/All Chat position and C5.7/C6.2.2 styling remain unchanged.

### Detection limitations and privacy

This is a CPU-light **heuristic**, not a trained speaker-recognition system. It can distinguish common traffic rumble, fan tones and broadband hiss from speech-like local signals, but **cannot reliably separate a nearby person's speech from actual human speech on a television or outside**, nor can it guarantee very soft/short user speech will be accepted. Lowering Mic distance, choosing a directional microphone, or reducing the OS input gain for noisy environments can help. A later configurable sensitivity or optional offline VAD can be considered after owner tests.

No sound is sent outside the existing audio path; detection processes the same PCM bytes already inside Python. No cloud speech-classifier service is enabled.

## Files changed

- `satou/voice/mic_silence_policy.py`: FFT band filtering with NumPy already present in `requirements-voice.txt`, local calibration, sliding temporal voice evidence and 20-second hard deadline.
- `satou/voice/engine.py`: replace RMS-only callback call with `policy.observe_pcm(now,chunk)`, conservatively fail closed if feature extraction raises, and poll the deadline from the main event loop if the audio callback stalls.
- `tests/test_s15_c6_7_noise_resilient_mic.py` (new): offline deterministic PCM simulations of heavy traffic, static fan, broadband hiss, near-field speech over traffic, silence after speech, empty PCM, and hard/driver-stall deadlines.
- `tests/test_s15_c6_6_mic_silence.py`: keep the previous callback/queue regression by mocking only the speech-feature result; new C6.7 tests cover real feature math.
- Updated S15 roadmap and status documentation.

## Owner Windows acceptance

Before switching, inspect `git status --short --branch`. **Preserve all local untracked files**, including `.env.backup` and avatar settings, and never use `git clean -fd` or `git reset --hard`. Settings recovery: [S15_C5_7_ACCEPTED_BASELINE_RECOVERY.md](S15_C5_7_ACCEPTED_BASELINE_RECOVERY.md).

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s15-c6-7-noise-resilient-mic-silence

python -m unittest discover -s tests -p "test_s15_c6_7_noise_resilient_mic.py" -v
python -m unittest discover -s tests -p "test_s15_c6_6_mic_silence.py" -v
python -m unittest discover -s tests -p "test_s15_c6_5_mic_voice_bridge.py" -v
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

Manual checks:

1. **No talking, ongoing ambient noise:** enable Capri hover Mic beside your normal fan/traffic; without talking, the Mic timer should stop at about **8 seconds**, return to idle and **NOT** send a question to AI or display an old bubble.
2. **Speech over noise:** begin Mic recording, speak a normal question clearly (ideally after the short half-second calibration), then stop talking. The background noise should NOT keep the timer running; it should stop about **3 seconds after the last accepted speech**. Confirm the real question and reply appear in Chat/All Chat and the answer appears in the existing bubble.
3. **Sudden vehicle outside:** while the Mic is recording, let ambient sound rise/fall; verify traffic does not repeatedly reset the countdown. If speech-like environmental sound fools the heuristic, the **20-second hard cutoff must still end recording**. This does NOT guarantee it will always discard noise; Whisper's existing VAD/transcription gate remains authoritative for empty transcripts.
4. **Keyboard F9:** record for over 8/20 seconds (subject to the existing overall voice max) without these new GUI-only timeouts, and use F9/ESC manually as before.
5. Verify tool permissions, voice confirmation F8/F7, 00:00 timer, bubble expand/tail, KAMU/CAPRI Chat and All Chat Single/Semua, top-pinned Chat position, C6.2.2 resize/repaint and themes without regressions.
6. Try both normal speaking distance and softer voice. If your speech is repeatedly rejected, collect **only non-sensitive console logs** and the observed noise conditions; do not share recordings, keys, or private environment values.

**Validation status at commit:** GitHub source updates and dedicated offline test code have been authored. A lightweight local synthetic numerical sanity check of the feature thresholds (traffic/fan/hiss versus constructed voice) produced the intended timeout outcomes, but **the actual full repository test suite, native Windows build and hardware acceptance have not yet been run in this environment**. Do not attribute older successful smoke counts to C6.7.

## Follow-up (after acceptance)

If real microphone noise continues to be problematic, implement an **adjustable noise sensitivity / silence timeout** in Capri-exclusive Settings or an **optional offline WebRTC/Silero VAD**, keeping CPU/GPU/memory constraints and explicit permission gates. Never switch Groq/Ollama or model routing as part of Mic calibration.
