# C16 G24.4a — G19.3 synthetic mapped-runtime regression repair

**Date:** 2026-11-28 (Asia/Jakarta)
**Source branch:** `feature/c16-g24-4-preview-night-city-modern-black`
**Repair branch:** `feature/c16-g24-4a-mapping-runtime-fixture-fix`
**Status:** **targeted test-source repair committed; owner Windows rerun PENDING / G25 NOT started**.

## Actual owner Windows evidence

On G24.4, the owner ran `scripts/g24_4_windows_acceptance.ps1` from Windows.
Focused G24.4 theme tests **46/46 OK**, G24.3 preview **43/43 OK**, G24.2 keyboard **36/36 OK**, S15 voice bridge **9/9 OK**, and the G23-specific focused tests displayed OK. G9 offline run failed at:

```text
test_c16_g193_mapping_runtime_optin.py
observed=27 expected=27 failures=1 errors=0
test_approved_fake_g14_runtime_actually_selects_mapping_gate
[G24.4] FAILED: Offline gesture regression (expected 1411/1411)
```

The G9 curated runner stops on the first failed suite. Thus **1411/1411 was NOT reached**; neither the subsequent desktop .NET build nor the **940/940** desktop smoke was executed by that acceptance command. This log contains no individual unittest traceback, so the precise failing assertion is not yet directly observed. Do not call the G9 result PASS.

## Diagnosis grounded in source

`tests/test_c16_g193_mapping_runtime_optin.py` exercises the real `run_g14` mapped-gate selection using `TestCV` from `test_c16_g14_three_gesture_desktop.py`. That historical synthetic OpenCV implementation supports the old G14 raw preview but **does not implement `resize`, `rectangle`, `line`**, which the new G24.4 `render_preview` uses when the default preview is shown. In the synthetic loop this can raise `AttributeError` and result in `session_runtime_failed` before the intended mapped-gate assertion, independent of the real Win32 camera/display pipeline. This is a source-based likely root cause, pending isolated traceback confirmation.

## Small, isolated repair

Only `tests/test_c16_g193_mapping_runtime_optin.py` is changed. For the **single test** `test_approved_fake_g14_runtime_actually_selects_mapping_gate`, patch the G24.4 renderer with a synthetic identity renderer. Preserve:
- The existing approved real `run_g14` construction path and SHOWN preview / ESC lifecycle;
- `MappedGestureGate` constructor count exactly 1, session does not end in `session_runtime_failed`, and camera mock is released;
- An additional assertion that the theme presentation hook is **actually exercised** in the SHOWN mock.
- All other G19.3 tests and the 46 dedicated G24.4 theme renderer tests remain unchanged.

**No runtime, camera, MediaPipe, renderer, keyboard slots, mouse, mapping, Mic, F12, privacy, API, C#, or gesture permission source is changed.** Never silence or skip the G19.3 gate assertion to make counts green. This repair does not claim that an unrelated subsequent offline suite cannot fail.

## Windows acceptance (offline, no physical camera or OS input)

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g24-4a-mapping-runtime-fixture-fix

# Focus on the formerly failing test file first.
python -m unittest discover -s tests -p "test_c16_g193_mapping_runtime_optin.py" -v

# Full safety regression (expected 1411/1411; not yet observed after repair).
python -m satou.control.gesture_qa_bundle_g9 --offline

# Covers all G24.4 targeted Python tests, G9, dotnet build and 940 smoke.
powershell -ExecutionPolicy Bypass -File .\scripts\g24_4_windows_acceptance.ps1
```

If local branch already exists, use `git switch feature/c16-g24-4a-mapping-runtime-fixture-fix` then `git pull --ff-only` instead of `--track`. Do not reset, clean, delete, auto-merge or overwrite unrelated untracked user files.

**Targets before G25 stable checkpoint**: G19.3 **27/27**, G24.4 **46/46**, G24.3 **43/43**, G24.2 **36/36**, G9 **1411/1411**, voice bridge **9/9**, .NET build **SUCCESS**, avatar desktop smoke **940/940**, then actual authorized camera ON/HIDE/OFF themes and keyboard/mouse/scroll/Hold-to-Talk/F12 physical checks from [G24.4 manual checklist](C16-G24-4-preview-night-city-modern-black.md).

**G25 remains the ONLY next milestone** once owner Windows regression and physical acceptance are recorded. The previous Hold-to-Talk Hold/Release scope is accepted; no added Mic behavior or generic Discord pointer workaround.
