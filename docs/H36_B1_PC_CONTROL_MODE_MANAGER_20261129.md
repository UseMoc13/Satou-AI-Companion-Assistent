# H36-B1 — Capri PC Control Mode Manager (2026-11-29)

Branch: `feature/h36-b1-pc-control-mode-manager`, branched from owner-accepted `checkpoint/h36-a-readonly-owner-accepted-20261129` lineage.

## Reason and existing gesture behavior

The owner reports Gesture Control can pause after a physical mouse takeover and re-arm once the camera sees stable `open_palm`. Source audit confirms this existing G14/G23 handoff policy (`external_mouse_handoff`, `neutral_rearm_after_handoff`, `gesture_handoff_gate_g233p.py`). Do **not** replace G14 or let the PC manager run another gesture camera reader.

**H36-B1 policy:** share the principle *human intervention pauses automation*, but not the same resume credential. A PC-control action could affect files, apps or messages; an `open_palm` visual pose is insufficient approval to resume autonomous actions. PC re-arm must require a new explicit UI confirmation. Gesture re-arm remains under G14. No asynchronous model or cloud resume.

## Implemented functionality

- **Settings → ASSISTANT TOOLS → PC Control** Night City page, Capri-only.
- Local preferences `workspace/avatar/pc-control-preferences.json`:
  `Enabled=false` by default, `ApprovalMode=ask_first|manual` (no automatic), `PauseOnPointerMotion=true` (non-disableable), `ResumeMode=confirm` (non-disableable). Atomic write, bounded JSON, no reparse-point targets; NO `.env` edits, no secrets/chat/audio/desktop content.
- **MULAI READ-ONLY** shows a Windows Yes/No confirmation defaulting to No; additionally requires current Capri identity, Assistant ON, the already-existing `SATOU_CAPRI_AGENT_DESKTOP_TOOLS_ENABLED=true` Python-side opt-in forwarded as a capability hint, saved local opt-in and Gesture OFF.
- Read-only session state is **OFF → ARMED READ-ONLY → PAUSED** and STOP always returns OFF. The session is not persisted; application startup is always OFF even if Enabled is remembered.
- **Physical mouse takeover:** a local WinForms 100ms timer polls cursor position *only when the PC session is armed*. After 700ms grace for the confirm click, displacement >=6px between polls pauses the local read-only session and advances its generation. This cannot attribute actual physical HID vs synthetic cursor motion; it is deliberately conservative and fail-closed, not claimed as an OS-wide physical mouse detector.
- **LANJUTKAN** demands another explicit Yes/No and denies if Gesture is running or a physical mouse button remains held. No Open Palm resume for PC. STOP PC is immediate and idempotent; on avatar exit, character/pack switch or disabled preference, PC state is cleared.
- **Gesture interlock:** new Gesture Start is denied while PC session is armed OR paused, and PC start/resume is denied while Gesture is running. Switch by explicit STOP of the existing mode, then use the existing independent Gesture consent.
- No PC actions are issued in this milestone: `PcInputEnabled` is always false. Existing H36-A read-only status/Notepad tools still independently require Python Avatar Tools one-shot confirmation and C16 G7 input lock. The WinForms PC status is *not* authoritative for those Python tools or a cross-process G7 lease. H36-C must implement a real executor/stop handshake before any mutations.

## Acceptance

- Headless `dotnet run --project apps/satou-pc-control-smoke/Satou.PcControl.Smoke.csproj --configuration Release`: 30+ checks for defaults, persistence, opt-ins, exclusive gesture modes, pointer takeover, no auto re-arm, pause/resume consent, STOP, no input permission.
- `dotnet build apps/satou-desktop/Satou.Desktop.csproj` and existing H36 Python/C16 regressions via GitHub Actions.
- Owner live Windows acceptance **pending**: check settings page, OFF default, denied start when Gesture active, approve read-only state, move physical mouse after 700ms to observe PAUSED, reject resume, then approve resume and STOP. Confirm gesture open-palm re-arm separately without running PC. Verify no crash and no ghost mouse/key events.
- Owner-accepted H36-A remains unmodified; all gesture, Groq, TTS, memory, chat and avatar behavior must continue unchanged.

**Limits**: The UI read-only session is a safe preparatory mode and does not confer permission to run the two H36-A tools. Mouse polling is best-effort, not a trustworthy device provenance mechanism, and PC-control actions are deliberately absent. Future H36-C will need OS-native physical-input attribution, per-operation C16 lease/G7 lock, action-specific approval, target revalidation, STOP/release handling and failure rollback before enabling click/type/move/launch.

## Automated QA (2026-11-29)

[H36 CI run 46284394821](https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46284394821): **3/3 PASS**. Windows .NET desktop build **SUCCESS**, new pure `CapriPcControlManager`/preference smoke **34/34 PASS**, existing hold-menu preferences smoke **7/7 PASS**; Python H36/C16/H34B GUI catalog regressions **144/144** in both Ubuntu and Windows. These tests do not run the interactive mouse/WinForms control surface or activate Agent Desktop mouse/keyboard actions; owner live acceptance is required.

## Owner native Windows GUI evidence — partial (2026-11-29)

The owner reported testing in `feature/h36-b1-pc-control-mode-manager` after a local **34/34 PC smoke PASS**. Three screenshots show:

1. With Gesture running, pressing MULAI READ-ONLY and LANJUTKAN yielded `PC ditolak · Gesture atau sesi PC lain masih aktif` and local PC status **OFF**.
2. With Gesture OFF, the PC Control page showed local status **PC READ-ONLY** following an approved start.
3. With Gesture OFF and the mouse moved, local status changed to **PC PAUSED** / physical takeover and required confirmation to resume.

The desktop startup log reached voice-ready with no new crash in the provided excerpt. **Owner acceptance is partial.** Remaining interactive scenarios: from PAUSED, reject confirmation and stay PAUSED; approve resume and verify READ-ONLY; STOP PC and verify OFF; attempt Gesture start from active/paused PC (should be denied), then from OFF (existing consent should work); restart Capri and verify PC stays OFF despite saved opt-in. Also assess user-visible page scroll/header clipping separately if reported.

**Boundary:** The PAUSED/READ-ONLY UI state currently governs the local future PC session but **not** existing H36-A Python read-only tool calls. It is not a cross-process mutex, not permission to execute PC input, and not a reliable HID source detector.
