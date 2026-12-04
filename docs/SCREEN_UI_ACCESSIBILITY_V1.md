# Satou Screen UI Accessibility v1 — S9

This is a read-only local Windows UI Automation experiment. It complements (not
replaces) Screen Search OCR. It can find **named** buttons, menu items, text
labels, hyperlinks and common Windows UIA controls. Some apps (games, custom
canvas UIs, browser internals) will expose few/no useful labels.

## Install

From the existing Satou virtual environment on Windows:

```powershell
pip install -r requirements-ui.txt
```

Enable `SATOU_WINDOW_INSPECTION_ENABLED=true` in your local `.env`.
This is the existing window metadata opt-in; screenshot flags are not needed.

## Use

```powershell
python -m unittest tests.test_ui_accessibility_s9 -v
python -m unittest discover -s tests -v
python main.py
```

Inside Satou type `/screen ui-find "Save"` (or `/screen ui-find "File"`).
When the prompt requests uppercase `YA`, put your mouse **over the
application you want to inspect**, without clicking, and use the keyboard
to confirm in the terminal. The API reads the top-level window *under the
cursor at the moment permission is granted*, not the terminal/foreground
window. The cursor must remain over that app; if it is over the terminal, the
terminal is scanned. Position the mouse before pressing Enter on the approval.
You may instead test in Notepad with a recognizable text/control label.

Output contains matching UIA role, accessible label and screen coordinates.
Labels may include private content. No data is stored, logged to personal
memory, sent to Ollama, or uploaded. Do not paste private UI labels elsewhere.

## Safety boundary and limitations

- Separate per-operation terminal `YA`; lowercase input/denial does nothing.
- No screenshot, no mouse/keyboard automation, no focus, no edit, no click.
- Reads the UIA Name, ControlType and bounding rectangle; deliberately does
  NOT read editable field values and excludes Edit names.
- Search only: traversal bounded at 180 nodes, depth 5, at most 15 results.
  Some controls can block or be inaccessible; this is an initial Windows
  experiment, not a guaranteed real-time API with a hard timeout.
- The window under the pointer may be a different app than intended: check
  your cursor carefully. Sensitive apps can reveal accessible names.
- No accessible labels? Use `/screen find-crop` for visible text instead.
- Future actions (click/typing) are not implemented or implicitly authorized.

## Test targets

Open Windows Notepad, Calculator, File Explorer, or a browser toolbar. Try
`/screen ui-find "File"` and `/screen ui-find "Save"` for controls with
accessible labels. Verify denial first; then approved detection. Test an
unsupported app to check clean no-match behavior. Report terminal results
after reviewing them for private information.

## v1.1 — Explorer label diagnosis

Previous testing scanned 27 or 99 UIA nodes and returned no matches for
`/screen ui-find "File"`. This is expected if the app contains no accessible
label with the literal substring `File`. Pointing at a **folder icon** does
not search the folder automatically: the query must match its accessible name.

For Windows File Explorer:
1. Open a folder with known, non-sensitive item names.
2. In Satou, run `/screen ui-inspect`. Place the pointer above Explorer before
   typing uppercase `YA` and pressing Enter. This prints at most 15 accessible
   labels and their roles/positions; inspect before sharing.
3. If e.g. `Satou-AI-Companion-Assistent` appears, try
   `/screen ui-find "Satou-AI"` under the same cursor position.
4. If UI Inspect shows labels but your desired icon is not among the first 15,
   search its exact visible name with ui-find. If it shows few/no labels, use
   `/screen find-crop` as OCR fallback.

Explorer roles `treeitem`, `dataitem`, and `listitem` are now supported,
and the bounded search explores up to 240 nodes and depth 7. This still does
not guarantee that Explorer exposes every folder name. Output is **terminal
text only**, not a highlight; no image, mouse or UI operations are performed.


## v1.2 — Visual Highlight & ranked UI search (Windows)

The new explicit command `/screen ui-highlight "Satou-AI"` searches the
Windows UI Automation **labels** of the window under the cursor and displays
the matching UI elements on one temporary **frozen screenshot**. The preview
draws green rectangles and numbered markers and closes with Escape. There
are no clicks, key presses, UI actions, files or network/model requests.

Unlike `/screen ui-find`, this command also requires
`SATOU_SCREEN_CAPTURE_ENABLED=true` as well as
`SATOU_WINDOW_INSPECTION_ENABLED=true`, and describes both UIA inspection
and screenshot capture **before** asking for fresh uppercase `YA`.
Screenshots are in memory only. Avoid displaying private information.

The search reads up to 240 UIA nodes/labels and ranks matches in the order
exact accessible label, prefix, substring, with interactive controls preferred
and exact duplicate role/name/coordinate results removed. At most 15
highlight rectangles are drawn, clipped to primary-screen dimensions. A
window on another monitor may have no visible results. If no UIA labels match,
no screenshot is taken.

### Regression commands

```powershell
git pull origin feature/s8-3-supertonic-local-backend
python -m unittest tests.test_ui_accessibility_s9 tests.test_ui_highlight_s9 -v
python -m unittest discover -s tests -v
python main.py
```

Then open File Explorer with a folder named `Satou-AI-Companion-Assistent`:

1. `/screen ui-highlight "Satou-AI"`
2. Position mouse over **File Explorer** during approval, type `YA` and
   press Enter without moving mouse back to terminal.
3. Confirm the frozen screen shows green rectangles around matching controls
   and pressing Escape closes it.
4. Repeat for a distinct visible folder/file and verify the coordinates.
5. Test denial with `tidak` and verify no UI/screen read.
6. Test a random missing label; should return no results and never capture.
7. Check that `/screen ui-find` and `/screen find-crop` still function.

**Known limitations:** The preview shows a frozen screenshot, not a live
transparent overlay, and it may include the whole primary monitor even if
the selected UIA window occupies only a part of it. UIA may expose inaccessible,
off-screen or custom widgets inconsistently. There is no automatic OCR fallback
in this version; users can run `/screen find-crop` separately for visual text.


