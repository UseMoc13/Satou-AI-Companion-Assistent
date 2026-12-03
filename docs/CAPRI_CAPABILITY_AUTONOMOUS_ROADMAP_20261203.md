# Capri Capability & Autonomous Interaction — large-batch roadmap
Date: 2026-12-03. Baseline: eba4c773, selected combined Windows QA 270 PASS / 1 SKIP, managed 2953 PASS, desktop build PASS with one known warning. Preserve prior checkpoints. No claim of full hardware or post-fix manual acceptance.

## Batch 1 — CUI Capability Unification & Integration
Audit verified existing source modules, not live execution:
- Gesture: CapriGestureProcess, CapriGesturePreferences, G14 runtime, G23 mic owner/protocol/pose edges, G24 mapping. Existing palette and Settings share explicit human-clicked Start consent. CUI initial candidate adds exact addressed typed chat start/stop/status on the same native path; no new camera authority. Voice parity, discovery and audible feedback still pending.
- Screenshot: satou/tools/screen_capture.py, screen_crop.py. OCR: screen_ocr.py, window_ocr_region.py. Find: screen_find_text.py, unified_screen_search.py, natural_screen_intent.py, local_screen_intent.py. Legacy CLI paths have distinct permissions and explicit approval; GUI routing is not established by module presence. Reuse capture/target validation and UIA-first text search where appropriate. Start primary screen and verified foreground scope, extend monitor/window only when supported. Results local, no automatic upload, persistent memory, arbitrary click, or background capture. OCR coordinates are frozen-frame evidence, not live click authorization.
- Gesture Voice-to-Text (new): separate configurable hold/release action from capri_mic_hold, default OFF and no assigned pose until user chooses an unused valid pose. Reuse single VoiceEngine recorder and local Whisper, owner lease and session guards. Start consent explicitly lists dictation. Release transcribes to draft only, no AI submission, no cloud, no memory. Default destination Capri composer, preserve existing draft and require review before replace/append. Optional active-app insertion later: validate same foreground window and editable control, preview/explicit insertion, no automatic Enter or clipboard export; cancel on focus change. ESC/F12/STOP/disconnect/timeout drop capture, never submit; avoid concurrent F9/hold-to-talk/dictation, TTS or gesture input conflict. Validate pose collision and stale bridge packets; no new independent recorder. No dictation runtime yet.
- Unified command path: address "Capri, ..." and local trusted typed/confirmed-mic origins; closed intent schema; deny quoted/multi-action ambiguity; reuse existing tool permissions; show real status, never claim completion from request. Add slash discovery, settings, preview, result voice with existing Audio Bank; local screen contents never passed to Groq. Do not allow model output to start devices.
- Acceptance: combined prior regression + gesture offline and desktop smoke, explicit benign Windows device QA (start/cancel/stop, dictation edit/no-send, screen capture/denial, OCR/find matches and no-match, voice/text feedback, cancellation). One grouped owner QA after the batch, earlier checkpoints only candidates.

## Batch 2 — PAI/CLI Living Companion
Reuse CapriMischiefScheduler, mood and activity protection; audit H39 proactive shadow and startup lifecycle first. Add one greeting after actual voice-ready and active Capri session; no repeat on Settings/avatar-mode changes; cached varied greetings using Audio Bank, optional resume/shutdown. Random speech/expression independently configurable, interval presets/custom, cooldown, no repeat, quiet mode, preview and master OFF. Suspend for recording/STT/TTS/gesture/PC action, user activity/fullscreen and closing; user-directed actions win. No arbitrary spontaneous desktop actions, camera reads, personal-memory sharing or cloud calls by scheduler. For verbal conversation retain actual local assistant-initiated utterance and bind next owner reply; explicit new topic/timeout/reset clears. Use local cached lines first; any generative route follows explicit consent. Grouped lifecycle, spontaneous conversation, interruption and settings acceptance.

## Batch 3 — Sound Effect & Memory Intelligence
Reuse Audio Bank (ACE-04A4), sound event registry, mixing and cooldown, local memory relevance/provenance, correction/consent invariants. Validate existing assets; no unsupported voice generation claim.

## Batch 4 — Expressive Voice, Behavior & Stable Release
Only after CUI and PAI/CLI. Audit supported Supertonic controls, performance, integration and release QA. No promises of unsupported emotion/pitch features.

## Initial CUI candidate validation
Owner may run from repo root:
```powershell
python -m unittest discover -s tests -p "test_capri_cui_foundation.py" -v
python -m unittest discover -s tests -p "test_c16_g16_unified_voice_gesture_source_contract.py" -v
dotnet build apps/satou-desktop/Satou.Desktop.csproj
```
Source contracts are not runtime tests. Full native verification pending. Manual: in managed Capri chat type "Capri, aktifkan gesture", deny and verify camera stays OFF, then approve one existing Start dialog for a harmless session. "Capri, status gesture" reports runtime state; "Capri, matikan gesture" requests stop, verify OFF; F12 remains backup. Quoted questions/compound commands must not trigger local camera start. No other new capability is implemented by this candidate.
