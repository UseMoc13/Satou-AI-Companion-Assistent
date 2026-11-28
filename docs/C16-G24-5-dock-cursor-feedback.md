# C16-G24.5 — Night City / Dock preview + custom cursor rate feedback

**Date:** 2026-11-28 (Asia/Jakarta)
**Branch:** `feature/c16-g24-5-dock-theme-cursor-feedback`
**Base:** `feature/c16-g24-4a-mapping-runtime-fixture-fix`
**Status:** **implemented / GitHub committed; owner Windows automated and physical acceptance PENDING**. G25 remains final release QA after this owner-requested enhancement.

## Previous milestone: real owner evidence, not just an expected test count

The owner log `Pasted text(20261128-053948).txt` on G24.4a confirms:
- G19.3 regression **27/27 PASS** (the formerly failed mocked mapped runtime case now OK).
- G24.4 theme **46/46 PASS**, G24.3 preview **43/43 PASS**, G24.2 keyboard **36/36 PASS**, S15 voice bridge **9/9 PASS**.
- G9 curated offline **1411/1411 PASS**, no camera, OS movement or cloud.
- `dotnet build` **SUCCESS**, one historical `CS0649` warning only.
- Avatar desktop smoke **940/940 PASS**.
- Actual camera theme appearance and native gesture/Mic acceptance were **not proven by this offline output**.

Do not regress those passing checks.

## Owner request / delivered G24.5

The user clarified that the compact burgundy-magenta/cyan Capri dock reference is a request to **change the actual app**, not to create an illustrative image. They also require a status label near the *real* Windows pointer on a confirmed gesture action rate limit, default text `Cooldown` but fully editable. Preferences must include font theme, ON/OFF, direction and adaptive edge-awareness.

### Camera preview visual style (third choice)

Settings > Capri > Gesture Control > Tema Camera Preview now includes:
1. Existing **Night City** (unchanged);
2. Existing **Modern Black** (unchanged);
3. New **Night City / Dock** (`night_city_dock`): maroon-black/navy base, magenta strip/pill, cyan micro indicators and footer/status frame inspired by the provided small Capri dock. Actual camera+skeleton+deadzone, F12, pose/action and quotas remain present. 240×180, 320×240, 480×360 and 640×480 remain supported.

The new ID is tightly allowlisted in Python `gesture_tuning_g15`, `gesture_preview_window_g243`, renderer `gesture_preview_themes_g244`, C# `CapriGesturePreferences` and the same separate consent dialog. It does not change camera permissions or how HIDE/OFF work. No external image/GUI resource is required.

### Display-only cursor rate-limit hint

Settings > Gesture Control adds:
- **Teks indikator ON/OFF** (default ON; creates no overlay until an approved session);
- **Teks custom** (default `Cooldown`, 1–24 visible letters/digits/spaces or `- _ . ! ?`; no path/script/control characters; blank invalid);
- **Tema font**: Night City / Bahnschrift (magenta), Modern Black / Segoe UI (neutral), Terminal / Consolas (cyan), Classic / Tahoma;
- **Arah label**: AUTO (default preference above), top, bottom, left, right. For any direction, the overlay can move to another side if the preferred candidate would leave the current display's working area (including negative monitor origins).

Source: `apps/satou-desktop/CapriGestureCursorFeedback.cs`. A tiny, no-activate **layered/transparent/click-through** WinForms HUD owned by Capri:
- Trigger: only the **verified** `[C16-G224] TRUE_RATE_DENIAL ...` line, after `ParseRateDenialStatus` strict grammar, and only if the matching managed gesture child is still running. No raw stdout, text, camera frame, HWND, cursor coordinate or raw gesture pose enters the overlay.
- The runtime emits bounded rate-denial markers; ordinary `mapped_cooldown`, dwell, full-but-idle quota, pose rearm and input handoff are **not** falsely shown as a rate rejection. The persisted label is visual text **only**, not a command interpreted from stdout.
- Visible for around 1.8 seconds since the last real denial, follows `Cursor.Position` read-only at most every 60ms while visible, then hides. Overlay is hidden on Stop/F12 end and disposed when the managed child really exits.
- The overlay does **not** call `Cursor.Position =`, inject clicks/keys, capture camera/audio, grant an action permission or operate on the avatar HWND. It cannot make a rejected rate-limited gesture execute.
- Font, label, direction and ON/OFF are saved in the existing local JSON; missing old fields load with safe defaults **in memory only** without overwriting other saved settings.