## v1.3 — Unified Screen Search: UIA first, OCR fallback

Run `/screen find "Satou-AI"` while File Explorer is visible, or
`/screen find "Permission denied"` for plain text. The single command:

- Requires `SATOU_WINDOW_INSPECTION_ENABLED=true`,
  `SATOU_SCREEN_CAPTURE_ENABLED=true`, and
  `SATOU_SCREEN_OCR_ENABLED=true`. It never runs when a flag is disabled.
- Explains the UIA + screenshot + possible local OCR scan before requesting
  uppercase `YA` **every time**. Move the mouse over the target window
  before confirming in the terminal.
- Inspects up to 240 UIA nodes in the root window **under the pointer** and
  ranks accessible labels (excluding Edit names/values).
- Captures the **primary monitor** once into RAM for a frozen preview.
  If a UIA match is actually visible on that monitor, skip OCR completely.
- If no visible UIA match exists, run Tesseract PSM 11 on that same in-RAM
  screenshot; print `Metode: OCR Tesseract`. OCR is a fallback for visual
  *text*, not general image or object recognition.
- Display up to 15 green highlighted rectangles. Press Esc to close.
  No file, clipboard, network, LLM, clicking or typing is involved.
- If UIA access is unavailable, the one-time approval already covers
  the local screenshot/OCR fallback. No raw COM exception or surrounding
  OCR text is echoed. If OCR itself fails, the command reports a sanitized
  error rather than guessing.

### Test plan

```powershell
git pull origin feature/s8-3-supertonic-local-backend
python -m py_compile satou/tools/unified_screen_search.py satou/cli.py
python -m unittest tests.test_unified_screen_search_s9 tests.test_ui_highlight_s9 tests.test_ui_accessibility_s9 -v
python -m unittest discover -s tests -v
python main.py
```

1. `/screen find "Satou-AI"` over Explorer. Expect `Metode: UI Automation`,
   green highlight, and *no Tesseract execution*.
2. `/screen find "Permission denied"` over a readable text page with that
   phrase, not exposed as an accessibility label. Expect
   `Metode: OCR Tesseract` and highlighted text.
3. Deny with `tidak`; no UI or screenshot is read.
4. Search an absent phrase; expect 0 matches, no crash.
5. Ensure `/screen ui-find`, `/screen ui-highlight` and
   `/screen find-crop` still work.

**Boundaries:** v1.3 does not combine UIA and OCR results when UIA already
matches; its precedence is intentional to avoid redundant OCR. It does not
highlight off-primary-monitor controls. OCR is full primary-monitor PSM 11
only, so small/large stylized text may still require the existing
`/screen find-crop` multi-pass processing. This is not a live transparent
overlay; the preview temporarily covers the desktop with a frozen screenshot.


## v1.4 — Performance profile & safe baseline

`/screen find "QUERY"` now prints five separate **aggregate timings**:
`UIA`, `capture`, `OCR`, `preview`, and `processing`, plus the
existing `total`. All timings are seconds, do not include screenshot pixels
or recognized text, and are not saved to disk.

- `UIA`: scanning accessible labels under cursor (up to 240 nodes).
- `capture`: one primary-monitor screenshot in RAM.
- `OCR`: only when UIA returned no visible match; measured by the existing
  Tesseract pipeline (includes image encoding and subprocess).
- `processing`: wall-clock time from starting the scan until matches are
  **ready to display**, excluding the time spent looking at the preview.
- `preview`: time that the frozen screenshot window stays open until Esc.
- `total`: complete duration, including preview. The sum of stages may not
  equal the total exactly due to rendering, bookkeeping and rounding.

### Windows test protocol

```powershell
git pull origin feature/s8-3-supertonic-local-backend
python -m py_compile satou/tools/unified_screen_search.py satou/cli.py tests/test_unified_screen_search_s9.py
python -m unittest tests.test_unified_screen_search_s9 tests.test_ui_highlight_s9 tests.test_ui_accessibility_s9 -v
python -m unittest discover -s tests -v
python main.py
```

Test both UIA and OCR paths with the **same primary monitor and resolution**.
For each trial close the visual preview with Esc immediately, then record
the `Profil durasi` line and `Metode` line. Repeat twice to separate
cold-start from warmed performance. Avoid private filenames or screenshot
contents in logs shared elsewhere.

**No risky optimization is switched on yet.** Performance measurements are
needed first. We specifically do not shrink the screenshot, skip UIA checks,
cache sensitive OCR, or crop based on a guessed window. Those changes could
miss small text, search the wrong area, or undermine consent. Full-monitor
Tesseract remains the safe functional baseline until measurements show the
dominant cost and justify an accuracy-controlled optimization.


## v1.4 visual polish — numbered badges and configurable colors

UIA and OCR previews now share numbered badges with **solid backgrounds**
instead of unbacked green numbers. Settings live in your **local** `.env`
(not the committed `.env.example`). The following are the defaults:

```dotenv
SATOU_SCREEN_HIGHLIGHT_COLOR=#22C55E
SATOU_SCREEN_HIGHLIGHT_BADGE_BG=#166534
SATOU_SCREEN_HIGHLIGHT_BADGE_TEXT=#FFFFFF
SATOU_SCREEN_HIGHLIGHT_WIDTH=3
```

- `COLOR` is the border around matched UI/OCR rectangles.
- `BADGE_BG` is the solid background behind each `#1`, `#2`, etc.
- `BADGE_TEXT` is the badge number's foreground.
- `WIDTH` is an integer from 1–8 pixels.
- Only full `#RRGGBB` colors are accepted; invalid or missing values
  safely fall back to the defaults. Restart Satou after editing `.env`.

