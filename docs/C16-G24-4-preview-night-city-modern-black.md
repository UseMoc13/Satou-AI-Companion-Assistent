# C16 G24.4 — Camera Preview Themes: Night City & Modern Black

**Date:** 2026-11-28 (Asia/Jakarta)
**Branch:** `feature/c16-g24-4-preview-night-city-modern-black`
**Base:** `feature/c16-g24-3-camera-preview-layout-visibility`
**Release status:** **implemented and committed, owner Windows automated and physical QA pending**.
**Next and ONLY planned gesture milestone:** **G25 Final QA & Stable Checkpoint**.

## Owner's final gesture scope decision

The owner reported G24.3 working well and narrowed the remaining roadmap
to **Camera Preview themes** and **Final QA/Checkpoint**. Gesture Hold-to-Talk
is accepted in its existing Hold-to-record / Release-to-submit form; hand
disappearance is expected to release/cancel the gesture-owned recording
according to existing G23 owner policy. Do not add more Mic behavior or
make new gesture actions mandatory. Additional live preview toggle,
multiple mapping profiles, custom free-position saving, universal mouse
bypass and other optional features are **not release blockers**.

G24.4 implements the THEME milestone only. G25 is NOT yet claimed done.

## G24.4 delivery

**Capri Settings > Gesture Control > Tema Camera Preview** now has:

1. **Night City** (default). Deep indigo HUD, cyan accent rail, violet
   corner brackets, LIVE/F12 badge, bounded status labels.
2. **Modern Black**. Graphite/charcoal HUD, neutral white text, thin
   monochrome rules and minimal decoration.

This is a real difference in the image presented by
`cv2.imshow`: `gesture_preview_themes_g244.render_preview` composes
the local flipped camera frame, existing skeleton and thumb deadzone,
theme-specific header/footer, selected pose, action, state, cursor
landmark, move/click/scroll counts and bounded rate/rearm hints.

The frame is scaled to one of the four existing G24.3 display presets
240×180, 320×240, 480×360 and 640×480. Letterbox preserves aspect ratio
when the camera is not 4:3. Compact sizes intentionally display fewer
labels to keep the image visible. All text is sanitized and clipped to
the available width. No image is sent to stdout, voice, cloud, logs or
LLM; all drawing remains in the authorized local gesture process.

**Best-effort titlebar styling:** G24.4 also attempts Windows DWM
dark titlebar / caption, border and text colors matching the selected
theme, **only after verifying the HighGUI preview HWND belongs to the
gesture Python child process**. This is cosmetic, not a new TopMost
permission, and never touches the Capri avatar HWND. If Windows/DWM
does not support the attributes, the frame HUD still renders. The
native OpenCV window/chrome remains HighGUI; this milestone does not
claim a fully custom WinForms-hosted preview or hide the Win32 close
button.

## Invariants deliberately unchanged

- Camera capture, MediaPipe inference, pose classifier, gesture mapping,
  G24.2 Keyboard Slots 1–5, scroll/cursor smoothing, F12/Stop, physical
  pointer takeover, explicit session consent and existing Mic Hold-to-Talk
  are unchanged.
- **ON**: draw themed frame no more often than the existing <=14fps
  preview paint budget.
- **HIDE**: owned window remains hidden, **zero theme canvas rendering
  or imshow**. Gesture and camera still active.
- **OFF**: no preview HWND, no image theme canvas and no imshow. Gesture
  and camera still active.
- Existing 4 sizes, four screen corners, and Capri-avoiding optional
  Always on Top remain independent of theme choice.
- Changing theme / preview mode / sizing requires Save and **next
  separately consented Start**. Saving never opens the camera.
- The same `capri-gesture-preferences.json` persists the new
  `PreviewTheme` init-only string. Older G24.3 JSON without it loads
  `night_city` **in memory only**, preserving user fields and file
  until explicit Save. Unknown IDs reject the new profile.
- Parent-to-child G20 positional schema adds theme ID at position 26
  (previous G24.3 format was 25), **before** the optional G19 mapping
  suffix (new length 28). Both Python and parent C# allowlist exactly
  `night_city` and `modern_black`; old 25-argument sessions continue
  using Night City. Camera cannot start on malformed flags.
- During audit of this change, the existing G24.3 parsing bug was
  corrected: both Drag and Scroll rate-window values are now
  preserved in 21/25/26-argument profiles instead of silently
  reverting when any preview settings were present.

## Native Windows acceptance

From the repository root:

```powershell
git fetch origin
git switch --track origin/feature/c16-g24-4-preview-night-city-modern-black
powershell -ExecutionPolicy Bypass -File .\scripts\g24_4_windows_acceptance.ps1
```

If already on this branch:
```powershell
git pull --ff-only
powershell -ExecutionPolicy Bypass -File .\scripts\g24_4_windows_acceptance.ps1
```

**Targets, NOT YET owner-confirmed:**

