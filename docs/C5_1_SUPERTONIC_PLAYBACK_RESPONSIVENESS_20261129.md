# C5.1 — Capri Supertonic Playback Start & Interrupt Responsiveness

Date: 2026-11-29 (Asia/Jakarta)  
Base: `feature/c4-3-dock-safe-bubble-autoclear`  
Branch: `feature/c5-1-supertonic-playback-responsiveness`  
**Status:** candidate; owner Windows QA, audio-device test and acceptance pending.

## Owner C4.3 checkpoint

Owner supplied `Pasted text(20261129-133332).txt`, ran `scripts/c4_3_dock_bubble_qa.ps1`, and requested the next project stage.

- C4.3 new UI source-contract tests: **7/7 PASS**.
- Headless desktop: **1007 checks / 0 failures**.
- Gesture + preview QA (C4.1): **187/187 PASS**.
- C3.3 and earlier dialogue/memory: **121 PASS + one Windows symlink permission SKIP**.
- Combined unit count: **315 passed, one skipped, 0 failed**, `[C4.3] ... QA PASS.` marker appeared.
- Windows WinForms build succeeded with existing nonblocking CS0649 warning. Capri startup and one real typed Groq response succeeded.
- Voice baseline from **one session only**: first phrase text available 239ms after streaming start; Supertonic first synthesis 1477ms; queue-ready first audio 2.25s; playback 1.71s; total speech stream 4.01s; no inter-chunk underrun. These measurements do not establish a mean, CPU bottleneck or improvement percentage.
- Owner has not yet supplied explicit visual proof of C4.3 dock-safe hover, bubble expiration, or bubble-only always-on-top on each scenario; do not invent such evidence. Owner explicitly requires Always On Top ON to retain Capri at the front in all ordinary desktop visual states.

## C5.1 scope and reason

User-facing first-speech responsiveness and ESC interruption are immediate next priorities. The inspected Supertonic code had **two player routes**: persistent mixer polling every 20ms and default mixer polling every 50ms. Both called `on_speaking` **before** `pygame.mixer.music.play()`. In rare play failures, the UI could prematurely report speaking. The `first_audio` diagnostic in the stream is the WAV arrival time from the producer queue, not proof the device actually started playback. None of this justifies silently changing the voice, model or audio waveform.

## Implementation

1. `satou/voice/supertonic_audio.py`:
   - Keep the existing persistent mixer and one WAV at a time.
   - Invoke `on_speaking` **after** `music.play()` succeeds; leave it absent on load failure, pre-play cancel, and play failure.
   - Reduce interrupt polling from `time.sleep(0.02)` to `time.sleep(0.01)`. This lowers the **maximum nominal sleep interval** from 20ms to 10ms (not a guaranteed end-to-end ESC speed). Synthesizing, device-driver and Windows thread scheduling remain separate.
   - Always `stop()` and `unload()` each loaded WAV even when `play()` raises. Close the mixer once on context exit.
2. `satou/voice/supertonic_live.py`:
   - Keep compatibility key `first_audio` for WAV-ready time; add **`first_playback`** when the player reports a successful start. Expose profile line `Supertonic first playback callback: ...s`. On injected players that never call a start callback, report `None` rather than inventing a time.
   - Ensure one `on_speaking` event for the first chunk and at most one `on_chunk` callback for each chunk even if a misbehaving player invokes its callback twice.
   - Preserve older consumers' behavior: subsequent chunks without `on_chunk` do not receive any new callback.
   - Audio synthesis/normalization/DSP, spoken text, chunk coalescing, volume, edge silence, cloud permissions, and voice presets unchanged.
3. `satou/voice/tts.py`: the default, non-persistent WAV player (current default `supertonic_reuse_audio_device=False`) now also calls `on_speaking` only after successful `music.play()`, uses 10ms ESC polling instead of 50ms, and keeps its existing mixer cleanup. No automatic change to the user's mixer-mode setting.
4. `tests/test_c5_1_supertonic_playback_responsiveness.py`: thirteen deterministic tests using a **fake pygame mixer and synthetic WAV**, never real audio device, verifying true start ordering, 10ms polling, shutdown and cleanup in stop/failure paths, first-playback vs queued-audio metrics, and duplicate callback safety.