This style is shared by `/screen find` (either UIA or OCR routing),
`/screen ui-highlight`, `/screen find-text`, and
`/screen find-crop`. It never affects coordinates, OCR accuracy, tool
permissions, networking, or saved artifacts. Badges are positioned near
the top-left of each match and clamped to screenshot bounds.

### Regression and Windows visual test

```powershell
git pull origin feature/s8-3-supertonic-local-backend
python -m py_compile satou/tools/highlight_style.py satou/tools/ui_highlight.py satou/tools/screen_find_text.py
python -m unittest tests.test_highlight_style_s9 tests.test_ui_highlight_s9 tests.test_unified_screen_search_s9 -v
python -m unittest discover -s tests -v
python main.py
```

Try `/screen find "Satou-AI"` over File Explorer and
`/screen find "Permission denied"` on a screen containing that text.
After uppercase `YA`, verify matching numbers appear on solid badges
and Escape dismisses the preview. Change the four values in your local
`.env`, restart, and verify that the new colors are applied.


## S9 v1.5 — Optional hybrid UIA + OCR

Default mode remains the fast, previously tested UIA-first fallback path:
`SATOU_SCREEN_SEARCH_MODE=fallback`. With `fallback`, matching UIA
labels skip OCR, so the old latency and behavior remain unchanged.

For an **explicit opt-in** use `SATOU_SCREEN_SEARCH_MODE=combined` in
your local `.env` and restart Satou. The same
`/screen find "Satou-AI"` command then runs both UIA and local Tesseract
on **one primary-monitor screenshot** after a fresh uppercase `YA`.
This is useful when the same text appears both in accessible controls and
in an application image/other visual text. The output says
`Metode: UIA + OCR (hybrid)` and the green numbered rectangles cover the
merged positions.

Results are bounded to 15 (UIA-ranked first, then OCR). OCR boxes that
overlap a UIA result by >=65% of the smaller rectangle are treated as likely
duplicates; it is a geometry heuristic, not proof of semantic equivalence.
Non-overlapping OCR hits are retained. A Tesseract failure with UIA matches
keeps those matches; without UIA results it still reports a safe error.
If UIA fails, the already approved OCR path remains usable.

**Privacy unchanged:** every search requires a fresh terminal `YA`;
screenshot is RAM-only; no network, LLM, click, file write or clipboard.
The combined setting does **not** grant permission or automate screen scans.
It costs an extra OCR pass, typically seconds, even when UIA succeeds.
The `fallback` default is recommended for everyday use.

### Windows tests

```powershell
git pull origin feature/s8-3-supertonic-local-backend
python -m py_compile satou/tools/unified_screen_search.py satou/cli.py satou/settings.py
python -m unittest tests.test_unified_screen_search_s9 tests.test_highlight_style_s9 -v
python -m unittest discover -s tests -v
python main.py
```

1. Leave `SATOU_SCREEN_SEARCH_MODE=fallback` and search an accessible
   Explorer folder: expect `Metode: UI Automation`, `OCR=0.000s`.
2. Switch to `combined`, restart, and repeat: expect
   `Metode: UIA + OCR (hybrid)`, with a nonzero OCR time.
3. Find text visible outside the Explorer UIA labels: verify new OCR
   highlights are shown alongside distinct UIA highlights if present.
4. Repeat with `tidak` instead of `YA`: no screen/UI access.
5. Close frozen preview with Esc. Return to `fallback` for daily use.


## S9 v1.6 — Window-Aware Screen Search (opt-in)

The previous full-monitor behavior is unchanged and remains the default.
Select `SATOU_SCREEN_SEARCH_SCOPE=screen` for the **entire primary monitor**,
or set `SATOU_SCREEN_SEARCH_SCOPE=window` in local `.env` to OCR only the
**visible portion of the top-level window under the cursor**. Restart Satou
after editing. This setting works with both existing modes:

- `mode=fallback, scope=window`: inspect UIA; if a matching accessible
  control is inside the selected window, highlight it without OCR. Otherwise
  crop the screenshot to that window and run local Tesseract.
- `mode=combined, scope=window`: run UIA and cropped OCR and merge distinct
  results (maximum 15). UIA rectangles extending beyond the selected window
  are clipped; elements outside that window are excluded.
- The screenshot is captured once into memory from the primary monitor; the
  temporary crop is never saved. OCR's crop-relative rectangles are converted
  back into full-screen coordinates, and the existing fullscreen frozen
  preview shows the correct numbered highlights.

`WindowFromPoint` / `GA_ROOT` / `GetWindowRect` read the geometry of
the target selected **by mouse pointer at the consent prompt**; no focus,
activation, click, typing, clipboard, network, model, or persistent files.
If the window is fully outside the primary monitor, too small, or invalid,
the request **fails closed** rather than searching the entire monitor.

**Important limitation:** a screenshot contains the pixels actually visible
at that position, not the hidden contents of the selected window. If the
selected window is partially covered by another window, the covered pixels
may be OCR-scanned as part of its rectangular region. For reliable results,
place the target window above other windows and leave it visible. A window
with nonrectangular edges is approximated using its Win32 rectangle.
Windows DPI scaling can affect UIA/screenshot coordinate alignment and
requires verification on the user's actual display. Other monitors remain
outside the supported OCR region.

### User test: full vs window

```powershell
git pull origin feature/s8-3-supertonic-local-backend
python -m py_compile satou/tools/window_ocr_region.py satou/tools/unified_screen_search.py satou/settings.py satou/cli.py
python -m unittest tests.test_window_scope_s9 tests.test_unified_screen_search_s9 -v
python -m unittest discover -s tests -v
python main.py
```

First keep `SATOU_SCREEN_SEARCH_MODE=fallback` and
`SATOU_SCREEN_SEARCH_SCOPE=screen` and confirm existing search remains
unchanged. Next use `SATOU_SCREEN_SEARCH_SCOPE=window`, restart Satou,
and run `/screen find "Satou-AI"` after placing the cursor over File
Explorer. Confirm `Area jendela yang dipindai` shows a valid rectangle,
and that highlights do not mark text in other windows on the monitor.
Repeat with a smaller, not-maximized Explorer window, with both `fallback`
and `combined`. Try `tidak` instead of `YA` to verify that no
inspection/capture occurs. If the window is mostly outside the primary
monitor, expect a clear error (never a full-screen OCR fallback).

