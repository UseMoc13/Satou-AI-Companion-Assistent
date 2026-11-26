# C16-PC-G2 — Agent Desktop scoped Notepad observation PoC

**Date:** 2026-11-26
**Branch:** `feature/c16-pc-g2-agent-desktop-observe`
**Parent/accepted checkpoint:** `checkpoint/c16-pc-g1-qa-20261126`
**Status:** **G2 read-only Windows QA accepted on 2026-11-26**: 16/16 fixed tests pass, Agent Desktop 1.3.1 installed, Notepad open → 1 window and 75 UI refs. Earlier failure and absent-Notepad negative test are documented below. Real PC input remains disabled.

## Owner acceptance — 2026-11-26 (G2 scope only)

**Windows evidence after the PC-lease fix:** `python -m unittest discover -s tests -p "test_c16_pc_g2_agent_desktop_observer.py" -v` ran **16 tests; OK** (0 failures). Confirmed installation: Node **v24.18.1**, npm **11.16.0**, `agent-desktop` **1.3.1**, JSON protocol **2.6**, Windows x86_64, `status.ok=true`, UIA accessibility **granted**, `automation/screen_recording=not_required`. Capri read-only probe returned `read_only_ok`. npm emitted a `postinstall` allow-scripts warning; despite it, CLI `version` and `status` worked. Do not claim native postinstall optimization has been approved.

**Notepad deliberately absent:** `--notepad-windows` completed `read_only_ok` with **count=0**; `--notepad-snapshot` returned `command_failed` because there was no matching Notepad UI. **This is an expected negative observation, not a successful snapshot.**

**Notepad explicitly open:** `--notepad-windows` completed `read_only_ok` with **count=1**; `--notepad-snapshot` completed `read_only_ok` with **ref_count=75**. Each observation had the explicit one-time `SETUJU` confirmation. This proves Notepad-scoped read-only UIA access on the owner's Windows, not correct target selection for future actions and not safety of mutations.

**Carry-forward regression evidence from owner previous G2 log:** G1 **11/11**, C16-1 **8 passed / 1 skipped** (symlink unavailable), S16 **92/92**, .NET build succeeded with existing CS0649, Desktop Smoke **625/0**. These regressions were not rerun in the final short 16-test message.

**G2 acceptance boundary:** Read-only Notepad observation **ACCEPTED**. No `click`, `set-value`, `type`, fullscreen screenshots, arbitrary PC automation, live Capri Chat/voice routing, webcam, model API, or cloud private data. Create an immutable-by-convention checkpoint branch after documentation; proceed with a separate G3 experimental branch only.

---

## Why this design

The owner accepted P1a automated Windows QA: **11/11 G1 tests**, **8/9 C16-1 passed + 1 symlink skipped**, **92/92 S16 A1–A9**, `.NET` Desktop build success (pre-existing CS0649 warning `SettingsForm.receiveFacts`), and desktop smoke **625 checks / 0 failures**. No live GUI/microphone/camera QA was included in that evidence. A permanent recovery branch `checkpoint/c16-pc-g1-qa-20261126` points to the documented accepted G1 commit.

New priority: prove that Vercel Labs `agent-desktop` can observe a known synthetic Notepad UI on Windows 11 before connecting real clicks, chat/voice, a model, or gesture. `agent-desktop` is a UIA tool, **not** a model or autonomous planner.

## Implemented, by design intentionally read-only

- `satou/control/agent_desktop_observer_c16.py`: explicit, narrowly scoped `ObservationKind.WINDOWS` or `ObservationKind.SNAPSHOT` observations of `notepad.exe` only. `--app notepad.exe` is hard-coded; no user-defined commands, executable targets or UI refs.
- Requires an explicit `ExclusiveControl` **PC-mode lease** from the G1 gate. Both `control.mode is ControlMode.PC` **and** `lease.mode is ControlMode.PC` must hold, in addition to matching the controller generation. OFF, GESTURE, pending transitions, or revoked leases must deny. A lease revoked during a call discards the response. The lease is an internal state gate, **not cryptographic authentication and not a security boundary against hostile Python code**.
- Uses installed `agent-desktop` CLI with `shell=False`, fixed argv, 10-second timeout, and bounded JSON envelope; CLI failures are categorized. No `click`, `type`, `launch`, `screenshot`, clipboard, MCP server, LLM or camera calls in this module.
- Reads Notepad window metadata / accessibility tree in the **local process memory only**, then returns a sanitized `ObservationSummary` containing `kind`, `ok`, `count` and constant `reason`. **No window title, text, element ref, screenshot, raw JSON, exception detail, stderr or debug trace is printed or retained in the returned object.**
- Manual CLI requires exact `SETUJU` consent each time, and only permits two explicit options. It creates a one-shot read-only PC session that is shut down before exit. It does NOT attach to Capri's running UI or affect live Python VoiceEngine.
- `tests/test_c16_pc_g2_agent_desktop_observer.py`: **16 offline tests** with fake subprocess responses validating fixed Notepad argv, failure sanitization, lease denial/revocation, output bounds and no default execution. Tests must run on Windows before acceptance.

