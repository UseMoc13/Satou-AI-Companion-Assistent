# C16-G17.1 — Cursor readback + scroll reliability: implementation & QA handoff

**Tanggal:** 2026-11-27 WIB  
**Branch:** `feature/c16-g17-1-pointer-scroll-diagnostics`  
**Parent:** `feature/c16-g17-gesture-custom-actions-roadmap` (docs only, based on owner-tested G16)  
**Status:** **SOURCE IMPLEMENTED / PYTHON + .NET WINDOWS OFFLINE, BUILD, CAMERA, POINTER & SCROLL QA PENDING**. No new owner acceptance result has been supplied for G17.1.

## Owner Windows result and G17.2 continuation (received 2026-11-27)

**G17.1 offline engineering verified on real Windows:** targeted 11/11 Python PASS, curated 628/628 PASS (fake tests, camera OFF), desktop smoke 659/659 PASS, and desktop build succeeded (preexisting CS0649 warning). **G17.1 native gesture acceptance BLOCKED:** Capri Settings stayed at `STARTING · Izin terkirim; kamera hanya untuk sesi ini` after manual START; STOP/RELEASE appeared to activate gesture briefly before immediately stopping it. No real cursor/scroll verdict was possible; do not claim native G17.1 acceptance.

**Follow-up fix branch:** `feature/c16-g17-2-startup-stop-lifecycle`. The underlying redirected Python `input(prompt)` line can prefix the first camera marker and make the WinForms exact-line parser miss `camera_active`. G17.2 corrects line framing, adds exact stage/elapsed statuses, and cancels before camera open when STOP was requested during setup. **G17.2 Windows test + native confirmation PENDING.** See [G17.2 QA and precise commands](C16_G172_GESTURE_STARTUP_STOP_LIFECYCLE_QA_20261127.md) and [progress tracker](C16_GESTURE_PROGRESS_TRACKER.md).

## Goals, actual changes

The user observed previously that a slow gesture pointer can feel choppy, fist scroll may be hard to activate, and some real G14.4 sessions ended with `cursor_move_failed` or `manual_pointer_takeover`. The latest G16 actual Windows evidence passed **5 source checks / 617 gesture offline / 653 desktop smoke**, a real Mic F9/Whisper/Supertonic session, but **did not validate a simultaneous real camera and voice session**.

This is a **restricted first reliability increment** (not the custom action mapper, slash popup, preview ON/OFF, new gestures, keyboard injection, or new typed consent).

### Python control behavior

- `satou/control/gesture_three_modes_g14.py` `_move()`: when the **single** Win32 `cursor.move(*target)` call reports failure, stop with original `cursor_move_failed` and count `move_denied`. Never auto-retry a SetCursorPos or change the existing `TAKEOVER_PX = 6`.
- On successful move, get a real cursor **readback** and require a valid in-screen integer pair **no more than 6px Euclidean** from the commanded target. Too far/invalid => `cursor_postcheck_failed` and one readback-mismatch counter; no additional input. If Windows adjusted by 1–6px, reconcile the next `expected` and fractional accumulator with the observed cursor to avoid accumulating false drift across frames. A new physical movement above the safety threshold still stops with `manual_pointer_takeover`.
- `_input_safe()` distinguishes a genuinely invalid/out-of-range position (`cursor_position_unavailable`) from a valid physical displacement above 6px (`manual_pointer_takeover`), without relaxing safety checks or the 15s hold cap / 10-minute session cap.
- Fist scroll threshold **0.018 → 0.014** normalized palm distance, and dominant-axis preference **1.20 → 1.10**. An ambiguous 45° diagonal still emits **no input**; scroll is still **cursor-fixed**, rate-limited to >=85ms between wheel events and <=100 scroll events per approved session; no wheel injection when disabled or other stops.
- Bounded integer-only counters `move_denied`, `move_readback_mismatch`, `move_os_adjusted`, `takeover_detected`, `scroll_attempted`, `scroll_denied` are kept in memory and printed **once at session cleanup** by `gesture_runtime_g14.py`. No camera images, hand data, cursor coordinates, target windows, model output, timestamps, microphone data or personal information are captured.

### Capri GUI / smoke