The primary objective of this stage is correctness and privacy *scope*.
The potential OCR speed improvement depends on target window size. Any
window that nearly fills the display may be no faster than full-screen OCR.


## S9 v1.7 — Single-window target consistency

**Why:** v1.6 sampled the mouse twice: once when reading the Win32
rectangle, and again during UI Automation. If the mouse moved between
samples, OCR could be clipped to window A while UIA scanned window B.

**Change:** in `SATOU_SCREEN_SEARCH_SCOPE=window`, immediately after
the command's fresh `YA`, Satou now samples the top-level window HWND
**once**. The very same pinned HWND is passed to
`GetWindowRect` (with `IsWindow` validation) and to pywinauto's
UIA wrapper. No new cursor sampling occurs during the UIA scan.
Legacy `/screen ui-inspect`, `/screen ui-find`, and
`SATOU_SCREEN_SEARCH_SCOPE=screen` still resolve their own cursor
target as before; no default behavior change.

If the pinned HWND is invalid, target discovery fails safely rather than
scanning a different window. This fixes *identity drift* between window
geometry and UIA; it does not guarantee that the window stays stationary
or unobstructed after capture. In particular, moving/resizing the target
during search, a foreground overlay, DPI mismatch, or an HWND recycled by
Windows can affect pixels/positions. For the next test, leave the target
stationary and unobstructed.

### Windows regression test

```powershell
git pull origin feature/s8-3-supertonic-local-backend
python -m py_compile satou/tools/ui_accessibility.py satou/tools/window_ocr_region.py satou/tools/unified_screen_search.py
python -m unittest tests.test_window_scope_s9 tests.test_ui_accessibility_s9 tests.test_unified_screen_search_s9 -v
python -m unittest discover -s tests -v
python main.py
```

Use these existing local settings:

```dotenv
SATOU_SCREEN_SEARCH_SCOPE=window
SATOU_SCREEN_SEARCH_MODE=fallback
```

Run `/screen find "Satou-AI"` with the cursor over Explorer,
consent `YA`, and check for 7 UIA results in the correct target window.
Repeat with `combined` to inspect the window-limited OCR path and
coordinate overlay. If anything fails, compare the new focused test
output and total test summary; do not share private window titles or
screenshot content. There is no new environment setting in v1.7.


## S9 v1.8 — Window movement / resize consistency

For `SATOU_SCREEN_SEARCH_SCOPE=window`, after the one-time uppercase
`YA` Satou now reads the same pinned HWND bounds **twice**: once at target
selection and again immediately after the primary-monitor screenshot.
If the rectangle changed or the original handle no longer refers to a
valid window, Satou aborts the search with a sanitized retry message.
It **never** performs OCR on the full monitor as a fallback, and does
not show stale UIA highlight boxes.

The added read only uses `GetWindowRect` + `IsWindow` for the same
pinned HWND; the cursor is sampled **once**, as in v1.7. OCR still
runs locally on an in-memory crop for stable windows. The existing
`screen` scope and permissions are unchanged, as are highlight colors
and the `fallback`/`combined` modes.

**Important:** the check catches window movement/resize between target
selection and screenshot completion, not changes afterward. It cannot
guarantee identity against extremely rare HWND reuse, occlusion by other
apps, or DPI coordinate mismatches. Do not deliberately move the target
window in the middle of a search to trigger a failure; the unit tests
simulate that state deterministically.

### Tests

```powershell
git pull origin feature/s8-3-supertonic-local-backend
python -m py_compile satou/tools/unified_screen_search.py tests/test_window_scope_s9.py
python -m unittest tests.test_window_scope_s9 tests.test_unified_screen_search_s9 tests.test_ui_accessibility_s9 -v
python -m unittest discover -s tests -v
python main.py
```

Use `SATOU_SCREEN_SEARCH_SCOPE=window`, first with `fallback`
then `combined` (restart after editing local `.env`).
Run `/screen find "Satou-AI"` over a *stationary*, fully visible
Explorer window and approve with `YA`. Both should return their
previous valid results. Denying with `tidak` must still read nothing.
If the window was genuinely moved during the scan, retry after it stops.


## S9 v1.9 — DPI / Secondary Monitor Coordinates (experimental)

This opt-in upgrade extends **only** the unified command
`/screen find "TEXT"` when `SATOU_SCREEN_SEARCH_SCOPE=window`.
Previously the command captured only the primary monitor. With the
additional `SATOU_SCREEN_MULTI_MONITOR_ENABLED=true`, it:

1. Pins the window under the cursor after a fresh uppercase `YA`.
2. Obtains the nearest/overlapping Win32 monitor via `MonitorFromWindow`,
   reading `GetMonitorInfoW.rcMonitor` (virtual-desktop coordinates).
3. Captures only that monitor using Pillow `ImageGrab.grab(bbox=..., all_screens=True)`
   into RAM, never saves it, and validates pixel size against monitor bounds.
4. Clips OCR to the intersecting window on that monitor; maps OCR crop
   coordinates back into **global Windows coordinates** (including negative
   X/Y positions).
5. Clips UIA coordinates to the same window/monitor and shows the existing
   numbered highlight preview positioned on that monitor. The preview is
   a frozen screenshot, not an overlay that can interact with the app.
6. Cancels if monitor detection, intersection, DPI geometry, or window
   movement checks fail rather than silently scanning the primary monitor.

The previous `fallback` / `combined` routing, visual badge colors,
privacy prompts and window movement guard are unchanged. The entire
feature is **disabled by default**: existing primary-monitor searches
continue to use their known stable path.

Example local `.env` opt-in:

```dotenv
SATOU_SCREEN_SEARCH_MODE=fallback
SATOU_SCREEN_SEARCH_SCOPE=window
SATOU_SCREEN_MULTI_MONITOR_ENABLED=true
```

**Honest limitations:** This change does not automatically make all
Windows DPI modes per-monitor-v2 aware or reconfigure process DPI
awareness. It verifies that Pillow captured the number of pixels
advertised by Win32; that check catches some DPI virtualization
mismatches but does not prove UIA, Win32, Pillow and Tk use the same
pixel convention in every mixed-scaling setup. Avoid relying on the
results for automated interaction (Satou only highlights). A window
spanning two monitors is searched only on the monitor selected by
Windows, not both simultaneously. A covered window may still contain
pixels from covering apps in its visible rectangle. Multi-monitor
preview placement on unusual Windows scaling setups still needs real
hardware testing.

### Regression commands (second physical monitor optional)

```powershell
git pull origin feature/s8-3-supertonic-local-backend
python -m py_compile satou/tools/monitor_geometry_s9.py satou/tools/ui_highlight.py satou/tools/unified_screen_search.py satou/cli.py
python -m unittest tests.test_multi_monitor_s9 tests.test_window_scope_s9 tests.test_unified_screen_search_s9 -v
python -m unittest discover -s tests -v
```

The new `test_multi_monitor_s9.py` uses fake monitor geometry,
including left-side/negative-X monitors, simulated mismatched
screenshot size, and denied approval. It can be run on a single-monitor
Windows laptop and cannot prove real dual-display alignment.
If secondary-monitor placement is wrong or the preview is scaled,
turn `SATOU_SCREEN_MULTI_MONITOR_ENABLED=false` and restart Satou.


## S10.1 — Typed natural-language search bridge (opt-in)

Satou can now recognize a **narrow, deterministic** set of typed messages
in the ordinary terminal chat loop and route them to the pre-existing
`/screen find` flow, with its own fresh uppercase `YA` permission.
No local/cloud LLM is trusted to decide or authorize the action.

In local `.env` (restart Satou after editing):

```dotenv
SATOU_SCREEN_NATURAL_LANGUAGE_ENABLED=true
SATOU_WINDOW_INSPECTION_ENABLED=true
SATOU_SCREEN_CAPTURE_ENABLED=true
SATOU_SCREEN_OCR_ENABLED=true
SATOU_SCREEN_SEARCH_MODE=fallback
SATOU_SCREEN_SEARCH_SCOPE=window
```

Examples for **typed terminal input**, not microphone voice:

- `Satou, cari tombol Save di layar`
- `Tolong temukan teks 'Permission denied' di layar.`
- `Find button Refresh on screen`
- `Carikan tulisan Satou-AI di aplikasi ini`

When a typed phrase matches this limited grammar, the terminal prints
the extracted search target and invokes the same `/screen find "TEXT"`
handler, which **still requires a separate `YA`** for each request.
Typing `tidak` cancels without screenshot, OCR or UIA. A nonmatching
phrase continues as regular chat, and no screenshot data is forwarded
to a language model. Screen access is never implied by chat history.

This bridge explicitly rejects combined actions such as "cari tombol
Save lalu klik" and ambiguous targets such as "cari tombol itu di layar".
It does not automate clicks, operate desktop applications, or perform
Find Object/Find Image. In voice mode, STT text is **not routed** to this
typed-only bridge. The existing explicit slash command remains available
when this opt-in is disabled.

### Test commands

```powershell
git pull origin feature/s8-3-supertonic-local-backend
python -m py_compile satou/tools/natural_screen_intent.py satou/cli.py satou/settings.py
python -m unittest tests.test_natural_screen_intent_s10 -v
python -m unittest discover -s tests -v
python main.py
```

The new tests simulate the consent boundary; actual Windows highlight
alignment still depends on the earlier S9 functionality and local DPI
settings. Keep `SATOU_SCREEN_MULTI_MONITOR_ENABLED=false` unless
you intentionally want to experiment with the unverified S9 v1.9 mode.


## S10.2 — Opt-in local-LLM screen intent proposals (typed terminal only)

The original S10.1 deterministic parser remains fast and takes precedence.
S10.2 additionally handles *some* natural-language requests outside S10.1
(e.g. `Satou, di mana tombol Save?`) using an **explicitly enabled**
local-only Qwen model. It uses **one bounded Ollama /api/chat request**
with `think=false`, `stream=false`, `temperature=0`, and an exact
JSON schema `{intent,target,reason}`.

Configure in your LOCAL `.env` and restart Satou:

```dotenv
SATOU_SCREEN_NATURAL_LANGUAGE_ENABLED=true
SATOU_SCREEN_LOCAL_INTENT_ENABLED=true
SATOU_SCREEN_INTENT_MODEL=qwen3.5:2b
SATOU_SCREEN_SEARCH_MODE=fallback
SATOU_SCREEN_SEARCH_SCOPE=window
```

Also leave the three independent existing screen capability flags on if
you want actual search. `SATOU_SCREEN_MULTI_MONITOR_ENABLED` is separate
and remains experimental.

**Approval design:** S10.2 starts with a strict deterministic screen-intent
candidate gate, so general chat, web queries, slash commands and compound
actions do not normally invoke the local classifier. The model can only
suggest `screen_search` and a short search target, or `none`. The
parser validates output JSON keys/types/target bounds and disallows
action verbs. No model response can authorize access.

After a valid proposal, Satou prints the target and any inference warning,
then requires the user to type the exact uppercase word **`TARGET`**
to accept the interpretation. Only then does the EXISTING
`/screen find` code request a fresh, separate uppercase **`YA`** for
local UIA/screenshot/OCR. Either denial means no screen reading.
No click, typing into apps, file write, cloud dispatch, or model access
to screenshot pixels occurs. Classification is not evidence that the
target exists on the display.

Examples of candidate utterances:

