# H36-R — Runtime stabilization candidate (CIAE Package 01)

## Owner baseline
769/769 Windows automated checks passed (420 Python + 349 managed assertions), build PASS with existing CS0649. Agent Desktop 1.3.1 protocol 2.6. Owner's 41-case native checklist: 26 PASS, 14 FAIL, 1 UNSUPPORTED; launch/clipboard/resize/Action Center have inconsistent receipts. Audio missing. Not native acceptance. Exact source checkpoint: checkpoint/h36-integrated-automated-pass-native-partial-20261130.

## Implemented candidate changes
- Pinned upstream v1.3.1 source confirms list-apps data is an object with apps and optional incomplete metadata (crates/core/src/commands/list_apps.rs); list-notifications is count + notifications (crates/core/src/commands/list_notifications.rs); open-system-surface reports surface and window (crates/core/src/commands/open_system_surface.rs). Parse those shapes, retain legacy array compatibility. Never use incomplete app inventory to close an app. Distinguish fallback window-derived app list.
- Snapshot uses previously owner-tested app + window-id scoped arguments, confirms fresh target identity before observation. Notepad reads value rather than label. Set-value uses the known explicit timeout flag. Surfaces use the upstream --app argument. UIA behavior still requires native retest; no proof all actions are fixed.
- Launch checks for an existing window first, uses a bounded CLI timeout, reads back after timeout without repeating launch. Continue sequence only on verified goal. Close uses scoped complete app inventory and verifies app/window disappearance; do not force close or dismiss save prompts.
- Clipboard text set/clear readback; clear means active text clipboard, not Windows clipboard history. No history deletion.
- Explicit open-system-surface receipt validation; headless notification read explains foreground restriction. Existing permission excludes automatically raising Action Center to read. Test explicit sequence Buka Action Center lalu baca notifikasi; no broadening consent.
- Short physical input submission release interval; baseline must remain unchanged through preflight; still deny on actual detected input. No claim of continuous physical takeover after external command dispatch.
- Chat tool result now starts existing GUI TTS after accepted text is published, with separate cancellation token so executor done cannot interrupt speech. Private result groups get generic spoken notice; chat-only preference respected. Voice F8 path remains separate; native audio still pending. Capability/recommendation audio not added in this candidate.
- Fixed command/reason-only runtime diagnostics, no raw UI/arguments. Expanded synthetic fixtures to wrapped native-source shapes and timeout/no-repeat, clipboard, close, surface and speech cases.

## Source references
Pinned https://github.com/vercel-labs/agent-desktop/tree/v1.3.1 (core commands above; src/dispatch/app_window.rs; skills/agent-desktop-windows/SKILL.md; commands-system/observation/interaction references). Source behavior inspected, not live Windows execution. No upstream source copied; local adapter changes. 

## Consolidated test
Close Capri:
    git fetch origin
    git switch --track origin/feature/h36-r-runtime-stabilization
    powershell -NoProfile -ExecutionPolicy Bypass -File .\Test-Capri-Desktop-Suite.ps1
    .\Start-Capri-Full.cmd

For an existing local branch, git switch then git pull --ff-only. Retest failed M05, M18–M26, M29, M33–M36 plus M10/M16/M32/M37/M39; reuse synthetic documents and clipboard. For clipboard test type prompts rather than copy/pasting subsequent prompts (copy changes clipboard). After permission revocation check no dispatch, not just visible behavior. Check actual audio and no false success; if failure, include [H36-R] command/reason and [H36-SUITE] result/reason, redact private titles/text. 

Status: candidate code and regression definitions pushed; no new local automated or native results verified. Previous CI logs unavailable (404). Native root of UIA/physical failure remains unconfirmed, notifications foreground and complete voice/capability speech not fully resolved. Keep draft, do not accept Package 01 or start Package 02 until evidence.