## Windows offline QA gate

```powershell
git fetch origin feature/c5-1-supertonic-playback-responsiveness
git switch --track origin/feature/c5-1-supertonic-playback-responsiveness
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\c5_1_supertonic_qa.ps1
```

The command runs **56 focused voice tests** (13 new C5.1 plus 43 existing, including one new Capri routing-regression test), Python syntax compilation (including the default player), then the C4.3 QA chain (315 previously PASS and one symlink SKIP), headless desktop smoke (1007 checks), and WinForms build. **Target: 371 tests passed, up to one Windows symlink skipped.** Early owner Windows runs stopped on two outdated test assumptions; do not claim a full PASS until the PowerShell rerun confirms.

The QA runs mock audio only. The Windows owner will still need a manual real-device smoke.

## Manual acceptance after offline PASS

1. Run `Start-Capri-Full.cmd`; type an ordinary short Capri message, listen to the resulting Supertonic response; verify full text/chat history remain unchanged and the character's voice still sounds like Capri.
2. In profile logs, compare `Ollama-to-Supertonic first audio` (WAV ready) with **`Supertonic first playback callback`** (player start acknowledged). These are different milestones; don't present either as physical sound measured at the user's ears. Keep the one-session C4.3 first queue-ready 2.25s as baseline.
3. Trigger ESC while Capri is speaking. Playback should stop cleanly and not leave the next queued phrase playing. Repeat during first-chunk synthesis and after final audio; preserve cancellation of TTS without silently deleting a completed typed answer.
4. Send several short consecutive replies to check the mixer unload is clean and the second/third response can play. Confirm no new device-contention errors.
5. Verify gesture F12/held Mic, TopMost avatar/dock, bubble expiry, manual memory consent, Web Search and Groq gating are unchanged. These systems are not modified by C5.1.

## Known limitations and next step

- Improvements are limited to interrupt **polling cadence** in both playback modes and accurate playback onset notification. They do **not** make Supertonic CPU synthesis itself faster; avoid claiming end-to-end time reductions without repeated comparison.
- Callback means `music.play()` succeeded; the physical audio-device latency remains OS/hardware-dependent.
- Some user replies are limited by initial LLM token latency, 1.5s synthesis, optional DSP and edge padding; measure per-stage baselines before changing voice quality.
- **C5.2** (after owner acceptance): collect repeatable multi-turn first-phrase/synthesis/DSP/playback telemetry in a privacy-preserving manner. Only then consider opt-in audio-style optimizations, with phoneme clipping and voice timbre as explicit QA gates.
- **C6** natural dialogue and **C7** integration/privacy/gesture recovery remain next major workstreams.

No auto merge, tag, cloud fact upload or permission broadening.


## Windows QA feedback — 2026-11-29: two-sentence fixture correction

The owner's first run of `scripts/c5_1_supertonic_qa.ps1` stopped at **12/13 PASS, one FAIL**, in `test_first_playback_timestamp_is_distinct_from_queued_audio`. Assertion `result["chunks"] == 1` was incorrect for synthetic input `Halo! Selamat datang di Capri.`: the actual Supertonic sentence splitter legitimately emits **2 chunks**. The TTS code was not reported to crash; the failure is in the test's chunk-count expectation, so the regression chain never ran.

**Fix:** expect two chunks and assert exactly one `on_speaking` callback plus one text callback for **each** chunk. Keep the playback-start timestamp ordering assertion intact. No production audio, model, mixer or network behavior was changed by this fix. Commit on the **same branch**, no destructive reset.

