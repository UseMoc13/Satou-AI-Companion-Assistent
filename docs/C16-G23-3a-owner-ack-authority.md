# C16-G23.3a — Simulated Owner-loop ACK Authority

Date: 2026-11-27
Branch: `feature/c16-g23-3a-owner-ack-authority-contract`
Base: `feature/c16-g23-2-owner-loop-mic-adapter-preflight`
Status: **committed, awaiting owner Windows QA; no real microphone integration**

## G23.2 verified Windows baseline

- `test_c16_g232_owner_loop_preflight.py`: 11/11 PASS.
- QA consistency: 4/4 PASS.
- `python -m satou.control.gesture_qa_bundle_g9 --offline`: 1061/1061 PASS.
- Previous desktop build: PASS with existing CS0649 warning.
- Previous avatar smoke: 892 checks, zero failures.
- The owner's `git status` included existing untracked local files. No attempt was made to delete or commit them.

## G23.3a additions

- `satou/voice/gesture_mic_authority_g233a.py` introduces
  `SimulatedVoiceOwner` on top of the G23.2 preflight and G23.1 ledger.
- Owner simulation generates a random `gown-` token **only after** the
  synthetic recorder-state fixture says recording and exact pending request
  matches; duplicate and stale ACKs denied.
- Exact session and owner are required for submit/cancel intents; emergency
  stop and short holds generate cancel, never legacy mic toggle.
- 10 offline tests added in `tests/test_c16_g233a_owner_ack_authority.py`;
  offline fixed suite count raised to **1071**.
- No changes to VoiceEngine hotkeys, GUI mic, .NET UI or microphone runtime.

## Limitations and required future design

This class is a **simulation**, not a trustworthy source of live recorder
state. `recorder_is_recording` is a synthetic fixture. Calling it from a GUI
reader or gesture worker would be unsafe. Live VoiceEngine integration must
derive recording truth internally on its sole owner event loop and grant its
own per-session token. The simulation changes its phase to idle when an intent
is generated, not after the recorder actually stopped; **this is never
sufficient evidence to allow a second recorder start in production**.

For the future G23.3b integration:
1. Locate sole production VoiceEngine recorder/F9 handlers and phase state.
2. Authoritatively bind new mic ownership to the exact recorder instance.
3. Default both independent Mic consent and Hold-to-Talk activation to OFF.
4. Dispatch start/submit/cancel exclusively in the VoiceEngine owner loop,
   with real recorder-state checks and ACK after actual transitions.
5. F9 manual must never be stopped by gesture, stale packets or UI close.
6. Handle F12, camera exit and bridge disconnect by owner-scoped cancellation;
   do not infer cancellation success until recorder owner confirms it.
7. Keep no sensitive content (audio/transcript/memory/screen) in IPC packets.
8. Require native Windows mic testing and rollback on any owner conflict.

## Required owner validation

```powershell
git fetch origin
git switch --track origin/feature/c16-g23-3a-owner-ack-authority-contract
python -m unittest discover -s tests -p "test_c16_g233a_owner_ack_authority.py" -v
python -m unittest discover -s tests -p "test_c16_g9_offline_qa_bundle.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
git status --short --branch
```

Expected G23.3a: 10/10; offline 1071/1071. Do not claim PASS until
the commands have run on the user's Windows computer.
