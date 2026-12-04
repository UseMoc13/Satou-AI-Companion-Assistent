# C16-G23.1 PRE-CODE BACKUP — owner-scoped Mic control protocol

**2026-11-27 WIB.** Committed as first change on new branch `feature/c16-g23-1-owner-scoped-mic-protocol`, **before any G23.1 source changes**.

Parent `feature/c16-g23-0-mic-ownership-preflight` includes verified owner Windows checkpoint [C16_G230_OWNER_WINDOWS_ACCEPTANCE_CHECKPOINT_20261127.md](C16_G230_OWNER_WINDOWS_ACCEPTANCE_CHECKPOINT_20261127.md), commit `f6c0c9b9538518552d829d69ef5099f22e089d5d`.

**Owner Windows evidence:** G22.4 25/25 PASS, curated Python 1025/1025 PASS (camera OFF, cursor_moves=0, cloud OFF), desktop .NET build SUCCESS (only historical CS0649), desktop smoke 882/0 PASS. Real manual F9 Mic recorded and successfully transcribed `Hello.`, Capri generated text and Supertonic played speech, returning to F9 ready. No native gesture→Mic action was tested or available.

**Verified current constraints:**
- The existing `satou/voice/engine.py` remains the single recording owner; its `_handle("gui_voice_control")` accepts `toggle`, not a typed owner-scoped start/submit/cancel. A blind toggle cannot be reused for gesture release.
- `satou/desktop_bridge/voice_feed.py` validates GUI voice.control packets with `toggle` only; it is a private local process pipe, but raw stdout is untrusted.
- New G23.0 `apps/satou-desktop/CapriGestureMicOwnershipPolicy.cs` is pure/offline: separate human Mic consent, exact Hold pose, 300ms stable input, current authoritative Capri voice state, matching request/session and VoiceEngine-owned token before owner-only release.
- Both C# `CapriGestureMappingPreferences.RuntimeActionIds` and Python `SUPPORTED_RUNTIME_ACTIONS` **exclude capri_mic_hold**. No UI Mic gesture permission has been granted. This must remain unchanged in G23.1.

**G23.1 engineering scope:**
1. Define and test an **exactly validated versioned local control protocol** for future gesture Mic start/submit/cancel events. Fixed request/session/owner identifier grammar, strict JSON shape, bounds, no tool privileges or raw audio/landmarks/transcripts/paths. Requests with wrong owners, sessions, replay, malformed IDs or commands fail closed.
2. Implement a **side-effect-free single-recorder ownership state machine**, one pending START and one active owner, with start acknowledgment only after VoiceEngine confirms a recorder; release only after matching owner token, no double submit/cancel or new start before release. Stale ACK from earlier session cannot revive recording. No automatic trigger from gesture recognition, camera, Settings or LLM.
3. Add focused synthetic/offline Python cases and equivalent C# contract regression where sensible, preserving compatibility with current toolbar `voice.control` toggle and F9.
4. This is **G23.1 protocol groundwork**, not live gesture PTT. It must NOT wire `gesture.mic.*` packets into `VisualVoiceFeed` callback or enable `capri_mic_hold` in either runtime allowlist. The separate explicit user consent, VoiceEngine event-loop enforcement, and new input-owner start/stop adapter are G23.2 prerequisites.
5. Re-run existing voice, gesture, build/smoke on owner's Windows before claiming PASS. No destructive local git commands, no changes to .env, user settings, audio recordings or asset files.
