# C16-PC-G3 — Notepad semantic action capability preflight

**Date:** 2026-11-26
**Branch:** `feature/c16-pc-g3-notepad-action-preflight`
**Accepted parent:** `checkpoint/c16-pc-g2-readonly-qa-20261126` (G2 owner QA accepted)
**Status:** G3 **read-only owner QA accepted** (2026-11-26): 16/16 G3 tests, 16/16 G2 regression, observed 1 Notepad window / 86 refs / 95 nodes / 1 text role / 2 SetValue / 82 Click. No PC input implemented.

## C16-PC-G3 — Windows acceptance, 2026-11-26

**Owner QA:** G3 offline `test_c16_pc_g3_notepad_preflight.py`: **16/16 passed**, 0 failures. G2 regression `test_c16_pc_g2_agent_desktop_observer.py`: **16/16 passed**. These are the only suites rerun in this G3 log; existing G1 11/11, C16-1 8 pass/1 symlink skipped, S16 92/92, .NET success and desktop smoke 625/0 are carried forward from previous G2 acceptance, **not retested in the latest log**.

**Real one-time local Notepad capability preflight:** user entered `SETUJU` with one Notepad open, result `read_only_ok; ok=true; windows=1; refs=86; nodes=95; text_roles=1; set_value_actions=2; click_actions=82`. This proves capability enumeration for the open Notepad window on the owner's Windows environment; **not** evidence that either SetValue target is the document edit area or that modifications can be safely made.

**Acceptance boundary:** G3 **accepted for read-only semantic capability inventory only**. It did not click, type, set text, screenshot, send cloud data, or activate a Capri production control route. Future action prototype requires a separate branch and explicit additional permission; the G3 snapshot target values must not be logged or sent to Free Tier APIs.

---

## Evidence and checkpoint lineage

The owner proved the G2 PC-only lease fix via **16/16 Windows Python tests OK**. Agent Desktop 1.3.1, Node v24.18.1 and npm 11.16.0 are installed; status reported Windows x86_64 accessibility `granted`; Capri probe returned `read_only_ok`.

Two deliberate observations:
- With **Notepad absent**, `--notepad-windows` returned 0; snapshot gave `command_failed` (expected target missing, not an observation success).
- With **one Notepad open**, list returned **1 window**, snapshot returned **75 UIA refs** and `read_only_ok`, with exact manual `SETUJU` for each.
G2 never clicked, typed or uploaded any content. The npm postinstall script was not approved, but CLI version/status succeeded; no inference about optimized native-launch postinstall.

The G1 checkpoint remains `checkpoint/c16-pc-g1-qa-20261126`. G2 checkpoint is `checkpoint/c16-pc-g2-readonly-qa-20261126`. G2 accepted **read-only** functionality; action safety, Windows focus behavior and production routing remain unverified.

## Purpose of G3: select a safe action mechanism before acting

Per Vercel Agent Desktop official Windows documentation:
- `snapshot --app notepad.exe -i --compact` provides scoped accessibility data, element refs and advertised actions; it is an observation, not a command to act.
- `set-value REF ...` is a semantic UIA action and can work headless for supported elements.
- `type REF ...` requires `--headed` on Windows and synthesizes keyboard input.
- Nominally headless UIA actions can still interfere with window focus in some builds; issue https://github.com/vercel-labs/agent-desktop/issues/567 is a reason for additional real Windows foreground QA.
Official references: https://agent-browser.dev/desktop/platforms/windows , https://agent-browser.dev/desktop/commands/interaction .

We must know whether a Notepad edit target exposes `SetValue` before designing a restricted, explicitly approved text-write action. **Neither a successful snapshot nor an action's presence guarantees that writing is safe or supported**.

## New module

`satou/control/agent_desktop_preflight_c16.py` is an opt-in, one-shot **read-only** capability census:

1. Check that `ExclusiveControl` active mode is PC and `ControlLease` also carries PC capability, with valid generation. OFF, Gesture, pending transitions or revoked leases are denied *before* binary lookup.
2. Require exact manual `SETUJU` when invoked through the CLI; no auto-start, no cloud model.
3. With fixed `agent-desktop list-windows --app notepad.exe`, require **exactly one** Notepad window. 0 returns `notepad_missing`; 2+ returns `ambiguous_notepad` and never snapshots.
4. With fixed `agent-desktop snapshot --app notepad.exe -i --compact`, parse one bounded JSON envelope locally, confirm complete tree/ref count and bound scanned nodes (5,000).
5. Return **only** numeric counts and constant statuses: windows, refs, nodes, role candidates for text, `SetValue` actions, `Click` actions. No window titles, document names, element refs, text contents, raw snapshot, screenshots or stderr are returned or logged.
6. Use subprocess `shell=False`, a 10-second timeout per read, no automatic retry, and revalidate lease after each subprocess returns. A mode switch discards observations.
7. Never run `set-value`, `click`, `type`, `launch`, `focus`, clipboard access, browser/URL or camera.

`tests/test_c16_pc_g3_notepad_preflight.py` contains **16 isolated mock tests** for the above safety and parsing boundaries. The G3 module is not connected to Capri Chat, VoiceEngine, UI, avatar, or any model.

**Important limitation:** this census does not prove Notepad's document is empty/unsaved, nor does it authorize action on any ref. The preflight checks **roles and capability counts**, not semantic target identity. True safe writing requires a separately audited action gate (correct target and empty-document verification, task-specific owner approval, no cross-app scope, bounded text fixture, fail-closed if unsupported).

## Windows QA instructions

In PowerShell, **keep untracked owner files safe**; no git cleaning, hard reset or global staging:

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-pc-g3-notepad-action-preflight

python -m unittest discover -s tests -p "test_c16_pc_g3_notepad_preflight.py" -v
python -m unittest discover -s tests -p "test_c16_pc_g2_agent_desktop_observer.py" -v
python -m unittest discover -s tests -p "test_c16_pc_g1_control_foundation.py" -v
python -m unittest discover -s tests -p "test_c16_1_capri_integration_audit.py" -v
python -m unittest discover -s tests -p "test_s16_a*.py" -v
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj

# With exactly ONE new, otherwise empty Notepad window open:
python -m satou.control.agent_desktop_preflight_c16 --notepad-capabilities
```

Expected: **16 G3 tests** (not yet run on owner Windows), 16 G2, 11 G1, 8 C16-1 passes + 1 symlink skip depending on Windows permissions, 92 S16 tests, .NET successful (existing CS0649 possible), desktop smoke baseline 625/0. Do not claim acceptance before logs.

The last command must require `SETUJU` and print sanitized counts only. Record `text_roles`, `set_value_actions`, `click_actions` and whether `ok=true`; do **not** share raw Notepad tree JSON, screenshot or user window content. Zero `set_value_actions` is **not** automatically a bug; it informs the next action design.

## Next gated phase

If G3 passes, **G4** is a controlled single-action Notepad fixture PoC. It must prove target identity, empty/untitled document preconditions, strict action allowlist, separately explicit approval (different from read-only consent), ability to terminate/release control and no focus surprises. Never automatically broaden to all windows or fall back to unscoped keyboard input.

Gesture PoC with MediaPipe/OpenCV follows in a separate isolated adapter; PC and Gesture cannot own input simultaneously. S16 privacy remains **synthetic-only** for cloud and all real UIA, mic, camera, memory, files and tool data remain local. Preserve G1 and G2 checkpoints independently.