- `Satou, di mana tombol Save?`
- `Aku nggak bisa menemukan tombol Save.`
- `Tunjukkan letak tombol Refresh di aplikasi ini.`
- `Where is the Save button on screen?`

This is a conservative v1 classifier, **not** unrestricted natural tool
use: unknown or ambiguous phrasing may remain ordinary chat or fail
without a search. Intent is never routed from microphone transcripts in
S10.2. It deliberately does not solve multimodal visual finding, screen
content interpretation, or multi-step task planning.

### Windows/local regression

```powershell
git pull origin feature/s8-3-supertonic-local-backend
python -m py_compile satou/tools/local_screen_intent.py satou/cli.py satou/settings.py
python -m unittest tests.test_local_screen_intent_s10 tests.test_natural_screen_intent_s10 -v
python -m unittest discover -s tests -v
python main.py
```

Test an S10.1 exact phrase first; it should ask for `YA` directly.
Then use `Satou, di mana tombol Save?`, inspect the **model proposed**
target and type `TARGET` to accept, followed by `YA` to permit the
separate screen read. Try `tidak` at either prompt to verify that
no screenshot, UIA or OCR is invoked. If local Qwen is unavailable or
returns malformed JSON, only a sanitized error is shown. No second
model request is attempted for a malformed answer.

The new tests are mocked; natural-language accuracy has not yet been
benchmarked against a real local model and must not be assumed.


### S10.2 hotfix: user-literal target grounding (Windows observation)

A real test with local Qwen3.5:2b interpreted
`Satou, di mana tombol Save?` as the OCR search phrase
`Save button location on screen`, which generated zero matches.
The screen search algorithm was operating on the wrong target.

The validator now extracts **explicit, short UI labels from the user's
original request** (e.g. `Save`, `Refresh`, `Permission denied`)
and uses that literal label rather than an embellished model phrase.
The model still proposes the `screen_search` intent, but it cannot
replace a clearly mentioned label with generated prose. In requests
without a clear literal label, inferred targets remain possible and
require explicit `TARGET` approval; generic instructions such as
`Save button location on screen` are rejected as targets.

**Safety unchanged:** neither the new extraction nor the model
runs UIA/OCR. User still types `TARGET` and then separately `YA`.
No voice integration, autonomous clicks or unapproved screenshot.

Regression:

```powershell
git pull origin feature/s8-3-supertonic-local-backend
python -m unittest tests.test_local_screen_intent_s10 -v
python -m unittest discover -s tests -v
python main.py
```

Re-test `Satou, di mana tombol Save?`: proposed target should be
exactly `Save`, NOT `Save button location on screen`. Approve
`TARGET`, then `YA` only when you intend a screenshot. Position
cursor over the desired app before permission; whether any actual
matching UI label exists depends on the foreground app.


## S10.3 — Structured Tool Router (explicit terminal preview)

**Scope:** An opt-in single-tool router, invoked only via typed
`/route PERMINTAAN`. It DOES NOT automatically intercept ordinary chat
and is not connected to microphone transcripts. This is a conservative
foundation for a future, broader AI tool router.

Local `.env` (restart Satou):

```dotenv
SATOU_STRUCTURED_TOOL_ROUTER_ENABLED=true
SATOU_SCREEN_INTENT_MODEL=qwen3.5:2b
SATOU_SCREEN_SEARCH_SCOPE=window
SATOU_SCREEN_SEARCH_MODE=fallback
```

Keep the three existing independent UIA/capture/OCR flags enabled if
you plan to use screen search. Otherwise the existing screen command
will refuse to run. Multi-monitor remains optional and experimental.

S10.3 routes to **one** of four allowlisted read-only operations:

- `screen_find` — validated target text, then typed `TARGET` and
  separate uppercase `YA` via the existing unified screen command.
- `system_status` — local computer status; explicit uppercase `YA`.
- `workspace_files` — list permitted workspace file names; `YA`.
- `read_workspace_file` — read one validated workspace-relative
  file name; `YA`.

The deterministic domain gate rejects web queries, shell/desktop actions,
multi-action commands and unrecognized chat before any classifier request.
Direct S10.1 screen labels are handled without an extra model call;
other screen candidates reuse the S10.2 local Qwen validator, including
the regression fix that grounds explicit labels like `Save` to the
user's exact words. Existing `/ask` read-only proposals continue
to work unchanged, and the separate `SafeToolRegistry` validates the
selected local-read tool a second time at execution.

Neither Qwen output nor cached chat history can grant permission or
trigger an unapproved tool. All model results are untrusted proposals.
Read-only tool audit records store tool names/statuses, not the request,
file contents, or search target. No unrestricted file access, external
network, clipboard, typing, process launch, object/image detection, or
autonomous click is added in this stage.

### Regression and Windows smoke test

```powershell
git pull origin feature/s8-3-supertonic-local-backend
python -m py_compile satou/tools/structured_router_s10.py satou/cli.py satou/settings.py
python -m unittest tests.test_structured_router_s10 tests.test_local_screen_intent_s10 tests.test_tool_planner -v
python -m unittest discover -s tests -v
python main.py
```

Try `/route Cek status komputer`, inspecting proposal and approving
once with `YA`. Try `/route Lihat daftar file di workspace`, then
`/route Cari teks Error di layar` (separate `TARGET` and `YA`).
Reject at either permission prompt to verify no work is performed.
`/route Cari tombol Save lalu klik` should fail closed before any
model or screen access. If any result is ambiguous, use the existing
explicit slash command rather than guessing.

This is an implementation with mocked unit tests; it is **not verified
against the user's live local Qwen installation or Windows UI** until
the user runs the commands. Any nonmatching request should be treated
as unsupported rather than a promise of unrestricted intent recognition.


### S10.3 Windows runtime follow-up (2026-11-13)