### Scope and safety

No changes to `MappedGestureGate` budgets, per-pose rate limits, gesture classifier, mouse/keyboard injection, G24.2 keyboard slots, voice/microphone hold ownership, F9/F12 or AI routing. No new permissions or cloud access. The same G20 explicit Start consent is still required before any actual camera/input session.

## Windows acceptance (new code NOT owner-verified yet)

From the repository root:

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g24-5-dock-theme-cursor-feedback

# Fully offline. NO camera, pointer movement, keyboard injection or overlay display.
powershell -ExecutionPolicy Bypass -File .\scripts\g24_5_windows_acceptance.ps1
```

Use `git switch feature/c16-g24-5-dock-theme-cursor-feedback` and `git pull --ff-only` instead of `--track` if the local branch already exists.

**New targets to confirm, not yet PASS:**
- G24.5 extended theme renderer **49/49** (previously 46 + 3), G24.3 preview **43/43**, G24.2 keyboard **36/36**.
- G9 curated offline **1414/1414** (previous 1411 + 3), G19.3 remains **27/27**, S15 voice bridge **9/9**.
- Desktop `dotnet build`: **SUCCESS** (preexisting `CS0649` warning may persist).
- Avatar smoke **952/952** (previously 940 + 12), no window/camera needed.

## Physical owner QA after offline green

1. Stop any previous Capri gesture process, launch `.\Start-Capri-Full.cmd` as an ordinary Windows user; open Capri Settings > Gesture Control. Confirm the third theme and the four cursor feedback settings render and their dropdowns do not collapse.
2. Select **Night City / Dock**, preview ON, Medium, TopMost OFF, save. Start after the usual local consent dialog. Verify magenta/dark dock-style header/footer, cyan details, actual skeleton, F12, pose and action. Repeat Small and Tiny for readable text. Check preview HIDE/OFF preserves gesture input and renders **no theme**.
3. Enable cursor feedback, custom text `Cooldown`, font Night City, AUTO. Set button/scroll rate limits to the **existing small safe preset** in Settings and perform an authorized harmless gesture in Notepad until Capri reports a real `BLOCKED CLICK/NAV` or `BLOCKED SCROLL`. The small label should appear near the pointer but not move, capture or click it. This is a *true* denial, not a full-but-idle quota.
4. Move pointer near top/bottom/left/right edges (and a secondary monitor if present). AUTO should start above when there is room and choose another side when needed. Try explicit left/right and observe fallback.
5. Set text to `Tunggu Dulu!`, font Terminal, position Right, save then STOP and start an **independently consented** session; verify new text/style and that the old text is absent. Disable text ON/OFF, restart and verify no overlay, but Capri's existing rate-limit status continues.
6. Confirm every overlay disappears on F12/STOP and does not steal focus/keys/physical clicks or stay stuck when the hand disappears; test regular Mic Hold/Release separately. Check no cursor stutter from the 60ms timer.
7. Test standard Night City/Modern Black as regressions, and leave existing voice, avatar, dock and keyboard unchanged.

**Measured output template:**
```text
G24.5 Python themes: __/49
G24.3 preview: __/43
G24.2 keyboard: __/36
G9 curated: __/1414
G19.3: __/27
Voice bridge: __/9
Desktop build: PASS/FAIL
Avatar smoke: __/952
Night City / Dock physical: PASS/FAIL
Rate hint true limit trigger: PASS/FAIL
Custom text/fonts/position/auto edge: PASS/FAIL
ON/OFF, TopMost & no focus/click capture: PASS/FAIL
HIDE/OFF preview, F12 + Mic hold: PASS/FAIL
Observed lag with hint enabled: YES/NO
```

Do not claim a stable G25 checkpoint or change `main` until owner verification. Preserve existing `.env` backups, custom packs, local files and other untracked content; never auto-clean/reset.
