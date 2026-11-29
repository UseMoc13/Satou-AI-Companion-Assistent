# H39-NE1F.3 — Capri Emotional Voice Delivery (without new expression sprites)

Date: 2026-11-29 (Asia/Jakarta)
Branch: `feature/h39-ne1f3-capri-emotional-voice`
Base: `feature/h39-ne1f2-avatar-presence-dialogue`
Status: implementation (Python + Windows Voice Settings) committed; targeted offline CI is tracked separately; owner audible acceptance pending.

## User decision / dependency

The owner explicitly deferred Emotion & Expression Engine because usable facial/body expression assets are incomplete. **Do not generate placeholder sprites, add emotion-to-sprite triggers, or change pose physics.** Work first on voice delivery through the existing Supertonic / Capri text and F9 pipelines.

The ONNX Supertonic worker actually accepts **text, language, style preset, inference steps and speed (0.7..1.5)**. It does not expose a reliable independent happiness/sadness/emotion embedding, pitch contour or neural prosody control through this repository. The first milestone is therefore deliberately **tempo-based emotional delivery**, not a claim of full human-like emotional synthesis.

## Implementation

- New `satou/voice/emotional_delivery_h39ne1f3.py` chooses one bounded cue from the latest accepted user utterance **locally only**:
  - `gentle` (slightly slower): user states sadness/anxiety/exhaustion;
  - `bright` (slightly faster): user celebrates an achievement;
  - `playful` (slightly faster): casual greeting, boredom, game/joke;
  - `reflective` (slightly slower): evaluation/criticism/explanation;
  - `neutral`: all other text, including code, multiline, quoted and overly long input.
  The classification is a lightweight *linguistic heuristic*, not a mental-health, psychological or truth assessment.
- Configuration `SATOU_CAPRI_EMOTIONAL_VOICE_MODE=off|subtle|expressive` via `.env`; **default `subtle` for Capri only**. Reboot Capri after editing.
  - `off`: no changes to Supertonic speed.
  - `subtle`: gentle ×0.97, bright ×1.03, playful ×1.025, reflective ×0.985.
  - `expressive`: gentle ×0.94, bright ×1.07, playful ×1.055, reflective ×0.965.
  - Final speed is clamped to the actual backend range **0.7–1.5**. Invalid modes/values fail closed to original settings. `SATOU_SUPERTONIC_SPEED` remains the baseline.
- VoiceEngine now uses an **immutable per-turn settings overlay** for already-generated Capri GUI chat responses, both streamed and non-streamed Supertonic paths, and for existing F9 voice-answer Supertonic streams / non-stream responses.
- No extra LLM request, change to Groq data, speech text, memory, file/screen access, character switching, or tool permissions. All accepted user text is handled locally for deciding pace; no raw text/mood is logged or sent.
- Other characters (Satou), other TTS backends, and spoken system approval/confirmation prompts retain their previous behavior.
- The existing Supertonic style chain (saved voice style, layers, volume, silence guard, queue/playback) remains intact. Only the supported synthesis speed argument is varied. No experimental DSP pitch-shift, auto emotion model, asset dependency, or hidden microphone processing.
- Existing profile console may print only the **fixed enum** `[H39-NE1F3] Capri speech delivery cue=gentle` (never a private sentence).

## Native Settings integration

- In Capri desktop open **Settings → Voice → Capri · Emotional Voice Delivery**.
  Choose `off`, `subtle` (default), or `expressive`; click the page's
  normal Save button. Restart `.\\Start-Capri-Full.cmd` to apply the saved
  value. No direct `.env` editing is necessary.
- The native UI writes only the validated allowlisted key
  `SATOU_CAPRI_EMOTIONAL_VOICE_MODE`, with SafeEnvSettings default
  `subtle` and the same three accepted values. This is **not** a cloud,
  microphone, file access or memory permission.
- The existing Supertonic synthesis speed row and separate Volume/Studio
  controls remain independent; NE1F.3 never changes the stored baseline.
- Native editor now restricts baseline speed to **0.7–1.5**, matching the
  actual Supertonic worker instead of its outdated 0.5–2.0 UI hint.
- Negated/hypothetical mood text such as `aku nggak senang`, `belum berhasil`
  and `misalnya aku sedih` are intentionally **neutral**, avoiding simplistic
  false emotional speed-up or slow-down.

## Tests

`tests/test_h39ne1f3_capri_emotional_voice.py` covers:
- Fixed Indonesian social cue categories, priority and neutral fallback;
- Actual worker speed range and bounded ratios, idempotence and immutable settings;
- Absolute OFF/invalid mode and invalid speed fail-closed;
- Satou, Piper, Windows and auto TTS isolation;
- GUI streaming passes new pace to the **real Supertonic stream entrypoint**, without changing response text;
- GUI nonstream applies the same override;
- Ordinary system confirmation speech retains baseline speed.

CI: https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/workflows/h39-capri-emotional-voice.yml
Includes two OS offline QA, previous avatar and dialogue regression tests, Supertonic voice-performance tests, and a .NET Desktop build. **The CI does not load actual ONNX voice assets**, so it cannot prove how noticeably emotional, intelligible or natural the output sounds on the user's computer.

## Owner one-session audible comparison

After CI is green, close Capri, switch to the branch, launch normally:
```powershell
git fetch origin
git switch --track origin/feature/h39-ne1f3-capri-emotional-voice
.\Start-Capri-Full.cmd
```

With TTS Supertonic and Capri active, compare the same synthetic chat turns:
1. `aku sedih hari ini` — `gentle`, slower delivery;
2. `hore akhirnya berhasil!` — `bright`, more lively pace;
3. `aku bosan nih` — `playful`, slightly upbeat pace;
4. `menurutku perlu evaluasi dulu` — `reflective`, more measured;
5. `sedang duduk di dock` — neutral baseline.

To A/B, edit only `SATOU_CAPRI_EMOTIONAL_VOICE_MODE=off` (restart) and repeat; then restore `subtle`. To compare larger contrast use `expressive` **only after confirming clipping, pronunciation, audio chunk gaps and identity are acceptable**. Do not change trim or microphone settings for this A/B.

## Out of scope / next phase

This phase does NOT enable emotion-driven avatar sprites, dynamic emotional voice conversion, neural acting/style embeddings, real pitch/prosody conditioning, emotion detection from audio, or per-chunk sentiment inferring from untrusted model output.

A future milestone may add independent opt-in prosody control if the locally deployed TTS backend actually supports it, but it must preserve latency, TTS identity, privacy, explicit character boundaries and owner acceptance.
