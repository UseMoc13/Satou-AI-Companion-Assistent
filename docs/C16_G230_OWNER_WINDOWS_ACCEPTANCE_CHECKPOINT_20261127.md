# C16-G23.0 — Owner Windows verified automated QA checkpoint (2026-11-27 WIB)

**Parent/owner validated branch:** `feature/c16-g23-0-mic-ownership-preflight`.  
**Owner evidence:** `Pasted text(20261127-131418).txt` with actual PowerShell outputs. Owner requested "lanjutkan projeknya".

## Verbatim result summary without claiming unperformed tests
- `git fetch origin`, `git switch --track origin/feature/c16-g23-0-mic-ownership-preflight`: successful.
- `python -m unittest discover -s tests -p "test_c16_g224_live_rate_diagnostics.py" -v`: **25 tests PASS (0.016s)**. Prior import failure is resolved in owner Windows environment.
- `python -m satou.control.gesture_qa_bundle_g9 --offline`: **1025/1025 PASS**, camera OFF, cursor_moves 0, cloud OFF, including G22.4 25/25.
- `dotnet build apps/satou-desktop/Satou.Desktop.csproj`: **SUCCESS**; only pre-existing `SettingsForm.receiveFacts` warning CS0649.
- `dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj`: **882 checks/0 failures PASS**, includes 15 G23.0 Mic ownership pure policy assertions.
- `.\Start-Capri-Full.cmd`: voice, chat and avatar launch, F9 ready; owner then successfully tested manual F9: speech `Hello.` -> Whisper transcript `Hello.` -> Capri Ollama reply -> Supertonic playback -> back to `Siap. F9 untuk bicara.`. Existing requests/urllib3 compatibility warning is non-fatal.
- **No independent native gesture-microphone hold-to-talk input tested**. `capri_mic_hold` remains disabled and runtime unavailable, as intended in G23.0. No detailed F12/held-button/gesture-scroll acceptance. Do not describe G23.0 as "gesture PTT works".

## Accepted boundary and next
This evidence accepts **G23.0 automated/offline + real manual F9/voice pipeline**, **not G23.1 or real gesture Mic**. Next: G23.1 isolated, strict single-recorder owner/session protocol and fake-only regression; no active microphone capability until independent consent/UI lifecycle + owner native QA. New work must branch from this checkpoint; retain it as recovery reference.

Owner local untracked files, settings, `.env`, voice assets, native recordings and private configuration are NOT touched; never use destructive resets or cleans.