**Verification pending:** rerun the PowerShell QA on Windows after `git pull --ff-only origin feature/c5-1-supertonic-playback-responsiveness`. The revised target is **13/13 new C5.1 tests, 43 focused voice regressions, then the C4.3 suite**, for **371 passed with at most one Windows symlink privilege skip**. Do not mark C5.1 accepted until this rerun and real playback/ESC smoke succeed.


## Windows QA feedback — 2026-11-29: legacy S13 test vs current routing

The owner's second run passed **all 13 C5.1 tests**, then Supertonic Live (6), Latency (4), Audio (7), Speech (8), and **6 of 7** First Audio S13 tests. The run stopped at `test_managed_engine_selects_overlap`: the test built a **Capri** assistant and expected `run_gui_stream()`, but the engine logged `typed Capri route: legacy_ollama`, and did not call early streaming.

**Root cause verified against current production VoiceEngine:** the early streaming branch explicitly requires `character_id == "satou"`; Capri typed chat intentionally waits for a complete answer to apply the existing companion concise/technical presentation policy. This is not a C5.1 Supertonic mixer regression and is **not** a reason to change Capri's Groq/Qwen routing or enable early streaming unexpectedly.

**Fix on same C5.1 branch:** rename/rescope the legacy S13 case to Satou; add a separate Capri test asserting that the complete-answer path publishes the original response, calls its normal speech method and does **not** run the early token/audio overlap. The First Audio suite now contains **8 tests** rather than 7. No production runtime logic was changed.

**Correct total after counting the seven voice test files:** 13 C5.1 + (6+4+7+8+8+10) older voice tests = **56 focused**; together with **315 earlier C4.3 passes**, the target is **371 tests passed and up to one Windows symlink SKIP**. Earlier estimates of 54/369 were arithmetic errors. Final acceptance remains **pending owner rerun** and actual-device voice/ESC check.


## Owner Windows acceptance checkpoint — 2026-11-29 (C5.1)

Owner supplied `Pasted text(20261129-135209).txt` and reported **"sudah aman, lanjut projeknya"**. Their rerun passed **all 56 focused voice cases** (13 C5.1 new, plus 6+4+7+8+8+10 older), then **all 315 prior C4.3/gesture/memory/dialogue cases**, with **one Windows symlink permission SKIP**. Aggregate: **371 passed, 1 skipped, 0 failed**; desktop smoke **1007 checks / 0 failures**; WinForms build passed with pre-existing non-blocking CS0649 warning. The script ended `[C5.1] Supertonic playback responsiveness and full regressions PASS.`.

Owner launched `Start-Capri-Full.cmd`. Three observed Supertonic turns had numerical profiles:
- Turn 1: first-phrase-ready 227 ms; first synthesis 1439 ms; WAV ready 2.20 s; first-playback callback 2.20 s; 1 chunk; total elapsed 3.94 s.
- Turn 2: first-phrase-ready 29 ms; first synthesis 2633 ms; WAV ready 3.54 s; first-playback callback 3.54 s; 1 chunk; total elapsed 8.38 s.
- Turn 3: first-phrase-ready 35 ms; first synthesis 3040 ms; WAV ready 4.35 s; first-playback callback 4.36 s; 3 chunks; total elapsed 22.25 s, inter-chunk queue waits 7 ms then 0 ms.
- `underruns_ge_1s=0` in all three turns. `trimmed=0/0ms` (edge silence preserved). Actual audio device played in the session, but the log does **not** explicitly evidence an owner-triggered ESC press mid-playback or a subjective voice quality evaluation. Do not claim such a manual interrupt test happened.
- `RequestsDependencyWarning` for installed urllib3/chardet/charset_normalizer and the existing CS0649 warning remain nonblocking and unrelated to this milestone.

**Status: C5.1 automated QA accepted; owner considers launch/voice safe.** Manual ESC-under-playback remains a follow-up check, not proven by the log. Proceed to C5.2 read-only, privacy-preserving repeatable voice timing reports. Do not automatically alter TTS pronunciation, trim WAV, share raw text or change Groq permissions.
