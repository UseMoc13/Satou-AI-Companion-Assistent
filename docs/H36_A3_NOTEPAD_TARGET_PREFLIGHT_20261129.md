# H36-A.3 — Notepad Target Preflight & Clear Failure Reason (2026-11-29)

## Owner Windows observation

In the live Capri Tool Palette on `feature/h36-agent-desktop-capri-readonly-tools`, `agent_desktop_status` returned `{"ready":true,"reason":"read_only_ok"}` and the runtime stayed alive. `agent_desktop_notepad_summary` returned `{"ok":false,"element_count":0,"reason":"command_failed"}`. There is no evidence in this turn that a Notepad window was open; do **not** label this a confirmed library bug or assume that successful status proves a target window exists.

This matches the previously accepted [C16-PC-G2 real Windows finding](C16_PC_G2_AGENT_DESKTOP_OBSERVATION.md): with Notepad absent, the fixed `snapshot --app notepad.exe -i --compact` returned `command_failed`; with **one Notepad window open**, manual UIA snapshot returned `read_only_ok` with 75 refs in that earlier session. The count is not a guaranteed present-day value.

## Patch

`satou/tools/agent_desktop_readonly_h36.py` now runs only these two hardcoded read-only commands, within the *same* per-invocation G7 input lock and C16 PC lease, after the existing one-shot Capri permission popup:

1. `list-windows --app notepad.exe` → local sanitized **count only**.
2. If count=0: return `notepad_missing` without running snapshot. If count >1: return `ambiguous_notepad` without guessing a target. If the list command itself fails, retain a bounded failure code.
3. Only with count=1: `snapshot --app notepad.exe -i --compact` and return its sanitized element count. A window closing between these commands can still yield `command_failed` safely. Success requires `ObservationKind.SNAPSHOT`.

No screenshot, window title, file path, raw tree, clipboard, desktop input, cloud, arbitrary CLI argument, PC app launch or auto-retry was added. Existing `OFF` default, tool permission, and no-leak privacy gates remain.

## Offline QA and owner acceptance

- Tests add absent / multiple windows / Notepad disappearing scenarios and adjust single-window success and hostile output checks to cover two CLI phases; H36 test total **16**.
- Windows and Ubuntu focused tests + C16 regression and WinForms build continue via `.github/workflows/h36-agent-desktop.yml`. Do not claim a native Notepad UIA test from CI mocks.
- To accept on Windows: **manually** open one blank Notepad, close any other Notepad windows with private text, keep Gesture OFF, restart Capri after pulling, then approve `agent_desktop_notepad_summary` once from Tool Palette. Expected is a positive element count with `read_only_ok`, but not a fixed value. With Notepad closed, expect `notepad_missing`, not a crash. Rejecting approval must perform no UIA call.
- If it still returns `command_failed` while one Notepad is visibly open, use the existing one-shot safe observer `python -m satou.control.agent_desktop_observer_c16 --notepad-windows` (requires `SETUJU`) to see count only. Never post raw `agent-desktop snapshot` JSON: it can contain private window text.
- Mark native acceptance only after actual user evidence. Preserve prior H36 checkpoints, Supertonic 6-step production, Gesture 702+ QA, and untracked owner backups.

## Automated QA evidence

- [H36 CI 46283387142](https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46283387142): **3/3 jobs passed**, Windows/Ubuntu Python **144/144** each (H36 16, C16 G2 16, G3 16, G4 30, G5 31, G5.1 27, H34B 5, GUI catalog 3), Windows .NET 10 desktop build and hold-menu preference smoke.
- These are local-only synthetic tests; do not conflate with owner live Notepad UIA permission acceptance. No real window content was processed by CI.

## Owner closure note (2026-11-29)

The owner confirmed their failed snapshot happened because Notepad was not open, then reported a **successful live Capri** status tool and Notepad summary (`ok: true`, **75 elements**), with Capri F9-ready and **16/16 local tests PASS**. Therefore the H36-A *read-only tool integration* is accepted for this explicitly limited scope. See [owner acceptance record](H36_A_READONLY_OWNER_ACCEPTANCE_20261129.md). The H36-B0 rectangular menu and all future active PC control remain separate acceptance gates.