- New `CapriGestureAuditPolicy.cs` accepts **only** an exact fixed line from the local Python gesture child. Strict ASCII-digit regex with 1–6 digits per field, capped input length 192 and no arbitrary forwarding. New `CapriGestureProcess` status appends small failure counts after the child has fully stopped and released: `OFF · <reason> | M!0 R!0 A0 T0 S!0`.
- Meanings: `M!` Win32 move refused; `R!` readback mismatch; `A` minor OS correction; `T` valid pointer takeover detected; `S!` wheel injection rejected. No change to camera process ownership, consent or UI/theme; helper caption added inside Capri **Night City** Gesture Settings.
- `tests/test_c16_g171_cursor_scroll_audit.py` includes **11 fake-only checks** for small OS readback correction, rejected move (no retry), large mismatch, slow jitter, actual physical takeover, invalid readback, small scroll, near diagonal, truly diagonal suppression, wheel send failure, F12. Curation adds 11 cases to the existing 617 -> **target 628** gesture offline tests, and updates runner fixed count.
- Desktop smoke includes **6** audit-parser checks (valid/zero line; null; arbitrary path/frame suffix; negative/NaN; excessive length/overlarge counts), bringing G16 653 -> **target 659** smoke checks.

**Important:** These counts are **test targets** until owner returns actual Windows logs. No observed G17.1 PASS should be written based on source inspection.

## Windows: safe operator checks

The user is on G16 locally. Preserve the large number of **untracked files and backups**; never `git reset --hard`, `git clean`, `git add -A`, or force-push.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g17-1-pointer-scroll-diagnostics
# If already exists locally instead:
# git switch feature/c16-g17-1-pointer-scroll-diagnostics

# NO REAL CAMERA/POINTER INPUT:
python -m unittest discover -s tests -p "test_c16_g171_cursor_scroll_audit.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
```

**Expected but unverified:** targeted **11/11**, curated gesture **628/628**, desktop smoke **659 checks**, .NET build success (pre-existing `CS0649` warning is distinct from new failures). If any command fails, stop before physical testing and share **sanitized output**; do not jump to new gesture action mappings.

## Optional real Windows acceptance (ONLY after offline gates pass)

Start from the normal managed Capri mode (close old preview first):

```powershell
.\Start-Capri-Full.cmd
```

- Open **Capri Settings → CAPRI AVATAR → Gesture Control**. Verify the Night City Chat/All Chat/Mic controls still work. Leave **Left Hold OFF** and **Right Hold OFF**, **Scroll ON**. Current G15 typed per-session phrase remains **`IZINKAN KONTROL GESTUR DESKTOP G15`**. The future `Mulai Gesture` consent, slash popup, preview ON/OFF and custom mapping are G19–G20 work and **not active in G17.1**.
- After deliberate manual consent, use a harmless browser page with vertical scroll. Confirm the pointer centers exactly once after prearm, 🖐️ freezes/releases, 👆 slow movement has less stutter without jumps, and ✊ fist scroll responds to smaller hand motions. **Pointer must stay fixed throughout fist scroll.** Try diagonal motions and manual F12 Stop. Test horizontal only in an app that actually supports `HWHEEL`.
- Record only approximate qualitative smoothness, amount of scrolling, exit reason, and the local **numeric** `M/R/A/T/S` status. Avoid sharing raw camera/mic video, window contents, private audio, screenshots of secrets or precise desktop coordinates.
- Stop any session that unexpectedly exits. A real pointer takeover must still shut down, and a refused Win32 move is **not** silently retried. If `M!` > 0, Windows is refusing SetCursorPos; investigate driver/input desktop/permission context before modifying safety logic. If `R!` > 0, inspect clamp/race/readback; if `T` > 0, record whether user actually moved physical mouse/touchpad.
- At the end, ensure camera closes, no button remains held, Mic/Chat remain usable, and F12 works independent of the avatar preview.
- Do **not** claim hardware resolution or G17 complete until owner confirms slow pointer, reliable vertical/horizontal scroll, STOP and no stuck mouse input on the actual device.

## Risk and next G17.2 actions

- The UI still uses existing G15 gesture settings and G16 launcher; **no** change to camera preview appearance/position, which remains planned for G19/G20 Night City.
- This source update does not fix Windows denial of SetCursorPos, a custom cursor driver, external mouse software, or apps that ignore horizontal wheel events. It adds fail-closed evidence and limited low-risk scroll tuning.
- If physical behavior is still jittery, consider frame-time-normalized smoothing, tiny-axis acceleration and cursor sampling in a separate G17.2 branch **after capturing synthetic and native evidence**.
- If scroll still seems weak, distinguish gesture dwell, recognition loss, wheel injection error, wheel units, foreground app receiving wheel and application-level scroll behavior before increasing event rate/cap.
- Keep `docs/C16_GESTURE_PROGRESS_TRACKER.md`, `docs/PROJECT_STATUS.md` and this milestone QA synchronized with every owner validation or accepted adjustment. After G17 native owner acceptance, take a **checkpoint ref** before continuing G18 new gesture recognition.
