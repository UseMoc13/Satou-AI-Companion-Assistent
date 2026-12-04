# C16-G24.5a1 — Hover button first-frame geometry fix

**Date:** 2026-11-28 (Asia/Jakarta)
**Branch:** `feature/c16-g24-5a1-hover-hitbox-init-fix`
**Base:** `feature/c16-g24-5a-rate-hint-hover-preview-controls`
**Status:** Targeted fix committed; owner Windows re-test **PENDING**.

## Exact owner Windows failure

Source: owner log `Pasted text(20261128-073446).txt`, executing `scripts/g24_5a_windows_acceptance.ps1` on G24.5a.

Passing before the failure: Python syntax, G23.3i–z tests, keyboard **36/36**, preview G24.3 **43/43**, camera theme G24.4/5 **49/49**.

Failed G24.5a `test_c16_g245a_preview_hover_controls.py`: **29 run, 3 failures, 0 errors**:
- `test_close_only_requests_normal_owner_loop_stop`: `apply_hover_action()` returned false.
- `test_maximize_dispatch_only_owned`: no `maximize` in fake guard commands (only `borderless_attempt`).
- `test_minimize_dispatch_only_after_mouseup`: no `minimize` in fake guard commands (only `borderless_attempt`).

Runner stops at first failed suite; full G9 **1443/1443**, desktop build and smoke **953/953** were **NOT executed by this G24.5a command**. Do not mistake a previous G24.5 1414/1414/952 PASS for a G24.5a PASS.

## Reproducible root cause

`PreviewHoverChrome.draw` had:

```python
if pointer_over is not True or not self.update_dimensions(frame):
    return frame
```

Python's short-circuit `or` prevented the geometry update whenever the cursor was outside the window on the first rendered frame. It left `width=height=0`. The `_on_mouse` callback then rejected later button press/release because `control_rects(0,0)` returns no valid hitboxes. All three actions consequently did nothing, even though the borderless guard had already been installed. This is a **production hover-control bug exposed by the test**, not a faulty assertion.

## Exact minimal repair

Only the UI-only method `PreviewHoverChrome.draw` changes functional behavior:

```python
if not self.update_dimensions(frame):
    return frame
if pointer_over is not True:
    return frame
```

Frame width/height now initialize on the first painted frame, even before a hover. **No rectangles/text are drawn** unless pointer is over the preview. Existing hitbox click down/up verification, owner-only Win32 HWND checks, rate gate, F12, keyboard, mic, and normal close/release logic are unchanged.

A regression assertion has been added to the **existing** `test_no_hover_does_not_paint`: first frame with pointer outside draws zero controls, yet initializes (240,180) geometry and can later recognize a valid `close` press+release. All three original failed tests remain present and unchanged. Total tests stay **29** (no artificial skips/count edits).

## Owner Windows retest

From the repository root:

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g24-5a1-hover-hitbox-init-fix

python -m unittest discover -s tests -p "test_c16_g245a_preview_hover_controls.py" -v

powershell -ExecutionPolicy Bypass -File .\scripts\g24_5a_windows_acceptance.ps1
```

For an already existing local branch use `git switch feature/c16-g24-5a1-hover-hitbox-init-fix` then `git pull --ff-only` rather than `--track`.

**Expected, NOT yet verified:** hover **29/29**, G24.5 themes **49/49**, preview **43/43**, keyboard **36/36**, G19.3 **27/27**, curated G9 **1443/1443**, desktop build **SUCCESS**, smoke **953/953**.

After automation, operator should verify with explicitly consented preview ON: native title bar hidden (when supported), button hover Minimize and Maximize/Restore work, Close cooperatively stops input and camera, F12 emergency stop still works, and HIDE/OFF remain inert. `TEST TEXT DI KURSOR · VISUAL SAJA` remains a separate display-only check; only actual `TRUE_RATE_DENIAL` triggers real custom Cooldown.

Never auto-merge, reset/clean local repo, or delete untracked files, .env backups, microphone settings or avatar assets. G25 remains pending owner acceptance.