| Check | Target |
| --- | --- |
| G24.4 synthetic theme and dark-caption tests | **46/46** |
| G24.3 preview lifecycle retained | **43/43** |
| G24.2 keyboard slots retained | **36/36** |
| G9 curated offline gesture regression | **1411/1411** |
| S15 voice bridge | **9/9** |
| `dotnet build` Satou.Desktop | SUCCESS (old CS0649 may warn) |
| Avatar desktop smoke | **940/940** |

Acceptance script is **offline**: it must not launch an actual
webcam, change Windows TopMost, or generate any real OS input.

## Native manual acceptance

1. Stop the old gesture with F12/STOP. Start
   `.\Start-Capri-Full.cmd` as a normal Windows user.
2. Capri > Settings > Gesture Control: choose **Camera Preview ON**,
   **Night City**, **Sedang**, upper-right, TopMost OFF. Save.
   Start a newly approved Gesture Control session.
3. Verify the actual preview now has a **cyan/violet Night City frame**,
   LIVE/F12 header, pose/action/status HUD, hand skeleton and deadzone.
   Move between Open Palm, Shaka, fist; no unintended key/click/scroll.
4. Stop. Choose **Modern Black**, Save, then start a fresh consented
   session. Verify true monochrome/graphite HUD, minimal chrome, and
   that the *camera detection/input* responds identically.
5. For each theme, sample **Sangat kecil**, **Kecil**, **Sedang**,
   **Besar**, and a 16:9 camera if available. Text should stay inside
   frame; camera should not be stretched.
6. Check optional Always on Top ON while Capri avatar is near the
   preview corner. Preview must **not move/occlude Capri** when the
   parent window rect is available. Titlebar dark styling may vary
   by Windows version; no change to avatar's own z-order.
7. Switch to **HIDE** then **OFF** with each skin: no image should
   appear, but gesture/cursor/keyboard should continue to work and
   `mode=hidden`/`mode=off` should remain distinct in G19.4
   performance status. HIDE/OFF must not render a theme.
8. Confirm gesture **Hold-to-Talk** still starts on Hold and ends on
   Release. Check natural hand loss releases/cancels only its
   gesture-owned capture, not an F9 manual recording.
9. Finish with F12 (and STOP) from visible/hidden states and confirm
   camera stops, keyboard/hold input releases and Capri chat/voice/
   avatar continue unaffected.

A user report of visual functionality is meaningful physical evidence;
do not automatically claim all 1411 offline tests or all 940 desktop
smoke checks passed unless the actual Windows console reports them.

## Manual QA evidence/report template

```text
G24.4 Windows automated:
G24.4 themes: __/46
G24.3 preview: __/43
G24.2 keyboard: __/36
G9 offline: __/1411
Desktop build: PASS/FAIL
Desktop smoke: __/940
Night City preview: PASS/FAIL
Modern Black preview: PASS/FAIL
Sizes & position & TopMost/Capri: PASS/FAIL
HIDE/OFF no theme drawing: PASS/FAIL
Gesture F12 + Mic Hold/Release: PASS/FAIL
Measured stutter: ON __ / HIDE __ / OFF __
```

## Modified surfaces

- `satou/control/gesture_preview_themes_g244.py`: two distinct
  bounded OpenCV HUD visual languages, letterbox and sanitization
- `satou/control/gesture_preview_window_g243.py`: optional
  DWM-owned dark caption; existing TopMost and avatar guard untouched
- `satou/control/gesture_runtime_g14.py`: theme only on actual ON
  preview paint and new 28-arg mapped CLI
- `satou/control/gesture_tuning_g15.py`: strict 26-arg theme support,
  preserve 21/25/26-arg action rate periods
- `apps/satou-desktop/CapriGesturePreferences.cs`: validated
  persist/legacy JSON
- `apps/satou-desktop/SettingsForm.cs`: Night City/Modern Black picker
- `apps/satou-desktop/CapriGestureProcess.cs`: frozen theme arg and
  human-readable session Start status
- `apps/satou-desktop/CapriGestureConsentDialog.cs`: show active
  Night City/Modern Black and distinguish ON/HIDE/OFF in approval popup
- `tests/test_c16_g244_preview_themes.py`: 46 synthetic assertions
- `apps/satou-desktop-smoke/Program.cs`: 10 profile/migration/consent checks
- `satou/control/gesture_qa_bundle_g9.py`: suite allowlist
- `scripts/g24_4_windows_acceptance.ps1`: acceptance script

## Only remaining gesture milestone

**G25 — Final QA & Checkpoint.** After actual G24.4 owner tests,
update README, PROJECT_STATUS, C16 tracker and original G17–G25 plan,
capture full existing keyboard/mouse/scroll/Mic/preview regression,
verify dedicated Stop/Release safety, create a **stable feature
checkpoint**; never auto-merge to main or wipe user files.

Not in this final gesture plan: additional Mic functionality beyond
Hold/Release/hand-loss release, direct live preview toggle, arbitrary
keyboard macros, universal Discord/Steam mouse injection, multiple
mapping profiles, or new feature work disguised as release blockers.