This is a **read-only preview**. It does not prove the user-facing runtime is safe to give PC control or that cancel can preempt a blocked OS accessibility call. Those require later executor/process ownership, watchdog and physical key/mouse release.


## Owner Windows G2 first-run evidence and fix

Owner log dated **2026-11-26**, from branch `feature/c16-pc-g2-agent-desktop-observe` before the follow-up fix:

- G2 **14 run, 1 failed**. `test_gesture_lease_is_denied` expected `PermissionError` but observer erroneously accepted a valid GESTURE lease and proceeded to binary lookup. **Root cause:** the prior condition relied only on `control.allows(lease)`, which returns true for an authorized lease of **either** active mode. This was a real capability-boundary bug and must not be treated as a false-positive test.
- Existing G1 **11/11 passed**, C16-1 **8 passed / 1 symlink skipped**, S16 **92/92 passed**, .NET build succeeded with pre-existing `CS0649`, and Desktop Smoke **625 checks / 0 failures**.
- Agent Desktop probe returned `not_installed`; explicitly approved `--notepad-windows` and `--notepad-snapshot` also returned `not_installed`, **count=0**. Thus the real Agent Desktop UIA interface and Notepad identity **remain untested**. This is not a successful observation.
- **Patch:** observer now requires `control.mode is ControlMode.PC`, a `ControlLease` instance with `lease.mode is ControlMode.PC`, and `control.allows(lease)` before executable lookup. Original failing test retained. Added two focused denial tests for active Gesture mode and forged/invalid leases. **16 total G2 tests expected, pending owner rerun.**
- G1 checkpoint `checkpoint/c16-pc-g1-qa-20261126` is unchanged. No desktop input, camera or cloud capability was enabled.

## Hardware owner acceptance (Windows PowerShell)

Check the branch and local untracked files before switching; **do not delete or reset owner data.**

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-pc-g2-agent-desktop-observe

python -m unittest discover -s tests -p "test_c16_pc_g2_agent_desktop_observer.py" -v
python -m unittest discover -s tests -p "test_c16_pc_g1_control_foundation.py" -v
python -m unittest discover -s tests -p "test_c16_1_capri_integration_audit.py" -v
python -m unittest discover -s tests -p "test_s16_a*.py" -v
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
```

**Expected regression target (confirmed for G2 on 2026-11-26):** 16 G2 tests; original 11 G1 tests; C16-1 8 passes and possibly one skipped; S16 92; desktop smoke at least existing 625/0. Prior success is evidence for G1 only, **not a claim about G2**.

## Optional Agent Desktop P1b Windows PoC

1. Check official source and release; do not disable Windows Smart App Control or antivirus protections merely to launch an unsigned binary. Official source: https://github.com/vercel-labs/agent-desktop, docs: https://agent-browser.dev/desktop/installation. If already installed, skip installation. Avoid putting npm install into Capri startup.
2. With Node 18+ available, use an approved environment; confirm installed `agent-desktop version` and `agent-desktop status`. Pin the version under evaluation and record it in a local QA log **without desktop content**; v1.3.1 is an example version, not an instruction to downgrade a newer verified version.
3. Open **a new EMPTY Notepad** and no personal documents. Shut down other sensitive windows if possible. For limited observation use one of:

```powershell
python -m satou.control.agent_desktop_probe_c16
python -m satou.control.agent_desktop_observer_c16 --notepad-windows
python -m satou.control.agent_desktop_observer_c16 --notepad-snapshot
```

The last two require typing `SETUJU` each time. They return only a count and a reason category. No input action is executed. **Do not send raw outputs of direct `agent-desktop snapshot` commands, window titles or screenshots to external LLMs.**

4. If `command_failed`, the app identity may differ on modern Windows Notepad, a UIA operation may time out, or the installed version's flags may have changed. **Do not silently widen scope to all apps or full desktop**, and do not report success based only on `status`.
5. Test launch/typing manually **only in a later explicitly reviewed stage**, behind a visible task-approval protocol and correct stop-release mechanism.

## Specific Windows risk: background focus

Issue https://github.com/vercel-labs/agent-desktop/issues/567 reports that ostensibly headless UIA mutations can unexpectedly activate background windows. Read-only `snapshot` does not prove mutations won't steal focus. G2 deliberately performs **no mutations**. Before G3 input actions, verify whether the version selected addresses the issue, and conduct real Windows foreground/focus regression with Capri's overlays.

## Documentation and rollback

- Preserve the G1 checkpoint branch: `checkpoint/c16-pc-g1-qa-20261126`.
- Do not merge G2 into G1; G1 is the accepted recovery point.
- On a clean working tree or when local changes are accounted for, switching back to G1 is a non-destructive rollback. Do not use `git clean`, `git reset --hard` or `git add -A` with owner backup files.
- Update `docs/PROJECT_STATUS.md` and `docs/CAPRI_FEATURE_REGRESSION_BASELINE.md` after every confirmed owner QA.
- Keep S16 synthetic-only cloud rule. No cloud provider, camera frame, real desktop content, personal memory or voice transcript leaves the laptop.

**Next if Windows G2 passes:** limited PC executor with explicit per-action approval and deterministic Notepad-only actions, then MediaPipe local PoC, then Capri GUI integration and only one active controller at a time. No production model routing until separately reviewed.