Observed Windows tests: 45/45 focused tests passed, and 939 full
tests ran successfully (1 skipped). Live `/route Cek status komputer`
correctly produced `system_status`. The real local Qwen response for
`/route Lihat daftar file di workspace` returned no proposal despite
the supported read-only tool. An exact, validated deterministic route
now maps this literal request to `workspace_files`, without asking
Qwen. Broad or ambiguous requests still use the existing local planner.

Screen routes correctly selected targets `Error` and `Save` and
required separate `TARGET` and `YA`. Both then failed with a
generic OCR error. The full cause CANNOT be diagnosed from that message.
S9 now maps only known OCR error classes to sanitized hints
(Tesseract PATH missing, runtime timeout, nonzero exit, oversized
screenshot, or invalid OCR geometry), without exposing OCR content,
stderr, filesystem paths, or other private data.

Suggested diagnostic sequence: first check `where.exe tesseract` and
`tesseract --version` in PowerShell. If installed, set
`SATOU_SCREEN_MULTI_MONITOR_ENABLED=false` temporarily and restart Satou:
its experimental setting had been enabled during the failure.
Re-run `/route Cari teks Error di layar` with the correct, visible
window under the pointer. This is a controlled comparison, NOT evidence
that the multi-monitor feature caused the failure. The diagnostic hint
after approval can determine the next fix. The OCR command still never
proceeds without fresh consent.

Regression:

```powershell
git pull origin feature/s8-3-supertonic-local-backend
python -m py_compile satou/tools/structured_router_s10.py satou/tools/unified_screen_search.py
python -m unittest tests.test_structured_router_s10 tests.test_unified_screen_search_s9 -v
python -m unittest discover -s tests -v
```

Tests added for deterministic workspace listing, status, and
sanitized OCR categories; the live Windows fix remains unverified
until these are run.


## S10.4 — Voice Intent Integration (experimental, default OFF)

Voice mode now has a separately enabled path to reuse the S10.3
structured router on **confirmed Whisper transcripts**. Audio and STT
remain local. This feature does not convert spoken text into arbitrary
slash commands, and does not permit speaking `YA` to authorize any tool.

Local `.env`, then restart voice mode:

```dotenv
SATOU_VOICE_STRUCTURED_ROUTER_ENABLED=true
SATOU_STRUCTURED_TOOL_ROUTER_ENABLED=true
SATOU_VOICE_CONFIRMATION=true
SATOU_SCREEN_INTENT_MODEL=qwen3.5:2b
SATOU_SCREEN_SEARCH_MODE=fallback
SATOU_SCREEN_SEARCH_SCOPE=window
```

The existing three independent screen capability flags must also be
enabled for any screen search. S10.4 is **inactive** unless all three
router/confirmation flags above are enabled. Other S7.2 voice preview
and execution modes are preserved when the new flag is disabled.

**Voice interaction contract:**

1. Speak a candidate request via F9, such as
   `Satou, di mana tombol Save?`, `Cari teks Error di layar`,
   `Cek status komputer`, or `Lihat daftar file di workspace`.
2. Satou **always** shows the transcript and requires **F8**
   (or F7 edit, F9 retry, ESC cancel) before planning a tool. F8 only
   approves the transcript. Until F8 no LLM tool planner is invoked.
3. S10.3 validates a single proposal. An unsupported request fails
   closed and never executes.
4. For `screen_find`, the terminal displays the proposed search
   target and asks for exact **`TARGET`** (typed).
   The existing screen command then separately requests **`YA`**
   before UIA, capture or OCR.
5. For allowlisted read-only `system_status`, `workspace_files`,
   and `read_workspace_file`, the terminal displays the tool and
   parameters, then requests exact **`YA`** (typed) before execution.

F8, voice transcript content, and local-model output are NEVER tool
authorization. Stale and cancelled events cannot request a new
approval. The keyboard listener ignores hotkeys while the operator
is typing terminal approval. Compound requests and commands outside
the conservative router are not converted to executable tool calls.

**Limitations:** This is a first voice integration. It does not
automatically find visual objects, understand unbounded spoken commands,
or click/operate apps. It may require the user to correct Whisper text
with F7 before the router recognizes it. Do not expect arbitrary
voice conversations to trigger tool use. The actual screen target
still needs to be under the mouse before permission.

### Tests on Windows

```powershell
git pull origin feature/s8-3-supertonic-local-backend
python -m py_compile satou/voice/engine.py satou/settings.py
python -m unittest tests.test_voice_structured_router_s10_4 tests.test_voice_tool_execution_s7_2 tests.test_voice_confirmation -v
python -m unittest discover -s tests -v
python main.py --voice
```

Test with a clear microphone transcript. First press ESC at the
transcript confirmation to verify no proposal is generated; repeat
and use F8, then reject the typed target or tool permission. Finally
approve a harmless read-only `Cek status komputer` using F8 then typed
YA. With a visible known text, use F8 then typed TARGET then typed YA
for Screen Search. Avoid sharing logs containing sensitive labels
or contents.

The added tests are mocked and the voice/microphone loop has not yet
been exercised on a live Windows runtime after this change.


### S10.4 Hotfix: competing voice confirmation audio during terminal approval

Windows 2026-11-14 live log: a recognized and F8-confirmed
`Cari text error di layar` correctly proposed `screen_find` target
`error`. However, the typed `TARGET` prompt was interleaved with
`Enter command number:` and late `[Profile] Supertonic synthesis +
playback` output; screen access was safely cancelled. The same
session successfully executed `system_status` with separately typed
`YA`. 955 unit tests ran with 1 skipped before this hotfix.

Cause of literal `Enter command number:` is **not yet confirmed**. It
is not a documented S10.4 approval token and should never be entered.
A demonstrated contributing race is that F8 cancels spoken transcript
confirmation asynchronously, while its Supertonic worker may still be
synthesizing or playing audio when the typed permission prompt starts.

S10.4 now stops confirmation audio and waits for its thread to exit
(up to 12 seconds) BEFORE displaying any typed tool approval. If that
thread remains alive, the tool request fails closed without accepting
terminal input, accessing the UI, or running a tool. F8 remains
transcript confirmation only.

