# C16-G16 — Capri unified Voice + Chat + Gesture Settings (2026-11-27 WIB)

**Branch:** `feature/c16-g16-capri-unified-voice-chat-gesture`  
**Preserved parent:** `feature/c16-g15-1-capri-preview-identity-voice-launch-recovery`  
**Status (2026-11-27 owner evidence):** Windows G16 source contracts **5/5 PASS**, gesture offline **617/617 PASS**, desktop smoke **653/653 PASS**, .NET build success (old CS0649 warning), and **one real F9 → Whisper → AI → Supertonic response completed**. **Real gesture camera/cursor, preview ON/OFF, and simultaneous camera+voice acceptance remain PENDING.** See [G17–G25 roadmap](C16_G17_GESTURE_CUSTOM_ACTIONS_ROADMAP_20261127.md) and [living progress tracker](C16_GESTURE_PROGRESS_TRACKER.md).

## Owner Windows evidence received 2026-11-27 (added in G17 planning branch)

- G16 source contract tests: **5/5 PASS** in 0.098s.
- G15/G16 offline gesture bundle: **617/617 PASS**; reported `camera=OFF; cursor_moves=0; cloud=OFF`.
- Desktop smoke: **653 checks / failures=0**.
- Full launcher built successfully with the pre-existing `CS0649` warning; `python main.py --voice --avatar --character capri` managed voice started. Manual F9 speech was captured and recognized as `Hello.`, then AI response and Supertonic audio completed.
- **NOT proven** by this evidence: native gesture pointer/scroll success, Mic and camera simultaneously, correct behavior of gesture settings under live input, physical F12/Stop and modifier/button release. G14.4 `cursor_move_failed` and `manual_pointer_takeover` stay open.
- The actual test-run CLI logged `model=gemma3:4b` and `response_runtime=legacy`; that observed routing is distinct from the desired Groq companion / local Qwen assistant target, so keep it as separate investigation.
- This note confirms the **specific G16 test outputs**, and does not claim new G17-G25 functionality was implemented. See [G17-G25 roadmap](C16_G17_GESTURE_CUSTOM_ACTIONS_ROADMAP_20261127.md).

---

## Goal and safety architecture

Give Capri **one discoverable desktop runtime** where the owner can use Chat, All Chat, local VoiceEngine/Mic and optional gesture controller at the same time.

This is a **UI / launcher integration**, **not** a new audio source, camera-to-voice bridge, gesture-to-LLM tool route, or automatic hand-triggered microphone. Leave authority where it already resides:

- **Python VoiceEngine** (started by `python main.py --voice --avatar --character capri`) owns mic/STT/TTS/F9/F8/F7 and authorized local chat/voice event handling. The existing `VisualVoiceFeed` remains the one private local Python → WinForms connection; `voice.ready` must arrive before Mic is actionable.
- **WinForms Capri AvatarForm** owns existing Capri ChatPanel, Night City Chat/All Chat, answer bubbles and Mic toggle; the new Gesture page uses delegates to those **same** methods, without a second recorder, chat database or transport.
- **Gesture Controller** remains its own consent-gated `workspace/.venv-gesture/Scripts/python.exe` local process. Start/Stop, cursor/scroll/toggles and F12 remain separate. No camera, cursor or button-hold action can be triggered by AI voice, Groq text, a page opening or the launcher.
- **Preview** via `dotnet run ... -- --preview-capri` remains visual-only. Gesture Settings can be viewed, and gestures can be started by separate manual consent, but the new unified Mic button stays disabled without managed Python voice. Never pretend preview is full AI.

## Implemented

1. **`Start-Capri-Full.cmd` at repository root:** fixed-argument Windows launcher, resolves root via its own path, checks `main.py`, Python and .NET SDK, builds the **current** Debug GUI on each launch (to avoid stale DLL/UI), fails closed if build fails, then calls `python main.py --voice --avatar --character capri`. It does not start a gesture session or grant any runtime permission. Close old preview before using it.
2. **`SettingsForm.cs` Capri-only Gesture page:** new **VOICE & CHAT // SATU SESI CAPRI** area with **BUKA CHAT**, **ALL CHAT** and **MIC · MULAI/KIRIM** buttons; live voice status shown beside existing gesture status. The Chat buttons reuse the existing ChatPanel navigation/answer-only view. The Mic button delegates to `AvatarForm.ToggleCapriMicrophone` and is disabled unless the existing mic guards permit it.
3. **`AvatarForm.cs`:** passes existing Chat, All Chat and Mic handlers plus read-only status/mic-eligibility callbacks into SettingsForm. No changes to Python VoiceEngine, `VisualVoiceFeed`, media source, gesture mapping or existing voice command protocol.
4. **`CapriUnifiedSessionPolicy.cs`:** pure formatter for voice phase and guard wrapper around `CapriMicControlPolicy.CanRequest`. Preview, absent `voice.ready`, wrong identity, pending request/switch/studio and busy phases deny Mic.
5. **Desktop smoke:** links the pure policy and adds seven G16 checks for preview behavior, voice phases and authorization gates. G15.1 targeted 646 checks; G16 target **653** (not yet observed). G15 owner-verified 617 Python / 640 desktop checks are historical evidence only.

