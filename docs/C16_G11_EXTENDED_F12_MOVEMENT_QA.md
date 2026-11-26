# C16 G11 — Extended F12-First REAL Gesture Cursor Trial

**Date:** 2026-11-26
**Branch:** `feature/c16-g11-extended-f12-movement-trial`
**Parent:** `feature/c16-g10-3-trusted-synthetic-process-bridge`
**Rollback:** `checkpoint/c16-g103-334-python-634-desktop-8status-pass-20261126`

**State:** code and 25 new offline mock tests committed. **G11 Python 359/359 and native physical Windows testing PENDING**. Do not claim completion from structural validation. Previously verified G10.3 baseline: Python 334/334 PASS, .NET 634/634 smoke PASS, 8 synthetic process bridge events PASS.

## User problem and ground truth

On the earlier `--finger-move-prearm-smooth-status` command, three separate owner-approved real webcam sessions ended after precisely **45 bounded cursor moves**. Observed `move_limit` with 80, 129 and 114 frames, all clicks=0 and cloud=OFF. Thus the system was issuing real Win32 moves, but ended before the user could visibly evaluate the responsiveness. The existing 120px-per-axis origin cap also made movement difficult to see on a full display.

## New G11 opt-in behavior

G11 adds exactly ONE longer-running, explicit opt-in CLI command:

```powershell
$gesturePython = ".\workspace\.venv-gesture\Scripts\python.exe"
& $gesturePython -m satou.control.gesture_finger_cursor_g6_3b --finger-move-prearm-smooth-status-f12
```

This is a **REAL Windows cursor movement and webcam command**. It will demand a different exact per-session manual approval phrase:

```text
IZINKAN KAMERA DAN KURSOR PANJANG G11
```

It cannot be started with the old `IZINKAN KAMERA DAN KURSOR G6.3B` consent; the new approval is not accepted by old CLI modes. No background auto-start, auto-consent, PC actions, clicks, drag, scroll, typing, screenshots, storage of frames/coordinates or cloud calls.

| Limit / behavior | Legacy G6.3B (unchanged) | G11 explicit F12 mode |
| --- | --- | --- |
| Move limit per session | 45 | 60,000 failsafe (not normally reached) |
| Frame limit | 400 | 120,000 failsafe |
| Session duration | 12 seconds | 10 minutes maximum backup |
| Maximum move per frame/axis | 12px | same 12px |
| Origin-relative permitted area | +/-120px each axis | +/-450px each axis |
| No hand before first acquisition | camera closes after 3.5s | camera stays open, **cursor OFF**, until hand returns, F12 or 10min backup |
| Temporary/long hand loss | pause then auto stop after ~1.2s | **PAUSE without movement**, require fresh open-hand anchor on return |
| F12, ESC/Q, preview close | STOP | STOP |
| Manual physical mouse takeover | STOP, no restore | STOP, no restore |
| Physical mouse button held | STOP | STOP |
| Lost permission/G7 OS lock, camera/read failure | STOP | STOP |
| Click, drag, scroll | OFF | OFF |

G11 is **not an endless or production-ready desktop controller**. F12 is the **normal stop**; 10 minutes, move count and frame count are independent safety backups, so the camera can still close without F12 if a guard fires. A user may restart only by granting a **new** exact typed consent. This design deliberately avoids an uncontrolled indefinite Windows input session.

The only change to `FingerMoveGate` for legacy sessions is to receive default immutable `MovementSafetyLimits` that duplicate its previous 12s/400frame/45move/120px policy. The extended limits are selected only when a separately validated `extended_enabled=True` option is passed to the trusted local runtime alongside prearm and G8 smoothing. Existing modes remain OFF/unchanged by default. The G7 cooperative desktop input OS lock and in-process GESTURE lease continue to be required.

In G11 the local OpenCV preview displays `G11 LONG MODE - F12 STOP` during pre-arm, then a compact runtime elapsed-seconds / movement-count label to make the test visually observable. Status G10.1 remains opt-in local JSON only.

## Testing requirements

### Step 1: Safe offline QA first (NO webcam / cursor movement)

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g11-extended-f12-movement-trial
python -m satou.control.gesture_qa_bundle_g9 --offline
```

Expected **359/359** across **22 curated suites**: legacy 334 + 25 new G11 cases. New tests use a fake Windows pointer, fake camera and deterministic clock; verify >45 moves / >400 frames / >12 seconds in long mode, F12 after moving, mouse takeover, held mouse buttons, hard 10min cutoff, pause with no hand without moving, separate consent, G7 lock-denial and no executable side effects from missing/invalid flags. **This target is not yet observed on owner's Windows.**

### Step 2: One explicitly consented real camera trial after 359/359 PASS

Close all other PC pointer controllers; use a blank desktop, never an email/browser/installer with dangerous clickable surfaces. Ensure F12 works and the physical mouse is within reach. Keep laptop display visible. Run the G11 command above manually and type the new approval phrase yourself. Open your hand with one visible index finger and observe pointer motion. Compare to 45-move baseline: the preview should stay open after 45 moves and after 12 seconds, subject to fail-safe stops. Observe the seconds/moves overlay. Press **F12** intentionally to end. Backup stop methods: **ESC/Q**, close the OpenCV preview, or physically move the mouse. Avoid pressing mouse buttons during the session because this is intentionally a STOP condition.

**Expected native acceptance** (do NOT claim before evidence): `stopped: emergency_f12` after movement count greater than 45 when the operator chooses F12; actual elapsed/session evidence longer than previous 12sec if kept running, cursor motion visibly follows finger, no clicks, cloud OFF, webcam released. If `manual_pointer_takeover` or `startup_unstable` happens unexpectedly, stop/review the log rather than disabling guards. If performance is poor, tune G8 smoothing separately; synthetic jitter results are not physical acceptance.

### Step 3: Desktop smoke optional non-regression

The G11 branch changes Python controller/QA only and does not modify WinForms code. If desired, verify prior desktop baseline `dotnet build apps/satou-desktop/Satou.Desktop.csproj -c Release` and `dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj -c Release`; expected **634** checks.

## Privacy / rollback

No camera frames, screen captures, landmarks, screen positions, secrets, local user files, memory, or model inputs are sent to Groq/cloud. Status JSON remains limited to synthetic phase/reason labels. Do not expose local logs/private paths in downstream UI, and never let Capri cloud commands authorize hardware. Preserve owner's untracked files, `.env.backup`, local audio, benchmarks, virtualenvs and model directories. **Never** run `git clean`, `git reset --hard`, `git add -A`, force pushes or production merges. Restore the non-destructive rollback checkpoint only after inspecting worktree.