Re-test:

```powershell
git pull origin feature/s8-3-supertonic-local-backend
python -m py_compile satou/voice/engine.py
python -m unittest tests.test_voice_structured_router_s10_4 tests.test_voice_tool_execution_s7_2 -v
python -m unittest discover -s tests -q
python main.py --voice
```

Speak `Cari teks Error di layar`, confirm F8, then **type
`TARGET`** at the target prompt; `YA` belongs only at the next
screen-capture permission prompt. If `Enter command number:` still
appears after the audio has finished, investigate an external process,
terminal command palette/Voice Access, or any other program interacting
with console stdin. Do not disable consent checks to work around this.
The actual Windows voice run after this hotfix is pending.


### S10.4 live Windows validation and natural-phrase reliability update

Observed after terminal-audio synchronization (2026-11-14):
focused tests 25/25 passed; full suite 957 tests, 1 skipped.
In live voice mode the user corrected a Whisper transcript from
`Cari pegs error di layar` to `Cari teks error di layar` via F7.
After F8, Satou requested typed `TARGET`, then the existing typed
`YA`, and performed local Tesseract OCR successfully: **6** `error`
matches in the selected window. No UI changes were performed.
The interfering `Enter command number:` prompt did not recur in
the captured successful run. The initial `Cek error di layar` speech
went to chat rather than the screen router, causing a false statement
about lacking screen access.

This hotfix adds a narrow deterministic match for the exact observed
phrasing `Cek error di layar` and close literal variants (e.g. `Tolong
periksa pesan error di layar ini`). No inference of arbitrary screen
content and no approval bypass: tool intents always require F8
confirmation followed by TARGET and separate YA. Other diagnostics
or general error questions retain normal chat handling.
It also waits for the spoken confirmation audio thread to stop before
opening the F7 terminal transcript editor, preventing audio/profile
output from interleaving with the input prompt. If the audio does not
stop, editing is deferred and the transcript remains pending.

Regression:

```powershell
git pull origin feature/s8-3-supertonic-local-backend
python -m py_compile satou/tools/natural_screen_intent.py satou/voice/engine.py
python -m unittest tests.test_natural_screen_intent_s10 tests.test_structured_router_s10 tests.test_voice_structured_router_s10_4 tests.test_voice_f7_editor_s6c -v
python -m unittest discover -s tests -q
python main.py --voice
```

Speak `Cek error di layar`; it should prompt for F8 before tool
planning, rather than triggering a chat answer. Once the target is
shown, reject either TARGET or YA to verify fail-closed behavior
before testing an approved scan. The user should inspect any private
text appearing in OCR logs before sharing.


## S10.5-A — Short-lived contextual screen followups (experimental)

This phase deliberately implements **one narrow kind of context**, not
free-form conversation memory: the literal search target from the **last
permitted screen find that produced at least one actual UIA/OCR match**.
Only the search label (e.g. `Error`) is kept in Python process memory,
never a screenshot, OCR transcription, window title, file, result list,
or screen coordinates. It expires after **120 seconds** and disappears
when Satou exits. No context is saved to SQLite, logs, or cloud.
A zero-match, denied, failed or interrupted search does not create a
new context label. If the optional feature is off, old chat behavior is
preserved.

Local `.env`:

```dotenv
SATOU_STRUCTURED_TOOL_ROUTER_ENABLED=true
SATOU_VOICE_STRUCTURED_ROUTER_ENABLED=true
SATOU_VOICE_CONFIRMATION=true
SATOU_CONTEXTUAL_SCREEN_FOLLOWUPS_ENABLED=true
SATOU_SCREEN_SEARCH_SCOPE=window
```

The original three screen capability flags must remain enabled.
Restart Satou to apply `.env` changes.

### Live workflow

1. First search normally: say `Cari teks Error di layar`; accept the
   transcript with F8, then type **TARGET** and a fresh **YA**. The
   scan must actually find the word, and the context will show
   `S10.5: label pencarian tersedia sementara di RAM`.
2. Within two minutes, point the cursor at a new desired window and
   say `Cari teks yang sama di jendela ini`, `Cari yang tadi di
   jendela ini`, or `Cari tulisan tadi di layar`.
3. **F8** accepts the new transcript only. Satou proposes a new
   `screen_find` of the prior label and again requests a typed
   **TARGET**, followed by a completely separate **YA** for a new
   UIA/screenshot/OCR scan. There is no permission inheritance.
4. If no recent successful search exists, the followup has **no
   target**; it must not ask for terminal approval, call a tool, or
   guess a referent from the LLM. The user should say the exact label.

Explicit typed CLI users may use
`/route Cari teks yang sama di jendela ini` with the same safeguards.
The context is optional, local, ephemeral and intentionally scoped to
a single label, **not** implicit window selection or recognition of
objects/images. The current application always depends on the
mouse-selected window at the moment of permission, NOT on the window
used for the previous search. A different monitor is still covered
only by the existing experimental multi-monitor configuration.

### Unit and real Windows verification

```powershell
git pull origin feature/s8-3-supertonic-local-backend
python -m py_compile satou/tools/screen_followup_s10.py satou/tools/structured_router_s10.py satou/voice/engine.py satou/cli.py satou/settings.py
python -m unittest tests.test_screen_followup_s10_5 tests.test_structured_router_s10 tests.test_voice_structured_router_s10_4 -v
python -m unittest discover -s tests -q
python main.py --voice
```

Verify the following cases separately: an initial approved search
with hits; F8-approved followup with TARGET then YA; denied TARGET;
denied YA; followup when no prior success exists; followup after
120 seconds; and feature-disabled behavior. Tests added cover
expiration, arbitrary/compound phrasing, opt-out, non-matching scans,
F8 separation and repeat consent. The user has **not yet reported a
live Windows test for S10.5-A**.
