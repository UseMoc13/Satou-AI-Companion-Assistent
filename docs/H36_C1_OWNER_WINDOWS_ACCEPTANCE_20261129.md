# H36-C1 — Owner Windows Acceptance: Notepad Focus (2026-11-29)

## Evidence

The owner tested `feature/h36-c1-notepad-window-focus-consent` after pulling compatibility fix `26ff2723`.

- Focus module regression: **26/26 tests PASS** on the owner's Windows Python environment.
- Two attempts with Notepad **not yet opened** returned `H36-C1: notepad_missing; tidak ada aksi.` The owner confirmed Notepad was only opened afterwards.
- After opening one Notepad and typing the exact one-shot authorization `SETUJU`, the CLI returned `H36-C1: focus_verified; verified=yes.`
- Previous owner evidence includes an explicit declined focus request which returned `dibatalkan; tidak ada aksi.` No new crash is reported in the supplied run.
- This confirms the v1.3.1 / JSON protocol 2.6 fix works for the owner's **single Notepad terminal focus experiment**. `focus_verified` is the helper's explicit Agent Desktop post-action window readback, rather than a separate video/visual test.

## Scope accepted

**ACCEPTED:** The narrowly scoped H36-C1 **local terminal** consent-gated Notepad foreground focus with target revalidation and post-action verification. The absent-target case correctly fails closed.

**NOT ACCEPTED / NOT IMPLEMENTED:** Automatic window focus by model or Capri chat; generalized app/window controls; cross-process WinForms `PC OFF / READ-ONLY / PAUSED` ownership enforcement; exact live gesture-to-PC handoff for this action; physical input provenance; arbitrary clicking, typing, launch, close, file edits, screenshots, clipboard, or cloud UI data.

The native Capri GUI H36-B1 remaining scenarios (resume denied/accepted, STOP, gesture restart, startup reset) remain separate outstanding acceptance tasks. Do not infer H36-C2/H36-C3 readiness from this experiment.

## Next milestone

**H36-C2 — PC Session & Python Execution Bridge:** Authenticated local IPC to bind the WinForms PC session state and generation to a Python owner; revoke on PAUSED, STOP, cursor takeover, character switch or broken channel. Any future action needs fresh one-shot approval, strict target identity, a cooperative input lock and an operation-specific lease, with verification/no automatic retry. `open_palm` resumes Gesture only, never PC action permission.

## Checkpoint

Owner acceptance was recorded in a distinct checkpoint branch; retain PR #75 as Draft because the larger Assistant Tools execution integration is not complete.