## Windows QA: no camera or cursor before offline gates pass

From repository root, preserve local changes and switch to the new branch:

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g16-capri-unified-voice-chat-gesture
```

If already tracking locally use `git switch feature/c16-g16-capri-unified-voice-chat-gesture` and `git pull --ff-only`. Never `git clean`, `git reset --hard` or force push. Untracked local audio, model, DB, `.env` and backups are protected.

Run read-only/offline tests first:

```powershell
python -m unittest discover -s tests -p "test_c16_g16_unified_voice_gesture_source_contract.py" -v
python -m unittest discover -s tests -p "test_c16_g15_capri_gesture_settings.py" -v
python -m unittest discover -s tests -p "test_c16_g144_startup_center_scroll_stationary.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
```

**Expected only:** 5/5 G16 static source contracts (NOT runtime), G15 curated Python 617/617, G16 desktop smoke 653 checks, .NET build successful. Every result requires owner-provided Windows logs. Do not mark G16 as PASS from smoke source inspection or prior G15 logs.

## Full-mode user acceptance

Close all prior preview/managed desktop sessions. Start full Capri from PowerShell:

```powershell
.\Start-Capri-Full.cmd
```

Or use its existing equivalent `python main.py --voice --avatar --character capri` if the current WinForms DLL is already built.

1. **Startup:** only managed Capri desktop appears, with Night City Chat/All Chat and VoiceEngine; no gesture camera opens automatically. The new `Settings → CAPRI AVATAR → Gesture Control` section reads `VOICE · Menunggu voice.ready` until ready, then `VOICE · Siap`. Mic must never be enabled during preview or before ready.
2. **Chat:** press **BUKA CHAT**; same Night City composer and answer bubble. Press **ALL CHAT**; existing answer-only history and previous/next navigation, no extra chat store. Reopen Settings without duplicated overlay.
3. **Mic:** press **MIC · MULAI/KIRIM** manually (or the existing Capri toolbar/F9). Verify actual recording phase, timer, optional F8/F7 transcript review and reply in same answer/chat history. Check Mic is disabled in processing/confirming/speaking. Voice failures require sanitized startup/phase logs; no private audio or API keys.
4. **Gesture concurrent with voice:** keep left/right hold toggles OFF, confirm all offline/desktop gates, and only after explicit informed choice type `IZINKAN KONTROL GESTUR DESKTOP G15` in Gesture Control and press Start. Verify status `CAMERA ON` / `ACTIVE`, optional pointer/scroll on harmless window and simultaneous harmless voice response. Gesture F12 or Stop releases OS inputs and camera **without** stopping the Mic/VoiceEngine.
5. **Reverse stop:** cancel voice with ESC as appropriate; ensure gesture remains separately controlled, and completely stop it before exiting. Closing Capri or switching to Satou must request gesture cleanup.
6. **Preview regression:** launch `dotnet run --project apps/satou-desktop/Satou.Desktop.csproj -- --preview-capri`; Chat and All Chat remain visual previews, Gesture page remains visible, Mic stays disabled with explicit PREVIEW status and never opens an audio device.

## Known boundaries and follow-up

- G14.4 real gesture runs previously ended `cursor_move_failed` and `manual_pointer_takeover`. Those physical Windows reliability issues remain **OPEN**. This integration **does not** fix them or validate hardware concurrency. Do not mask F12/takeover safeguards.
- Single launch means a single **managed Capri application session**, not one operating-system process. Voice and gesture remain separate trusted local processes with separate consent boundaries.
- This milestone does **not** implement hand-gesture-to-Mic toggles or AI-initiated camera access. Propose a separately consented and tested mapping before enabling it.
- Preserve S15 C6.13 Capri Night City UI/bubble/voice, G15.1 preview recovery, G15 gesture settings, active Groq companion privacy guard, local Qwen assistant, and all user-local files.

**Related:** [G15.1 handoff](C16_G151_CROSS_CHAT_HANDOFF_20261127.md), [G15 gesture](C16_G15_CAPRI_GESTURE_INTEGRATION_QA.md), [Capri regression baseline](CAPRI_FEATURE_REGRESSION_BASELINE.md), [project status](PROJECT_STATUS.md).
