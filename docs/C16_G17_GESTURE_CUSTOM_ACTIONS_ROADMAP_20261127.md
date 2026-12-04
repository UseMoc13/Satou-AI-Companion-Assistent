## G25 — Checkpoint contract mock repair (2026-11-28 WIB)

**Owner's first Windows run:** checkout G25 succeeded; Python syntax **PASS**; `g25_contract` **FAIL**; no focused gesture, G9, .NET build, or smoke stages reached. Evidence preserved locally at `benchmarks/g25-checkpoints/20261128T093110Z-821aa4d77d` (not uploaded). `-DryRun` was only a plan preview.

**Reproduced root cause and committed fix on the SAME G25 branch:** the synthetic `git_fakes()` fixture incorrectly expected **3 args** for `git merge-base --is-ancestor`, whereas real code correctly sends **4**: `merge-base --is-ancestor <pinned-base-SHA> HEAD`. Four self-tests failed in a local reproduction; after matching exact four arguments with pinned SHA, **15/15 checkpoint-contract tests PASS in a local non-Windows reproduction**. The real Git ancestry guard and runtime gesture/F12/mic behavior are unchanged. PowerShell `-DryRun` output also corrected to **no tests or evidence collected**.

**USER WINDOWS RETEST PENDING (do not claim G25 PASS):** on existing branch run `git pull --ff-only`, then `python -m unittest discover -s tests -p "test_c16_g25_checkpoint_contract.py" -v`, then `powershell -ExecutionPolicy Bypass -File .\scripts\g25_windows_checkpoint.ps1`. Frozen targets remain **G9 1587/1587**, smoke **989/989**, 12 manual native acceptance checks. Never delete untracked backups or merge/tag automatically. Full account in [G25 documentation](C16-G25-final-qa-stable-checkpoint.md).

---

## C16-G25 — Final QA & Stable Checkpoint candidate (2026-11-28 WIB)

**Active branch:** `feature/c16-g25-final-qa-stable-checkpoint`, pinned on G24.6c commit `23dcfad8b9ad8956145abb324d3cf11ffc9ccf7f`. [Full checkpoint controls and manual native acceptance matrix](C16-G25-final-qa-stable-checkpoint.md).

**LATEST OWNER FEEDBACK:** G24.6c Hold-first cursor improvement **"sudah baik"** (behavioral acceptance) and requested progress + saved documentation. **Not proof** of G24.6c/G25 Windows 1587 offline / 989 smoke; no new Windows log supplied. Never promote test targets to observed PASS. Owner already accepted behavior of move-after-DOWN; remain mindful of auto-drag, MaxHold UP-before-repress and 150ms neutral rearm.

**G25 CHECKPOINT INFRASTRUCTURE COMMITTED, RELEASE NOT YET STABLE.** New `scripts/g25_checkpoint_qa.py` enforces exact G25 branch ancestry and clean tracked files (untracked backups untouched), performs fixed no-camera Python syntax + self-audit + focused gesture/preview/Mic tests + frozen **G9 1587/1587** + offline dotnet build + avatar smoke **989/989**, verifies actual pass markers, stores unique local evidence at `benchmarks/g25-checkpoints/`, stops on first failure. New **15-test** `tests/test_c16_g25_checkpoint_contract.py` verifies the evidence gate separately (does not change frozen 1587 denominator). Never auto merge/tag, call cloud, or mark manual input safety PASS.

**G25 AUTOMATED WINDOWS QA and 12 MANUAL NATIVE SAFETY CHECKS PENDING.** `python .\scripts\g25_checkpoint_qa.py --dry-run` then `python .\scripts\g25_checkpoint_qa.py`. Success state is **PASS_PENDING_MANUAL**, never stable. After the owner validates actual Hold/down-move/up, F12/STOP, hand loss, mic, camera hover/HIDE/OFF and continuity, only then consider a deliberate stable release action. Preserve all untracked assets, mic settings, .env backups and logs.

---

## C16-G24.6c — Hold-first Cursor Movement (2026-11-28 WIB)

**Current branch:** `feature/c16-g24-6c-hold-first-cursor-motion` from G24.6b. [Detailed reason, settings, tests, Windows acceptance](C16-G24-6c-hold-first-cursor-motion.md).

**Root cause from code:** with MoveCursor ON, mapped tick previously moved the Windows cursor first and then applied `HOVER_SETTLE_MS`, causing continuous hand motion to postpone Hold start even when `HoldStartMs` was short. **Moving the cursor is not a requirement for Hold**; in fact it can defer DOWN. User requests ability to move cursor only once an input is being held.

**G24.6c source committed, new Windows QA PENDING:** New per-pose **“Kursor bergerak hanya SETELAH Hold aktif”** checkbox (default OFF, old behavior retained) in Gesture Mapping. Requires selected enabled pose with Hold ON, Trigger OFF, Move cursor ON and left_hold/right_hold/drag action; C# + Python strict snapshot validation. ON: no cursor movement during HoldStart or Auto Rearm; bypass prepress HOVER_SETTLE only for this opt-in; perform successful real guarded mouse DOWN first, reset accumulated movement, then normal bounded movement while button is actually down. At MaxHold release before moving again. No-hand, Open Palm, F12/STOP, physical takeover and 700ms frame gap remain safe. G24.6b Auto Drag rearm/quotas unchanged; mode works with Auto Rearm OFF too. Legacy JSON missing field remains OFF.

**NEW TARGETS, not PASS:** 30 new hold-first synthetic tests, G9 curated **1587/1587**, .NET build SUCCESS, avatar desktop smoke **989/989** (+7). Run `powershell -ExecutionPolicy Bypass -File .\scripts\g24_6c_windows_acceptance.ps1` after checkout, then physical Hold DOWN-first movement, release safety and auto-drag gap acceptance. Do not merge before owner confirmation. G25 Final QA remains next pending milestone; preserve untracked files/backups.

---

## C16-G24.6b — Opt-in Left Hold + Move Cursor Auto-Drag (2026-11-28 WIB)

**Active branch:** `feature/c16-g24-6b-optin-left-auto-drag` based on G24.6a. [Full semantics, restrictions, test suite and manual Windows QA](C16-G24-6b-left-auto-drag.md).

**Owner requirement clarified:** while LEFT mouse button is held, move cursor to drag; at existing MaxHold release, then after adjustable Auto Rearm delay and normal Hold Start repeat **LEFT DOWN + bounded pointer movement** at most the selected count. This is intentional auto-drag and must be opt-in. The earlier G24.6a UI lock was deliberate and has now been relaxed ONLY for **Left Hold, Trigger OFF, Hold ON, Move cursor ON, Auto Rearm ON**. Right Hold+cursor, separate action `drag`, Trigger+Hold, keyboard/Mic/scroll/nav retain Auto Rearm prohibition. Legacy saved JSON still defaults Auto Rearm OFF. Settings shows **AUTO-DRAG AKTIF** and requires new explicit consented session after Save.

**Safety implementation:** G24.6b counts every auto-drag LEFT DOWN against BOTH click quota and drag quota; pointer moves only while left button is held during repeated cycles, never in between. MaxHold LEFT UP must occur BEFORE another movement frame; no repeat until successful release, full configured delay and HoldStart. Hand loss, Open Palm, pose switch, F12/STOP, physical pointer takeover and >700ms tracking gaps cancel/release instantly. Quota denial cancels queue and requires normal neutral rearm; no automatic restart after refill. Old regular drag and left hold Auto Rearm OFF unchanged.

**CODE AND TESTS COMMITTED; WINDOWS ACCEPTANCE PENDING:** 28 new synthetic auto-drag tests, previous 27 Auto Rearm regression updated without skip, 4 desktop smoke assertions; G9 offline **1557/1557 TARGET**, .NET build SUCCESS target, avatar smoke **982/982 TARGET**. Run `powershell -ExecutionPolicy Bypass -File .\scripts\g24_6b_windows_acceptance.ps1`; then check physical LEFT DOWN/movement/LEFT UP, time gate, count and stop safety. No auto-merge, G25 stable checkpoint only after owner approval. Preserve untracked files.

---

## C16-G24.6a — Auto Rearm locked reason + 2 test repairs (2026-11-28 WIB)

**Active branch:** `feature/c16-g24-6a-auto-rearm-lock-explanation-and-test-fix`, from G24.6. [Owner screenshot/log diagnosis, code and Windows retest](C16-G24-6a-auto-rearm-locked-UI-regression-repair.md).

**OWNER SCREENSHOT ACTUAL:** `Tahan klik kiri`, Trigger OFF, Hold ON, but `Izinkan cursor saat pose` (Move Cursor) checked; therefore Auto Rearm, delay and max repeats are disabled by design to avoid automatically repeating drag-like mouse holds. This is NOT a quota gate issue or UI bug. **Safe immediate fix:** uncheck Move cursor for that pose, then enable Auto Rearm. New UI clearly states this lock reason at the checkbox and shows how MaxHold 15000ms affects when another hold can begin. Same centralized `CanAutoRearm` predicate drives both Settings and validation. Never auto-enable repeating when MoveCursor ON.

**OWNER WINDOWS G24.6 FAILS:** synthetic `test_c16_g246_same_pose_auto_rearm.py` **24 run/2 FAIL**, with `tracking_gap` vs expected rearm and paused vs expected holding. BOTH tests simulated >700ms missing camera frames (975ms, 750ms and 1100ms). Real G14 `MAX_FRAME_GAP_MS=700` correctly fails closed and releases held input. **No production 700ms safety adjustment**. G24.6a fixes synthetic timestamps to remain <=700ms, adds three explicit left-hold locked/gap-release tests, and one desktop eligibility smoke check.

**CODE COMMITTED, new Windows QA PENDING:** focused Auto Rearm target **27/27**, G24.5b feedback **37/37**, G24.5c Hold stability **22/22**, full G9 **1529/1529**, .NET build SUCCESS, desktop smoke **978/978**. Run `powershell -ExecutionPolicy Bypass -File .\scripts\g24_6a_windows_acceptance.ps1` then physical Click/Hold on Notepad with and without Move cursor. Existing Mic/F12/STOP, quota, preview, hand-loss/pose-release safety unchanged. Do not auto-merge; preserve untracked files/backups. G25 still pending Windows acceptance.

---

## C16-G24.6 — Same-pose Auto Rearm with bounded repeats (2026-11-28 WIB)

**Working branch:** `feature/c16-g24-6-optin-same-pose-auto-rearm` based on G24.5c. [Full contract, examples, Windows QA](C16-G24-6-optin-same-pose-auto-rearm.md).

**Owner request:** after an input completes and gate is waiting for rearm, allow the **same uninterrupted gesture** to fire again after configurable ms, with an explicit max count. For existing Horns=Right Hold, Trigger OFF + Hold ON, this means **RIGHT UP on MaxHold → wait delay → normal HoldStart → new RIGHT DOWN**, at most N extra times. Do not auto-rearm initial unauthorized Horns, hand loss, F12, takeover, invalid pose or rate denial.

**G24.6 COMMITTED; new Windows tests PENDING.** Gesture Mapping per-pose Auto Rearm checkbox (default OFF), delay **300–5000ms** default 800, max **1–5 extra repeats** default 2. Supported ONLY left/right Trigger-only Click and Hold-only button, Move Cursor OFF. Strict Python and C# schema validation and old JSON default OFF; no Drag, scroll, keyboard, navigation, Mic or Trigger+Hold auto. Button must be UP before another Hold; all old safety checks, rate budgets, cooldown, first 150ms neutral, MaxHold, F12 and Stop are unchanged. Cosmetic status: `Rearm` while waiting.

**QA targets NOT YET PASS:** G24.6 synthetic **24/24**, state feedback **37/37**, curated offline G9 **1526/1526**, .NET build SUCCESS, avatar smoke **977/977**. Run `powershell -ExecutionPolicy Bypass -File .\scripts\g24_6_windows_acceptance.ps1` then physical Horns Right Hold/release, repeat ceiling, hand loss/F12, and other gesture regression. Do not auto-merge; preserve untracked files and backups. G25 stable checkpoint remains next once owner accepts.

---

## C16-G24.5c — Horns Right Hold pre-DOWN stability (2026-11-28 WIB)

**Active branch:** `feature/c16-g24-5c-hold-prepress-stability`, from Windows-verified G24.5b. [Full source diagnosis, tests and operator QA](C16-G24-5c-hold-prepress-stability.md).

**OWNER ACTUAL BASELINE:** 20261128-080506 Windows log: G24.5b status 35/35, hover 29/29, themes 49/49, preview 43/43, keyboard 36/36, offline gesture G9 **1478/1478 PASS**, .NET build **SUCCESS** (historical CS0649), avatar smoke **965/965 PASS**. User confirmed Horns already mapped correctly to **Right Hold, Trigger OFF, Hold ON**. This was NOT a misconfiguration. The log contains no physical per-frame gate trace.

**Source diagnosis and implemented limited repair:** `MappedGestureGate.tick` previously allowed **only one** short nonaction classifier blip (<100ms); two ILY/cursor_only samples during Horns HoldStartMs could revoke pose authorization before RIGHT DOWN, forcing Rearm. G24.5c allows **up to three <=150ms nonaction blips**, exclusively for **Hold-only left/right button BEFORE DOWN**, then requires **90ms uninterrupted Horns reconfirmation** plus original HoldStartMs before any press. No input on blip frames. Once mouse RIGHT DOWN exists, any wrong pose/lost hand/Open Palm immediately releases as before; F12, STOP, active rate budget, physical takeover, session limit, max duration, other enabled actions and all trigger/drag/keyboard behavior unchanged. UI classifies `mapped_pose_blip_guard` as **Hold...**, not Rate Limit.

**G24.5c code/tests/docs COMMITTED; NEW Windows retest PENDING.** 22 new synthetic Hold safety tests + 1 new status projection assertion; new G9 **1501/1501 TARGET**, desktop smoke **965/965 TARGET** (unchanged), .NET compile success target. Run `powershell -ExecutionPolicy Bypass -File .\scripts\g24_5c_windows_acceptance.ps1` and then do real Horns test, including immediate release after actual DOWN. No merge to main, G25 remains Final QA after owner acceptance; preserve untracked local assets/backups.

---

## C16-G24.5b — Gesture State Feedback for noninput Horns (2026-11-28 WIB)

**Active branch:** `feature/c16-g24-5b-gesture-state-cursor-feedback` from `feature/c16-g24-5a1-hover-hitbox-init-fix`. [Full design, owner video interpretation and Windows retest](C16-G24-5b-gesture-state-feedback.md).

**Owner baseline ACTUALLY PASSED:** G24.5a1 hover 29/29, theme 49/49, preview 43/43, keyboard 36/36, G9 offline 1443/1443, .NET build SUCCESS (historical CS0649), avatar smoke 953/953. Owner video showed Horns=Click often in gate REARM / DWELL, not a proven rate denial; index_only moves pointer. New request is aesthetic state text when gesture cannot input, **NOT relaxing rate limits**.

**G24.5b code committed; Windows regression NOT YET RUN:** new pure gate-state cue module maps actual `MappedGestureGate.tick` reasons into `rearm`, `hold`, `cooldown`, `rate`, `handoff`, `clear` with bounded fixed-token output. Desktop WinForms existing click-through adaptive overlay now shows matching custom text and hides on clear/STOP. Existing custom `Cooldown` value remains unchanged; new defaults `Rearm`, `Hold...`, `Rate Limit`, `Handoff`. Font, ON/OFF, Auto/side and Settings visual-only test selector remain. Data migration in memory only. **No changes** to real gate/quotas/mouse/keyboard/mic/F12/consent/window ownership.

**NEW test targets, PENDING:** G24.5b state **35/35**, full G9 **1478/1478** (1443+35), .NET build SUCCESS, desktop smoke **965/965** (953+12). Run `powershell -ExecutionPolicy Bypass -File .\scripts\g24_5b_windows_acceptance.ps1` on new branch. Then perform physical Horns rearm vs rate vs dwell, customized labels, Show/Hide/Off preview and cursor performance checks; G25 Final QA & Stable Checkpoint remains blocked until owner acceptance. Do not auto-merge; protect untracked assets.

---

## C16-G24.5a — Native preview hover controls + cursor hint visual test (2026-11-28 WIB)

**Working branch:** `feature/c16-g24-5a-rate-hint-hover-preview-controls`, from Windows-verified G24.5. [Full design, diagnosis and retest checklist](C16-G24-5a-rate-hint-hover-preview.md).

**ACTUAL OWNER G24.5 WINDOWS RESULTS:** theme **49/49 PASS**, preview **43/43 PASS**, keyboard **36/36 PASS**, G9 **1414/1414 PASS**, .NET build SUCCESS (legacy CS0649), smoke **952/952 PASS**. Native camera Night City/Dock screenshot confirms theme; cursor label **not seen**, but screenshots show `Gate=rearm`, `Map=off`, `HANDOFF physical_displacement` and the selected `Rate C30/5s D6/30s S100/60s`. Selected quotas are **not** actual denial. The real `MappedGestureGate` is the source; only `mapped_*_rate_limit` leads to verified `TRUE_RATE_DENIAL` and cursor toast. Do not mislabel dwell/rearm/physical handoff as rate limit.

**G24.5a COMMITTED / Windows NEW QA PENDING:** Added no-camera Settings button **TEST TEXT DI KURSOR · VISUAL SAJA** for current custom text/font/location without consuming an action quota. Camera preview ON now removes native Windows titlebar **only on verified OWN Python HWND** after installing a HighGUI mouse callback; hover draws 3 small custom buttons (min/max-restore/close). Close uses normal owner-loop stop and release; native styling failure retains original titlebar. Header drag remains nonblocking; HIDE/OFF stay camera-only/no painting. No rate-budget, gesture mapper, Mic or keyboard injection changes.

**NEW TARGETS, NOT YET PASS:** hover suite **29/29**, G9 **1443/1443**, build SUCCESS, avatar smoke **953/953**; then physical hover/maximize/minimize/close/F12 and preview ON/HIDE/OFF/overlay true denial tests. Run `powershell -ExecutionPolicy Bypass -File .\scripts\g24_5a_windows_acceptance.ps1`; keep untracked files and no auto-merge. G25 Final QA/Stable Checkpoint after owner acceptance.

---

## Owner-directed G24.5 addition — 2026-11-28 (newest scope)

Following **actual successful G24.4a Windows automated tests** (G19.3
27/27, G9 1411/1411, .NET build SUCCESS, smoke 940/940), the owner
explicitly requested another UI increment **before G25**:

- **G24.5 Camera Night City / Dock**: third camera preview theme matching
  compact burgundy/magenta/cyan Capri dock style (reference screenshot),
  preserving ON/HIDE/OFF and all gesture/mic/keyboard safety.
- **G24.5 Cursor rate feedback**: true input rate-limit denial only,
  local click-through text beside cursor, customizable default `Cooldown`,
  selectable fonts and ON/OFF, AUTO/above/below/left/right with
  monitor-edge fallback. No change to actual rate quotas or mouse input.
- **G25 Final QA & Stable Checkpoint** remains the sole next milestone
  **after G24.5 Windows and native UI acceptance**.

**Working branch:** `feature/c16-g24-5-dock-theme-cursor-feedback`.
**Implemented and committed; owner Windows QA PENDING** (49/49 themes,
1414/1414 offline, desktop build and 952/952 smoke targets).
[Detailed code and acceptance](C16-G24-5-dock-cursor-feedback.md).
The following older "only two items" section predates the owner's new
G24.5 addition and is retained as historical evidence.

---

## Owner-final Gesture scope update — 2026-11-28 (supersedes outstanding feature proposals)

The old G17–G25 table below is retained as the ORIGINAL development
specification; its unimplemented optional items are **not** release blockers
after the owner's G24.3 physical satisfaction report.

**Only two final items:**
- **G24.4 — Camera Preview Theme:** Night City + Modern Black selector,
  full local HUD skins, camera/skeleton/deadzone, fixed F12/status labels
  and best-effort dark titlebar, with the existing preview sizes, corner
  placement, ON/HIDE/OFF and Capri-avoiding TopMost. Implemented in
  `feature/c16-g24-4-preview-night-city-modern-black`; OWNER Windows
  build/theme visual acceptance not yet recorded.
- **G25 — Final QA & Stable Checkpoint:** owner approved full Windows
  regression and native live input/preview/Mic/keyboard acceptance,
  synchronize docs, preserve safe recovery checkpoint, no auto-merge.

The owner considers existing gesture Hold-to-Talk **Hold/Release**, with
release on hand disappearance, sufficient. No further Mic feature
milestone; keep current ownership protections. Do **not** re-open generic
Discord/Steam/Ollama pointer injection research without specific evidence.
No live preview editing, custom arbitrary mappings, profile clones or
new gesture action research in the final release scope. The older G25
matrix remains a historical source for *QA*, not a demand to add features.

Full implementation and acceptance checklist:
[C16-G24-4-preview-night-city-modern-black.md](C16-G24-4-preview-night-city-modern-black.md).

---

# C16-G17–G25 — Capri Gesture Reliability, Slash Popup & Custom Action Mapping Roadmap

**Date:** 2026-11-27 (WIB)  
**Planning branch:** `feature/c16-g17-gesture-custom-actions-roadmap` (documentation/planning only)  
**Baseline preserved:** `feature/c16-g16-capri-unified-voice-chat-gesture`  
**State:** Roadmap committed; new gesture action engine, slash popup, custom UI, and Mic hold-to-talk **NOT implemented or accepted** in this branch.

## G22.2 CURRENT IMPLEMENTATION — editable rate controls, native QA pending

**Active branch:** `feature/c16-g22-2-responsive-gesture-rate-clarity` · [pre-update backup](C16_G222_PREUPDATE_RATE_LIMIT_BACKUP_20261127.md) · [full QA](C16_G222_CONFIGURABLE_RATE_LIMITS_QA_20261127.md). Parent G22.1 XBUTTON Forward/Backward implementation remains unverified on owner Windows; current user requested **configurable rate limits** before further milestones.

In Capri Gesture Control, owner can choose **Click/Nav 6/12/20/30 per rolling 5/10/15/30s; Drag 2/4/6 per fixed 30s; Scroll 50/100/150 per fixed 60s**. Defaults are 12/10s, Drag 4/30s, Scroll 100/60s; OFF/unlimited not supported. Existing persisted custom timings, 17 mappings, cursor landmark, Chat/Voice, consent and F12/STOP remain. Rate capacity is consulted only for a NEW Trigger/Hold/Navigation dispatch, no longer for every frame of an already fired one-shot gesture; Open Palm 150ms rearm remains independent and mandatory for changing action poses. Fake-only 19 new QA assertions, G9 975, desktop smoke 842 targets. G21.5 is last owner-verified milestone (18/18, G9 915/915, smoke 824/0, .NET build SUCCESS). G22.1/2 are still **Windows QA PENDING**, not PASS. G23 Mic hold and G24 keyboard stay gated.

---

## G23.1 CURRENT IMPLEMENTATION — owner-scoped Mic request protocol (NOT live PTT)

**Working branch** `feature/c16-g23-1-owner-scoped-mic-protocol` from owner-verified `checkpoint/c16-g23-0-owner-windows-verified-20261127`. [Pre-code backup](C16_G231_PRECODE_OWNER_PROTOCOL_BACKUP_20261127.md) · [G23.1 QA](C16_G231_MIC_OWNER_PROTOCOL_QA_20261127.md) · [G23.0 owner Windows acceptance](C16_G230_OWNER_WINDOWS_ACCEPTANCE_CHECKPOINT_20261127.md). Owner G23.0 result: G22.4 focused **25/25 PASS**, G9 **1025/1025 PASS**, .NET build SUCCESS, smoke **882/0 PASS**, manual F9→Whisper `Hello.`→Capri reply→Supertonic playback confirmed. G23.1 is newly implemented, **WINDOWS QA PENDING**.

G23.1 implements pure, strictly validated local Mic request schema for explicit **start/submit/cancel**, a one-pending/one-active lease with unique request/session IDs and distinct VoiceEngine owner token, both separate user Gesture and Mic consent, >=300ms stable Hold, two-second ACK expiry, 500ms minimum submit and 20s max gesture capture intent, F12/cancel owner-only result, capped128 anti-replay requests. Python and C# parsing remain **unwired** to live VisualVoiceFeed/VoiceEngine; the new `capri_mic_hold` gesture is still **draft-only/blocked** by both C# and Python supported runtime action allowlists. No camera/Mic or LLM tool permission is granted by this milestone. Existing F9/GUI Mic is unchanged and real PTT cannot yet be used.

Offline QA targets only: focused new Python **25/25**, G9 curated **1050/1050** (previous owner verified 1025+25), .NET desktop smoke **892/0** (882+10) and build SUCCESS, Voice/Chat F9 sanity test. **G23.2** will require a separate human Mic permission and a live VoiceEngine-issued owner-ACK event adapter that never toggles manual recordings; no native Mic activation before its own approval/QA.

---

## G23.0 CURRENT IMPLEMENTATION — pure Mic gesture owner proof; MIC ACTION STILL BLOCKED

**Branch:** `feature/c16-g23-0-mic-ownership-preflight` · [pre-code backup](C16_G230_PRECODE_MIC_OWNERSHIP_BASELINE_20261127.md) · [Mic ownership audit and G23.0 QA](C16_G230_MIC_OWNERSHIP_PREFLIGHT_QA_20261127.md). User's most recent G22.4 Windows log showed build SUCCESS, smoke 867/0 PASS, Voice F9 ready, **but focused and curated Python test import failure**. Parent fixed the test-only issue in `486dc2e0`, still pending owner retest (focused 25, curated 1025 targets).

G23.0 introduces only a pure WinForms-side `CapriGestureMicOwnershipPolicy` contract, **no live gesture-to-microphone wiring**. Mic needs a second explicit human permission in addition to Gesture Mulai, managed Capri `voice.ready`, phase idle, exact Hold mapping with >=300ms stability, no F9/GUI/Studio/pending state. It must have a **matching VoiceEngine ACK and separate VoiceEngine owner token**; when verified owner, release after >=500ms may intend SubmitOwnerOnly, short release/F12 may intend CancelOwnerOnly, otherwise no action. The current `voice.control toggle` is NOT suitable for gesture release and must not be reused: phase recording without ownership cannot prove Mic belongs to gesture. C#/Python `capri_mic_hold` runtime allowlists remain OFF and no microphone side effects occur in G23.0. 15 new synthetic .NET smoke checks, target **882/0**; curated Python count remains **1025** target pending retest. G23.1 permission/IPC/VoiceEngine owner method is future gated work, not implemented or approved.

---

## G22.4 CURRENT IMPLEMENTATION — reason-aware rate diagnostics + configurable Drag/Scroll periods

**Branch:** `feature/c16-g22-4-live-rate-reason-and-window-controls`; [pre-code backup](C16_G224_PREUPDATE_RATE_DIAGNOSTICS_BACKUP_20261127.md) · [G22.4 QA/handoff](C16_G224_RATE_DENIAL_DIAGNOSTICS_QA_20261127.md). Owner G22.3 Windows automated focused **25/25 PASS**, curated **1000/1000 PASS**, desktop .NET build SUCCESS and smoke **850/0 PASS**, Capri Voice F9 ready. User says rate-limit still appears with index neutral and slow gestures, but supplied log has **no live gesture action-denial evidence**. G22.4 therefore adds observable real-denial-vs-rearm-vs-cooldown diagnosis and fixes early mapped scroll quota inspection (stationary fist / within RepeatMs must not be falsely blocked).

Rate windows now separately adjustable: Click/Nav action count 6/12/20/30 per 5/10/15/30s unchanged; Drag 2/4/6 per **new 10/20/30s**; Scroll 50/100/150 per **new 15/30/60s**. Live preview shows selected quota counts and `BLOCKED` only if a requested action was actually denied; Capri Settings status parses bounded `ACTIVE_RATE` and `TRUE_RATE_DENIAL` without forwarding raw process output. Index/other cursor neutral 150ms, F12/STOP, physical takeover and input release invariants unchanged. **G22.4 Windows/native QA PENDING**: focused 25/25, curated **1025/1025**, .NET smoke **867/0** targets only. G23 Mic hold and future keyboard milestones remain gated.

---

## G22.3 CURRENT ADDENDUM — selectable finger neutral/rearm (Windows QA PENDING)

**Newest code branch:** `feature/c16-g22-3-selectable-cursor-neutral-rearm`. Owner G22.2 automated Windows results: G22.1 focused 41/41 PASS, G22.2 focused 19/19 PASS, G9 curated **975/975 PASS**, .NET build SUCCESS, desktop smoke **842/0 PASS**, Capri Voice F9 ready. **G22.3 implementation is untested on owner Windows**: target focused 25/25, curated 1000/1000, smoke 850/0 and native index + Open Palm + F12/STOP. [G22.3 QA](C16_G223_SELECTABLE_NEUTRAL_REARM_QA_20261127.md) · [pre-code backup](C16_G223_PREUPDATE_NEUTRAL_REARM_BACKUP_20261127.md).

Selecting a MediaPipe **cursor landmark** (index tip 8) is NOT the same as selecting a **rearm pose**. New Capri Gesture Control dropdown chooses exact single-finger cursor rearm (index/thumb/middle/ring/pinky), Open Palm only, or legacy all active Cursor Move poses. Selected finger must already be enabled with Cursor Move mapping; selecting it does not turn an action into neutral, grant input access, or reset a real rolling rate quota. Open Palm always releases mouse buttons and re-arms after 150ms. Loss of hand never rearms. All G22.2 rate choices, G22.1 guarded browser navigation, G20.2 consent and F12/STOP remain. **G23 voice/mic** is still pending full G22.3 native QA.

---

## G22.1 CURRENT IMPLEMENTATION — owner G21.5 verified; navigation native QA pending

**Current branch:** `feature/c16-g22-1-bounded-foreground-navigation` · [pre-source backup](C16_G221_PREUPDATE_BASELINE_BACKUP_20261127.md) · [G22.1 QA/handoff](C16_G221_BOUNDED_FOREGROUND_NAVIGATION_QA_20261127.md) · [gesture tracker](C16_GESTURE_PROGRESS_TRACKER.md). Parent G21.5 owner Windows automated QA **18/18**, curated **915/915**, desktop smoke **824/0**, .NET build SUCCESS; Capri F9 ready, owner reports "sepertinya sudah aman". G22.1 implementation is committed but its own Windows/native QA is **PENDING**.

Implemented in this branch: explicitly enabled *per-pose* one-shot **Backward (XBUTTON1)** / **Forward (XBUTTON2)**, valid only with **Trigger ON, Hold OFF, MoveCursor OFF**. Exact foreground+hovered HWND and process/class allowlist protects Chrome, Edge, Firefox and File Explorer; unknown targets disarm until new 150ms Open Palm rearm. Existing 20ms customizable Trigger/Cooldown, 12 combined button/navigation actions / rolling 30s, F12/STOP, physical takeover, UP-only cleanup, G20.2 consent, 17 poses, landmark selector, single-dropdown editor all remain. NO keyboard, Mic, URLs, app automation or cloud. **QA targets only:** G22 focused 41/41; curated G9 956/956; C# smoke 834/0; .NET build SUCCESS and native Windows acceptance. G23 Mic PTT, G24 keyboard shortcuts, G25 integration remain separately gated.

---

## G21.3 Four new poses, visual emoji names and 13→17 compatibility (2026-11-27)

**Historical G21.3 implementation (superseded by G22.1 current section):** `feature/c16-g21-3-17-pose-catalog-emoji-migration` · [QA checklist](C16_G213_FOUR_NEW_POSES_EMOJI_MIGRATION_QA_20261127.md). Actual owner G21.2 automated Windows evidence: Drag 23/23, Dispatcher 13/13, Mapping 27/27, curated offline 860/860, .NET build SUCCESS (old CS0649), smoke 805/0, Capri Voice F9-ready; owner says previous changes work. G21.3 adds only four precise hand configurations: middle finger alone, pinky finger alone, thumb+index+middle, and index+middle+ring, upgrading the registry 13→17. All 17 Gesture Mapping pose names now have emoji icons, while saved machine IDs remain unchanged and the original first 13 indexes are stable. A complete older 13-row v1 profile is upgraded **in memory** to 17 with **four new disabled/no-action** rows, preserving all old mappings/timings and not rewriting the file until human Save. Python strictly checks 13 or 17 canonical sets before input; wrong/truncated sets still fail closed. No native camera, cursor, consent, mic/keyboard, or G21.1.2 dropdown implementation changes. **New Windows-unverified targets:** G213 18/18, G181 16/16, G193 27/27, G9 curated 878/878, desktop smoke 813/0, main .NET build success. New live pose detection and visual dropdown acceptance required before G22 Forward/Backward.

## G21.2 Bounded Drag kiri and fail-safe release (2026-11-27)

**New implementation branch:** `feature/c16-g21-2-bounded-drag-release-reliability`, parent G21.1.2 owner automated acceptance. [G21.2 QA](C16_G212_BOUNDED_DRAG_RELEASE_QA_20261127.md). Owner confirms G21.1.2 dropdown safe; Windows log focused G211 13/13, curated G9 837/837, C# smoke 797/0, .NET desktop build SUCCESS (old CS0649), Capri Voice F9 ready. G21.2 activates ONLY **Drag kiri** among G19 planned draft actions: local profile `drag` requires **Hold ON, Trigger OFF, MoveCursor ON**; existing approved mouse LEFT DOWN → bounded cursor movement → LEFT UP, with F12, STOP, Open Palm, missing hand/pose/gap and physical takeover release. Active Drag starts limited **4/rolling 30s** in addition to existing 12 button/30s budget; MaxHold ≤15s, timed-out Drag disarms cursor until neutral rearm, UP failures preserve held marker for bounded UP-only recovery. Do not enable keyboard/Mic/Forward/Backward, and do not alter G21.1.2 popup or G20.2 approval. **New G21.2 Windows-unverified targets:** focused G212 23/23; G211 13/13; G193 27/27; curated G9 860/860; C# smoke 805/0; main .NET build success. Require a real disposable Drag, F12, STOP and release safety test before G22.

## G21.1.2 confirmed native dropdown regression hotfix (2026-11-27)

**Active branch:** `feature/c16-g21-1-2-single-dropdown-lifecycle-hotfix`; [G21.1.2 QA](C16_G2112_SINGLE_POPUP_LIFECYCLE_QA_20261127.md). Owner's G21.1.1 Windows **automated checks are green**: G211 13/13, G193 27/27, G9 curated 837/837, .NET desktop build success, desktop smoke 789/0. However *real screenshots* show Gesture Mapping dropdowns remain open and stack across page navigation into Teleport FX. This is a confirmed native UI failure, so G21.1 is NOT fully accepted. The root cause is G21.1's `ToolStripDropDown.AutoClose=false` combined with `Close(AppClicked/ItemClicked/Keyboard/AppFocusChange)`—WinForms pre-cancels non-`CloseCalled` requests. G21.1.2 now explicitly uses CloseCalled for all application-driven closes and serializes exactly one mapping popup; page transitions or opening normal ComboBoxes dismiss any stale menu and cancel pending openings. Deferred disposal safeguards remain. **New automated target: 797/0 smoke** (+8); Python curated 837/837 unchanged. **Native close/select/ESC/outside/page switch/no-overlap acceptance is required** before advancing to G21.2 Drag. No new mouse/keyboard capabilities were added.

## G21.1.1 quality hotfix checkpoint (2026-11-27)

**Active implementation branch:** `feature/c16-g21-1-1-qa-discovery-smoke-contract-fix`; [G21.1.1 QA](C16_G2111_QA_DISCOVERY_SMOKE_HOTFIX_20261127.md). Owner Windows G21.1 log: dispatcher Python **26 PASS**, but 13 duplicate G193 tests were unintentionally imported as a `unittest.TestCase` subclass; curated G9 stopped at **count_mismatch (26 vs 13)**, not a gesture-action failure. G193 standalone **27/27 PASS**. .NET main build SUCCESS (old CS0649), desktop smoke **compile FAIL CS0246 SettingsForm** because smoke's selected-source project does not include the full UI class. Hotfix changes G211 fixture import to module alias and extracts Settings' native/mapping dropdown focus tracker as a small shared pure class in SettingsVisualTheme used by both runtime UI and smoke. **Targets remain 13 new G211, 837 curated, 789 smoke; not yet owner Windows verified.** No changes to UI popup behavior, gesture consent, safety or mouse backend. Require native dropdown, F12 and Stop tests before starting G21.2 Drag.

## Current implementation checkpoint — G21.1 mouse/scroll dispatch + dropdown focus (2026-11-27)

**Active implementation branch:** `feature/c16-g21-1-mouse-dispatch-dropdown-focus-stability`. [G21.1 QA](C16_G211_DISPATCHER_DROPDOWN_QA_20261127.md) · [Tracker](C16_GESTURE_PROGRESS_TRACKER.md). Owner's actual G20.2 Windows automated QA: Python 10/10 focused, G9 824/824 curated, C# smoke 786/0, .NET build success, Voice F9-ready and the compact dialog reported working. User reports Settings dropdown can still instantly disappear. The new code audits explicit allowed mouse/scroll routing instead of adding new input permissions, and prevents Capri topmost reassert over open ComboBoxes/custom mapping popovers; custom ToolStrip's auto-close replaced with explicit outside click handling and deferred cleanup. **New G21.1 targets, unverified on Windows:** 13 focused Python, 837 curated, 789 desktop smoke and .NET build. Native dropdown selection, cancel/ESC/outside/page-switch and gesture F12/STOP/UP cleanup are acceptance gates.

**Next:** G21.2 Drag and fail-safe release only after the owner confirms G21.1 native safety. Preserve G20.2 modal, already-mapped G19.3 actions, previous G17/G18/G19 milestones and user untracked files. G22–G25 remain future separately gated work. Historical rows below reflect earlier planning and should not be mistaken for current implemented acceptance.

## Current roadmap checkpoint — G20.2 button confirmation (2026-11-27)

**New active implementation branch:** `feature/c16-g20-2-minimal-button-confirmation`, based on G20.1. [G20.2 QA](C16_G202_MINIMAL_BUTTON_CONSENT_QA_20261127.md) and [tracker](C16_GESTURE_PROGRESS_TRACKER.md) supersede this roadmap's historical planning-only status for **current development**; older stage descriptions remain as historical evidence.

**G20.1 owner actual Windows automated acceptance:** G20 Python 8/8 PASS; curated offline 822/822 PASS; .NET build success (existing CS0649); desktop smoke 784/0 PASS; screenshot verifies prior long Night City popup was displayed. New requested UX: compact Night City style, **screen-centered**, only Durasi/Preview/F12 or STOP plus buttons **Batal/Mulai**, no typed confirmation text. **G20.2 implemented** as shared Settings and Capri Chat `/` modal with human button-click approval, internal G20 C#→Python pipe token retained after click as a fail-closed protocol (not user-typed); custom mapping dropdown and gesture input safeguards unchanged. **G20.2 targets pending owner Windows QA**: 10 focused G20 tests, 824 curated offline, 786 desktop smoke, successful .NET build; actual native popup position, approval/cancellation, F12, Stop and button-release still to check.

**Next:** Proceed to **G21 restricted mouse/scroll dispatcher audit** only after G20.2 modal/start/Stop native acceptance; keep already-supported G19.3 action mappings instead of duplicate input paths. G22 Forward/Backward, G23 Mic Hold, G24 keyboard shortcuts and G25 integration remain separate permission-gated milestones.

## 0. Evidence from owner Windows G16 acceptance

The owner sent this actual Windows terminal evidence:

- `python -m unittest discover -s tests -p "test_c16_g16_unified_voice_gesture_source_contract.py" -v` -> **5/5 PASS**.
- `python -m satou.control.gesture_qa_bundle_g9 --offline` -> **617/617 PASS**, `camera=OFF; cursor_moves=0; cloud=OFF`. The console line `[C16-G15] camera_active` appears during mocked tests; it does **not** prove a camera was actually opened.
- `dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj` -> **653 checks, failures=0**.
- `.\Start-Capri-Full.cmd` built the desktop with only the **pre-existing CS0649** warning, started managed Capri VoiceEngine, and completed a **real F9 mic transcription, LLM response and Supertonic playback**. Observed transcription was `Hello.`, and the voiced reply completed. This is **one successful voice session**, not a real gesture+voice concurrency acceptance.
- Separate observation: console reported `model=gemma3:4b` and `response_runtime=legacy`; this differs from the configured target of cloud Groq companion + local Qwen assistant. Keep as a **separate S16 routing configuration audit**, not evidence of a G16 gesture regression.

No new camera, cursor, scroll, buttons, keyboard injection or tool workflow was physically tested in these logs. Previous **G14.4** real sessions had `cursor_move_failed` and `manual_pointer_takeover`, and smooth slow movement/strong scroll remain open quality questions.

**Preserve:** S15 C6.13 Night City Chat/All Chat/voice, G15.1 identity restoration, G16 unified launcher, single Python VoiceEngine, local-only gesture camera process, consent, F12/ESC/Q emergency stops, strict model/privacy boundaries, and every untracked owner file (`.env.backup`, benchmarks, local tests/audio manifests, virtual environments, assets). Never `git clean`, `git reset --hard`, auto-add all files, or force-push for recovery.

## 2026-11-27 owner-approved test sequence + early G19.1 delivery

Owner reports **real G17.8 gesture startup working** and validated **G17.8.1 10/10 focused + 692/692 offline**. They explicitly request **postpone detailed native scroll/click/drag tuning until the mapping for each recognized pose can be customized**. The eventual native F12/Stop/button-release acceptance requirement is **not waived** and must pass before G21 actions are considered safe/release-ready.

**G19.1 UI foundation implemented ahead of full G18/G19:** Capri Night City Settings now has a thumb-on-palm deadzone editor **60–140% (default 100%)** plus an immediately updating **static Night City hand diagram** with cyan region sized using the same depth and palm-width formula as the local Python classifier. Saving only updates local preferences for a subsequent consented session. It does **not** alter the separate cursor-motion deadzone, activate a camera, implement live themed camera preview, or provide pose/action remapping yet. G19.1 Windows QA target **10 focused / 702 curated offline / 697 desktop smoke**, pending. See [G19.1 QA](C16_G191_DEADZONE_HAND_VISUAL_QA_20261127.md) and [tracker](C16_GESTURE_PROGRESS_TRACKER.md).

**G19.1.2 follow-up (code committed; Windows acceptance pending):** after owner G19.1.1 **698/0 desktop smoke + .NET build PASS** (only old CS0649 warning) and report that customized deadzone works, extend the existing **thumb-on-palm landmark** region with independent **vertical 60–140%** tuning, default 100%, while retaining the horizontal 60–140% setting. The static Night City hand diagram changes cyan width/height independently; Python classification and the camera-only overlay follow the same parameters. Legacy local JSON and 10-arg G15 sessions retain 100% height. Current camera consent and G17.8 startup/F12 unchanged. **New 11 focused / 713 curated / 706 smoke / .NET build and Settings visual targets are not yet owner-verified.** See [G19.1.2 QA](C16_G192_VERTICAL_DEADZONE_QA_20261127.md). This is UI/geometry groundwork, not complete remapping or G18 classifier delivery.

**G19.1.3 range/QA correction (code committed; Windows QA pending):** owner G19.1.2 confirmed 11 + 10 Python focused tests, 706/0 Windows smoke and build PASS, and reported the custom region working. The curated G9 runner **failed** because its self-check still expected 702 instead of the correct 713 after adding 11 tests. G19.1.3 fixes the fixed-count contract and raises *both* landmark deadzone axes from 60–140 to **10–200%** (default 100), maintaining existing gestures and JSON. Two C# checks added; targets 713 curated + 708 smoke + build and camera-OFF visual acceptance. **This is separate from cursor motion deadband and G18/G19 pose-action remapping.** [G19.1.3 QA](C16_G193_EXTENDED_DEADZONE_QA_20261127.md).

**G18.1 initial delivery (code committed, owner Windows PENDING):** Following G19.1.3 10–200 palm dimension support, a separate G18.1 pure read-only classifier provides fixed IDs for new ring_only, shaka, ok, horns, ily, preserved legacy IDs, normalized thumb-index contact/ambiguity and 2-frame/150ms temporal stability with immediate neutral/open-palm. None are wired to G14/G15 real mouse/scroll/voice actions; G18.2 read-only preview remains next. G18.1 adds 16 focused synthetic tests; curated target is **729** and Windows smoke inherited target **708** (not yet owner tested). [G18.1 QA](C16_G181_EXTENDED_POSE_CATALOG_QA_20261127.md).

**New G19.2 separation (code committed; Windows QA PENDING):** owner verified G18.1 **16/16 focused**, full curated **729/729 PASS**, .NET smoke **708/0 PASS**, desktop build success (old CS0649) and Capri Voice F9-ready. The new separate **Gesture Mapping** Night City sidebar page holds legacy G15 action toggles plus a versioned local-only 13-pose/20-action draft editor; **Gesture Control** keeps tuning, deadzone, typed consent, Start/Stop and diagnostics. Legacy G15 toggles are preserved by live snapshot read/merge; draft saved to separate JSON and cannot cause OS input. G19.2 adds 12 C# smoke assertions, target **720/0**; .NET build/UI evidence pending. [G19.2 QA](C16_G192_GESTURE_MAPPING_SEPARATE_UI_QA_20261127.md).

**G19.2.2 owner UI bug and targeted fix:** owner ran G19.2.1 **729/729 Python curated + 720/0 desktop smoke + main .NET build SUCCESS**; screenshot then showed two custom mapping editor ComboBox popups obscured by later scrolling Settings rows / below the Settings window. Branch `feature/c16-g19-2-2-mapping-dropdown-popover-fix` changes only **Pilih pose** and **Aksi untuk pose** to a native top-level Night City `ToolStripDropDown` hosted ListBox with monitor-aware flip/clamp; adds 6 smoke geometry cases (target **726/0**, not yet owner validated). Generic ComboBoxes, G15 consent, F12/Stop, camera and draft-only future actions unchanged. [QA](C16_G1922_MAPPING_DROPDOWN_POPOVER_FIX_QA_20261127.md).

**G19.2.4 active desktop stability blocker:** owner G19.2.3 actually verified **729/729 curated Python**, **726/0 desktop smoke**, main .NET build SUCCESS (old CS0649 warning), Voice F9-ready. During extended Gesture Mapping use, avatar/Settings sometimes disappears while Voice terminal stays running; actual desktop exit reason unknown. Source review found a reproducible code-level failure path: any malformed JSON voice display packet ended the entire C# read loop, which then closed the main AvatarForm in finally. G19.2.4 makes malformed packets per-line recoverable, tracks minimal local lifecycle reasons, reports GUI exit 0 to Python terminal, and limits mapping popup lifetime. **G19.2.4 expected 730 smoke checks / 729 curated and build pending Windows**, plus sustained native UI acceptance and log verification; no G20/G21 action wiring until stability accepted. [G19.2.4 QA](C16_G1924_AVATAR_SETTINGS_LIFECYCLE_QA_20261127.md).

**G19.2.4.2 stability blocker — owner log now proves UI popup lifetime bug:** owner G19.2.4.1 verified Python **729/729**, C# smoke **730/0**, .NET main build SUCCESS and Capri Voice F9-ready; then screenshot + `desktop-errors.log` showed **System.ObjectDisposedException (ToolStripDropDown)** in native `ToolStripManager.ModalMenuFilter` and `CapriMappingPopupChoice.CommitSelected` on ListBox mouse-up. Fix branch `feature/c16-g19-2-4-2-popup-disposal-race-fix` defers popup Close/Dispose after WinForms current message and deduplicates close per popup; +4 smoke cases (target **734/0**, Windows pending). Before G18.2/G20/G21, owner must validate native selector switching, Enter/Escape, scroll, 20+ repeats, Settings close/reopen and 5–10 minute stability. [G19.2.4.2 QA](C16_G19242_MAPPING_POPUP_DISPOSAL_RACE_QA_20261127.md).

**G19.2.5 user-requested draft Trigger/Hold options:** parent G19.2.4.2 owner verified **734/0 desktop smoke**, **729/729 Python**, .NET build success, Voice F9-ready, popup reported stable. New `feature/c16-g19-2-5-trigger-hold-mode-checkboxes` adds two independent checkboxes in Capri Gesture Mapping, per-pose `TriggerEnabled` and `HoldEnabled`. Valid choices Trigger-only, Hold-only, both; neither only if mapping disabled. Separate timing fields enabled by mode; protected release states locked. Schema-v1 local JSON older saves read with Trigger ON/Hold OFF defaults, retaining legacy actions/timing; no G15 runtime or tool permission change. +9 C# smoke cases target **743/0**; native Windows QA pending. [QA](C16_G1925_TRIGGER_HOLD_MODE_QA_20261127.md).

**G19.3a — first real opt-in runtime mapping (Windows QA PENDING):** owner G19.2.5 passed **743/0 desktop smoke**, **729/729 Python**, .NET build and F9 Voice startup, but new mapping did NOT apply because UI remained draft. Branch `feature/c16-g19-3a-mapping-runtime-optin-mouse` now connects **explicit default-OFF runtime opt-in + Save + fresh typed G15 consent/Start** with one immutable process-argument snapshot and `MappedGestureGate` for restricted G14 cursor, left/right click/hold, up/down/universal scroll only. Native keyboard, Mic, middle, forward/backward and `drag` action IDs remain blocked. Per-pose Trigger/Hold, cooldown, caps and nohand/openpalm release use existing input lock/takeover/F12 safeguards; legacy G15 behavior unchanged when disabled. **New 27 Python synthetic tests (curated target 756) + 10 .NET smoke assertions (target 753) and native QA pending**. Before expanding to G20/G21/G23/G24, owner must verify real Shaka/right hold, Stop/F12, click and scroll stationary on disposable window. [G19.3a QA](C16_G193A_RUNTIME_MAPPING_MOUSE_OPTIN_QA_20261127.md).

**G19.3b current mapping usability fix (owner Windows QA PENDING):** owner G19.3a passed 27/27 Python focused, **756/756 Python curated**, **753/0 C# smoke**, .NET build SUCCESS + Voice F9, but native mapping still appeared ignored. Source audit identified competing `SIMPAN MAPPING AKTIF G15`, `SIMPAN DRAFT G19`, and an optional runtime checkbox default OFF. G19.3b removes duplicate/obsolete controls and uses a single **SIMPAN MAPPING** source for next separately consented G15 session, including migration of old stored `RuntimeEnabled=false` flags into active snapshots. No-file fallback G15, invalid file/unsupported action blocks camera; pose=>action live preview improves diagnosis. G19.3b targets **758/0 C# smoke**, **756/756 Python**, Windows/native F12/Stop, click/hold/scroll acceptance PENDING. Do not proceed with keyboard/Mic until confirmed. [G19.3b QA](C16_G193B_SINGLE_ACTIVE_MAPPING_NO_DRAFT_QA_20261127.md).

**G19.3c mapped action rate recovery (Windows QA PENDING):** owner G19.3b passed **758/0 smoke**, **756/756 curated Python**, desktop build and Voice F9, but after prolonged live gesture, only cursor movement remained. Confirmed mapped gate permanently capped at 12 button actions/100 scroll commands per session; real reason missing owner State. G19.3c keeps safety by using bounded **12 button actions/rolling 30s** and **100 wheel commands/rolling 60s**, with rate countdown on camera and neutral rearm. Legacy G15, F12, manual consent, 10-minute session stop, 15-second max Hold, 15-second scroll burst, physical takeover remain. Added 14 fake tests → G9 **770/770 TARGET**, smoke **758/0 TARGET**, Windows/native acceptance pending. No new keyboard/Mic tools until G19 mapped UI and physical safety accepted. [QA](C16_G193C_RECOVERABLE_ACTION_RATE_LIMITS_QA_20261127.md).

**G19.4 follow-up (native Windows QA PENDING):** owner G19.3c showed **14 focused tests: 1 FAIL** (`scroll_hold_cap` vs `up` due unrealistic 30×350ms scroll hold when per-pose MaxHold=3000ms); G9 curated also failed at same test, while .NET **758/0 smoke/build PASS**, Voice F9 ready. Live Trigger rate cap not apparent but cursor felt increasingly jerky, especially preview minimized/closed. Branch `feature/c16-g19-4-session-duration-cursor-pacing` fixes synthetic scroll rearm <3s and adds Capri Gesture Control timer **5/10/15/30/60min or Manual Stop**, preview ON/OFF with safe legacy JSON fallback (10min preview ON), keeps exact per-session typed G15 consent, F12 and 15s Hold, and optimizes OpenCV preview painting to ~14FPS without dropping inference frames. Frame-time-normalized cursor smoothing and numeric FPS/inference/render timing in Capri status enable real A/B diagnosis. **Targets:** +19 Python -> **789/789 curated**, +7 C# smoke -> **765/0**, build/native FPS QA pending. [G19.4 QA](C16_G194_SESSION_DURATION_AND_CURSOR_PACING_QA_20261127.md). Do not broaden input tools before stable native acceptance.

**Revised execution order:** Finish G19.1 visual acceptance → G18 new pose recognizers/ambiguity handling → G19 versioned custom mapping + gesture editor → G20 local Night City consent/preview controls → G21 mouse/scroll dispatcher → **native user-selected mappings acceptance including F12/Stop and no stuck input** → G22/G23/G24/G25. Keep the G17.8 consent-first native import startup baseline; do not regress to the earlier G17.7 timeout sequence.

## 1. Target product behavior

- Capri **Settings → CAPRI AVATAR** now has **two separate sidebar menus**. **Gesture Control** is for camera/session/start/stop, sensitivity, smoothing, scroll tuning and 10–200% independent thumb deadzone. **Gesture Mapping** contains the three existing G15 action toggles (real legacy behavior only after explicit G15 per-session consent), and a separate **draft-only** Night City editor for pose name/action/timing/cooldown/repeat/cursor/enabled. The new draft does NOT execute actions yet (G19.2 code committed, Windows UI acceptance pending).
- Default values and initial action map are migrated **without altering the user's previous G15/G14.4 behavior**. Changing a configuration is a **save-only** action; no camera/OS actions until a separately approved manual session starts.
- The existing Capri Chat/Quick Input `/` palette gets a **local desktop control item** (e.g. `Gesture Control`) with **status / open settings / request start / stop**. It **must not** be inserted as an ordinary `local_read` tool into the server-side `tools.prepare` catalog or be granted by ChatGPT/Groq.
- Selecting **Start Gesture** from `/` **or from Capri Settings** opens a **Night City / Dock-themed local confirmation popup** that summarizes the selected profile, enabled actions, preview-camera visibility, F12 stop, and direct Windows-control risks. Change the old G15 typed consent to exact **`Mulai Gesture`** (case-sensitive, manually entered **every session**), then click **Mulai** or **Batal**. The UI and Python subprocess must be upgraded together to versioned, matching consent validation; this is a **planned replacement**, not working code. Never autofill/save/pregrant consent, start via model/voice, or bypass a second approval layer for new high-impact capabilities.
- When active, show status `OFF / STARTING / CAMERA ON / ACTIVE / STOPPING / FAILED` with **STOP** and **F12** always available. An approved G17 session may enable only explicitly chosen capabilities. Any new action (mic, keyboard, navigation) is OFF in migrated defaults until manually mapped and enabled.

### Camera preview, position and size (new requirement, G19/G20)

**Separate the camera capture pipeline from its visible preview.** An approved gesture session may run **camera detection active** while **preview visibility is OFF**. OFF means **no image window is shown**; it never silently revokes/cuts an already approved camera session. Camera hardware only starts after the current explicit approval. Always show a prominent **CAMERA ON · PREVIEW OFF** status and Stop control while detection continues. If the camera is denied, unavailable, or not approved, both detection and preview remain OFF.

Settings under **CAPRI AVATAR → Gesture Control → Camera Preview**:

| Field | Design/default | Behavior/validation |
| --- | --- | --- |
| **Tampilkan preview kamera** | **ON** for migrated G15/G16 profiles (current preview was visible), switchable OFF | Preview ON/OFF independent from actual camera capture, local only; may hide/show during an authorized running session |
| **Posisi preview** | Initial proposal **kanan atas**; actual previous OpenCV placement is unspecified | Kiri atas / kanan atas / kiri bawah / kanan bawah / posisi kustom by dragging the preview; persist after closing, clamp to current display work area and multi-monitor/DPI changes |
| **Ukuran preview** | Initial proposal **Sedang (480×360)**, optional Kecil 320×240 / Besar 640×480 / resize-custom bounded by monitor | Preserve live camera aspect ratio, scale display only (not inference resolution or gesture/cursor sensitivity), keep Stop/F12 discoverable |
| **Tampilkan status overlay** | ON | Pose label, trigger progress, session status, release hint drawn on the **Night City frame**, not permanently overlaid on unrelated apps; no raw landmarks stored |
| **Preview selalu di depan** | OFF unless explicitly enabled | If enabled, avoid covering Settings/confirmation/Stop; keep docking and z-order compatible with Capri |
| **Reset posisi & ukuran** | Button | Restore safe defaults without resetting gesture mappings or granting permissions |

**Rendering implementation:** Current `satou/control/gesture_runtime_g14.py` always calls `cv2.imshow(WINDOW_TITLE, flipped)`, and checks `cv2.getWindowProperty` to stop when the window closes. This must be refactored before preview OFF works. A hidden preview must **not** call `imshow`, create a HighGUI window, or query a missing window property; camera frames continue through classifier, and **F12, Capri Stop, session cap and cleanup** still work. When a preview is visible, closing its window should **hide preview** (not silently terminate a gesture session); a separately labeled Stop explicitly ends the session. Windows-native `cv2.waitKey`/ESC/Q cancellation should be retained only when the preview has focus; when hidden, use global F12 and Capri Stop independently.

**Night City/Dock appearance contract:** The *visible* camera preview (frame/window, controls, badges, position handle, resize grip), Settings page, `/` palette entry, start confirmation, stop prompt, and any mapping editor must use **Capri Night City/Dock tokens** (matching font, compact spacing, dark shell, cyan/purple accent, themed scrollbar/buttons). Prefer a WinForms-hosted local preview; a bare unthemed OpenCV HighGUI window is a **temporary development fallback** and **not release-accepted**. Any local-only frame transport must be intentionally designed with bounded throughput, frame lifetime, process trust and fail-closed behavior; never send camera frames through the existing text-only stdout voice/gesture bridges, LLM, cloud, stored logs or screenshots. Preview OFF must not incur unnecessary rendering, window flicker, or affect cursor FPS. Permission popup remains open even with preview OFF until owner decision.

**Session/profile distinction:** These are local display preferences; Save changes no camera state. During an already approved gesture session, a UI preview visibility/size/position change may update the **existing** authorized preview without restarting camera/permission or triggering OS input. Start in preview OFF is valid only after explicit consent. Never auto-start gesture because preview was toggled ON. Validate malformed, huge, negative coordinates, DPI, mixed-up monitors, race on Stop and missing window handles.

### Precise timing contract

`trigger_ms`: continuous **stable pose** dwell before a one-shot action or arm.  
`hold_start_ms`: continuous stable pose before activating a hold-type action.  
`max_hold_ms`: absolute safety cap for active synthetic button / drag / mic; pose change, hand loss, stop, errors or F12 release **earlier**.  
`repeat_ms`: only for explicitly repeating actions such as scroll; never repeat one-shot clicks, navigation or shortcuts by default.  
`cooldown_ms`: block rapid reactivation; require **neutral rearm** for high-impact actions.  
`move_cursor`: separate from action semantics; scroll can never move the cursor while scrolling. For mic and keyboard default **OFF**, whereas a cursor-only pose forces movement allowed, and pause/neutral forces OFF. All bounds are validated with safe minimum/maximum and consistent timing; unknown or conflicting fields fail closed, not silently remapped.

Suggested *initial configuration ranges for design/testing* (not yet approved runtime defaults): trigger 150–1500ms, hold-start 150–1500ms, max hold 500–15000ms for mouse presses/drag, 500–10000ms for mic push-to-talk, cooldown 200–2000ms. Keep base G14.4 readiness 150ms, phase stability 100ms, scroll start 160ms, 15s maximum synthetic-button hold, cursor safety bounds, and 10min session cap until separate evidence supports changes.

## 2. Pose registry, classifier and conflict handling

Use fixed canonical IDs, separate from cosmetic emoji/label. Raw five-finger state ordered (thumb, index, middle, ring, pinky) is **not sufficient** for OK/contact and some poses; add geometry-specific classifiers with hand-size-normalized thresholds, left/right mirror tests, hysteresis, and invalid/ambiguous outcome. Do not infer real camera classification success from an emoji.

| Pose ID | Display | Intended physical posture | Initial G16-compatible behavior |
| --- | --- | --- | --- |
| `fist` | ✊ Kepalan | Five folded | Universal scroll up/down/left/right, cursor fixed, scroll default ON |
| `thumb_index` | 👍+👆 Jempol + telunjuk | Thumb and index extended; separate from OK contact | Left sustained hold if previously enabled; previous G15 default OFF means cursor-only |
| `peace` | ✌️ Dua jari | Index + middle extended | Right sustained hold if previously enabled; previous G15 default OFF means cursor-only |
| `open_palm` | 🖐️ Telapak terbuka | Five extended | Pause/freeze/release all holds, not user-remappable into destructive action |
| `index_only` | 👆 Telunjuk | Only index extended | Cursor-only |
| `thumb_only` | 👍 Ibu jari | Thumb extended | Cursor-only |
| `ring_only` | 💍 Jari manis | Only ring finger extended | Unassigned/cursor-only until confidently recognized |
| `shaka` | 🤙 Shaka | Thumb + pinky extended; distinct from ring finger | Unassigned/cursor-only until confidently recognized |
| `ok` | 👌 OK | Thumb and index tips touch/circle, other fingers visibly separated | Unassigned/cursor-only; distinct from thumb+index extended and pinch |
| `horns` | 🤘 Tanduk | Index + pinky extended | Unassigned/cursor-only |
| `ily` | 🤟 Rock + jempol | Thumb + index + pinky extended | Unassigned/cursor-only |
| `neutral_none` | ◌ Diam / tak terdeteksi | No/ambiguous hand, low-confidence landmarks | **Always freeze+release**, no side effects |
| `cursor_only` | ↔️ Cursor saja | Explicit idle/no-action mapping for a clearly recognized pose | Cursor movement only (when allowed), no click/scroll/keyboard/voice |

**Notation:** 🤙 commonly means thumb+pinky (shaka), not ring finger alone. Both are included to avoid ambiguity. Pose selection is a **finite registry**, not user-supplied Python/OS instructions. An unknown pose never falls through to a privileged action.

**Conflict policy:** exactly one active pose; precedence neutral/no hand/F12 > active release/cleanup > pose classification > optional cursor movement > authorized action. Reject duplicate active mappings to distinct high-risk actions by default or require explicit conflict resolution. OK must not accidentally trigger Thumb+Index click when both tips meet. No pose may override the protected `neutral_none` or F12 stop.

## 3. Action registry and defaults

| Action ID | User-facing action | Trigger semantics / limits | Default on migration |
| --- | --- | --- | --- |
| `none` | Kosong / tidak beraksi | No injected OS/voice activity | Available |
| `cursor_move` | Cursor saja | No click/scroll; existing calibrated bounded movement | Default on harmless poses |
| `pause_release` | Diam + lepas tombol | Freeze cursor, release hold safely; reserved neutral | 🖐️ |
| `left_click` | Klik kiri | One-shot click after stable dwell, cooldown and neutral rearm | Unassigned |
| `right_click` | Klik kanan | One-shot click; safe cooldown/rearm | Unassigned |
| `left_hold` | Tahan kiri | Down once after hold-start; Up on pose change/loss/F12/max hold | 👍+👆 mapping exists; **disabled** by default |
| `right_hold` | Tahan kanan | Down once; Up on pose change/loss/F12/max hold | ✌️ mapping exists; **disabled** by default |
| `drag` | Drag kiri | Hold left + bounded cursor move while pose stays active; release on all exits | Unassigned |
| `scroll_universal` | Scroll 4 arah | Wheel/HWheel; cursor **locked** during scroll | ✊ enabled |
| `scroll_up` | Scroll ke atas | Fixed vertical up; bounded repeats with dwell/cooldown | Unassigned |
| `scroll_down` | Scroll ke bawah | Fixed vertical down; bounded repeats with dwell/cooldown | Unassigned |
| `forward` | Forward | One-shot foreground app navigation (explicit XBUTTON/alternative policy); not automatic browser requests | Unassigned |
| `backward` | Backward | One-shot foreground app navigation; cooldown/rearm | Unassigned |
| `middle_click` | Klik tengah | One-shot middle mouse click with press/release; not continuous autoscroll | Unassigned |
| `capri_mic_hold` | On Mic Capri · tahan | Opt-in push-to-talk: starts **existing** managed Mic only while pose stable; stop **only gesture-owned recording** on pose change/loss/F12; no second recorder | Unassigned & disabled |
| `keyboard_slot_1` – `keyboard_slot_5` | 5 tombol/kombo keyboard | Fixed validated chord presets; one-shot with cooldown, no arbitrary command/script/text injection | All five empty & disabled |

**Terminology:** A one-shot left/right click is separate from the previous **sustained hold**. Drag is a separate hold with cursor movement. Vertical one-way scroll direction must be configurable independently from the 4-way fist scroll. Forward/backward behavior must be documented for specific foreground-app support; do not hardcode side-effectful browser URL operations. No actions on the user's screen are performed when just editing/remapping profiles.

## 4. Proposed UI layout

Night City Settings stays compact and scrollable:

```text
CAPRI / GESTURE CONTROL  (ALL UI IN NIGHT CITY / DOCK)
[ OFF • Camera OFF ]   [ STOP / RELEASE ]   [ Profile: Default ▼ ]
[ Camera Preview: ON/OFF ] [ Position: Top-right ▼ ]
[ Size: Small / Medium / Large / Custom ] [ Reset Preview ]

VOICE & CHAT  [ CHAT ] [ ALL CHAT ] [ MIC ]
  Voice status ...            (existing G16)

GESTURE MAP     [ Default ] [ Custom 1 ▼ ] [ Clone ] [ Reset ]
+--------------------------------------------------------------+
| Pose          Action              Trigger  Hold   Cursor  ON |
| ✊ Kepalan    Scroll Universal     160 ms   —      No      ✓ |
| 👍+👆 T+I     Hold Kiri            490 ms   15 s   Yes     ☐ |
| ✌️ Dua Jari   Hold Kanan           490 ms   15 s   Yes     ☐ |
| 🖐️ Telapak   Diam + Release       —        —      No      ✓ |
| 👌 OK        Kosong                —        —      Yes     ☐ |
| 🤙 Shaka     Kosong                —        —      Yes     ☐ |
| ...          ...                   ...      ...    ...     ...|
+--------------------------------------------------------------+
[ 5 KEYBOARD SLOTS ]
| Shortcut 1   kosong  [pilih kombinasi, daftar aman]    OFF |
| Shortcut 2   kosong  [pilih kombinasi, daftar aman]    OFF |
| Shortcut 3   kosong  [pilih kombinasi, daftar aman]    OFF |
| Shortcut 4   kosong  [pilih kombinasi, daftar aman]    OFF |
| Shortcut 5   kosong  [pilih kombinasi, daftar aman]    OFF |
[ Save Profile ] [ Try Preview (no OS input) ] [ Start Gesture ]

Slash palette → Gesture Control
              → [ Open Settings ] [ View Status ]
              → [ Start ] → local popup:
                [Night City: profile, capabilities, preview state, F12]
                [type exactly: Mulai Gesture] [Mulai / Batal]
              → [ Stop / Release ]   (if running)
```

Provide inline feedback on impossible combinations: e.g. scroll plus move cursor, neutral assigned to click, mic hold without managed Capri + `voice.ready`, hold duration less than trigger threshold, shortcuts with disallowed keys. The initial settings form must not hide/duplicate the existing G16 Voice & Chat panel.

## 5. Milestones and acceptance criteria

| Milestone | Priority | Work / proposed branch theme | Exit gate (measurable) |
| --- | --- | --- | --- |
| **G17 — Reliability & evidence** | P0 | Audit G14.4 `cursor_move_failed` and `manual_pointer_takeover`; inspect `SetCursorPos` return+readback, 6px takeover heuristic, physical input vs camera jitter, native FPS/frame intervals, fractional pointer accumulation, scroll wheel delivery and 150ms trigger. Add non-private reason-coded metrics & synthetic tests. | Offline regression green; separate owner-approved Windows cursor slow-motion and scroll tests with no stuck buttons; do not claim resolved without observed native evidence |
| **G18 — Pose recognition catalog** | P0 | Fixed pose IDs + new ring_only/shaka/ok/horns/ily, robust geometry, confidence/hysteresis, mock hand rotations and mirror. `neutral_none` hard-protected. | Deterministic fake landmarks for each pose + ambiguous transition; no false click on OK vs thumb_index; no OS input in this stage |
| **G19 — Profile schema, preview settings & custom Night City UI** | P1 | Versioned local profile, G15 migration, mapped trigger/hold/cooldown/cursor flags and five keyboard slots; add preview ON/OFF, corner/custom position, size/aspect-ratio, overlay, reset and first-pass local preview lifecycle. All Settings/preview widgets Night City/Dock. | Existing G16 defaults preserved; profile + preview round-trip; invalid values rejected; preview OFF does not open a window, camera remains OFF until consent; **Save** never opens camera; UI theme verified |
| **G20 — Capri slash, Night City popup & preview lifecycle** | P1 | Add local UI-only `Gesture Control` in Capri `/` palette; matching Night City/Dock modal in Settings and slash; versioned manual **`Mulai Gesture`** consent in GUI and Python; user-selectable hidden/visible themed preview during active session, move/resize/clamp and close-to-hide. | Popup cancel/wrong/missing text leaves camera OFF; typed phrase checked by both processes, never stored; preview OFF keeps approved recognition alive and independently stoppable; no window flicker, escape hatch F12/Stop; slash/LLM cannot auto-control OS |
| **G21 — Mouse+scroll action dispatcher** | P1 | Pluggable bounded `left/right click`, `hold`, `drag`, universal/vertical scroll, middle click; keep cursor-choice policy and uniform release/failsafe. | Fake cursor verifies exactly one click per arm, no repeated drag Down, release on every exit, scroll holds cursor fixed, no action when unarmed |
| **G22 — Navigation forward/backward** | P2 | Scoped foreground navigation, explicit XBUTTON/mapped fallback semantics with rate limit; no arbitrary URL/service call. | Fake Win32 events and harmless test-app acceptance; never navigate when window/context unknown or input lock unavailable |
| **G23 — Capri voice push-to-talk by pose** | P1 after G20–21 | Gesture worker sends minimal trusted pose-enter/exit events to WinForms via bounded session-scoped local IPC; WinForms queues **existing** VoiceEngine `voice.control` only after explicit per-session Mic mapping approval and `voice.ready`. Transition off ends/cancels gesture-owned capture safely. | Test mic manual F9 ownership vs gesture ownership, fast pose jitter, cancellation, character switch, `voice.ready` loss, transcription confirmation and no duplicate recorder. Real webcam+mic concurrent QA opt-in |
| **G24 — Five restricted keyboard shortcuts** | P2, separately permissioned | Five independent preset slots, e.g. `Ctrl+C`, `Ctrl+V`, `Ctrl+Z`; allowlisted modifiers+keys only, reject protected/system/security chords, OS shortcuts that can destroy data and unapproved arbitrary strings. One-shot, cooldown, foreground/focus checks, anti-replay, KeyUp on all exits. | No key injection in password/sensitive fields when detectable; forbidden chord rejection; zero stuck modifiers after F12/crash; manual approval for shortcut capability |
| **G25 — Integrated QA, Night City visual acceptance & checkpoint** | P0 release gate | End-to-end Capri launcher: voice/chat/mic, custom mapping, slash/modal, themed preview ON/OFF/position/size, mouse/scroll/navigation, optional Mic PTT and five shortcut slots. | Owner native Windows measured tests including preview hidden during active recognition, monitor/DPI placement and theme consistency; no camera auto-start/tool bypass or stuck input; checkpoint branch, acceptance evidence and resume guide |

**Execution rule:** one milestone per small, reviewable feature branch from the last owner-accepted parent. Failures do not silently suppress F12, input takeover, per-session caps, confirmed-readback or cloud privacy guard. If G17 physical reliability remains unstable, gate **all physical new actions** behind mock-only until baseline is fixed.

## 6. Specific technical constraints / probable pitfalls

### Preview renderer limitations and stop semantics

The current experimental OpenCV HighGUI window is an unmanaged, not-Night-City preview. **Do not claim all UI is themed until the renderer has been replaced or hosted in the Capri Night City/Dock shell.** Camera ON + Preview OFF must remain visibly signaled by the dock indicator. Closing the themed preview is hide-only; `STOP/RELEASE` or `F12` is the authoritative stop. A process failure still releases all synthetic inputs and camera in `finally`. Preview positioning never writes camera images, reads unrelated windows or changes per-gesture input permission.

### Consent migration from G15 to G20

The **current running code** expects `IZINKAN KONTROL GESTUR DESKTOP G15` and should continue to do so until G20 implementation/tests are accepted. The **future text input** in **both Settings and slash popup** should show **`Mulai Gesture`**, with user typing exactly that phrase before clicking **Mulai**. Change the GUI `CapriGestureProcess.Consent`, subprocess stdin handshake, Python runtime verification, UI help, tests and documentation together in one atomic milestone. Version the consent protocol so mismatched GUI/runtime versions **refuse to launch** rather than bypass or accept stale permissions. Never treat ordinary chat `Mulai Gesture` text, spoken words, clipboard content, stored profiles or an AI-generated phrase as consent.

### Existing slash palette is **read-only tools only**

`ChatPanel.OpenToolMenu()` currently builds entries from `AvatarToolMenu.ReadCatalog()`, which checks `permission_tier == "local_read"`. The `/` palette entry must be a **local WinForms navigation/action item**, not a write/control tool masquerading as `local_read`; the existing `tools.prepare` / `tools.decision` flow is unrelated. The AI model's text and voice must never auto-click, auto-fill, or grant popup consent.

### Existing physical backend has **no keyboard API**

`satou/control/gesture_windows_input_g14.py` explicitly handles bounded mouse events and scroll **only**, not keyboard. G24 needs a separately permissioned keyboard adapter and OS input lock extension with auditable fake tests. Do not route keystrokes through untrusted raw JSON or shell. Five slots are **fixed capacity**, not arbitrary injection from the LLM.

### Pointer error / takeover must remain honest

`satou/control/gesture_three_modes_g14.py` currently sets `TAKEOVER_PX = 6`, uses bounded movement, subpixel accumulator and scroll cadence. `gesture_runtime_g14.py` verifies initial centering and strict cursor readback; `manual_pointer_takeover` can originate from pointer mismatch, but the previous log does **not** prove which trigger occurred. Gather reason-coded, non-sensitive counters before tuning thresholds, and distinguish Win32 input failure from actual human takeover. Never merely increase tolerance to make failing sessions appear green.

### Gesture Mic hold ownership

VoiceEngine remains the **single recorder**. Gesture `capri_mic_hold` should be accepted only for locally approved Capri while managed `voice.ready` is true and mic is idle; an explicit gesture-owned token is required. On pose change, release the gesture-owned mic immediately, with a bounded minimum voiced interval and existing Whisper/F8 confirmation. **Do not cancel a manual F9-owned recording** just because a gesture changes, and do not start a second mic when one is already active. Handle early hand loss, UI close, character switch, F12, stale IPC and voice bridge disconnect fail closed.

### Cloud / privacy / secrets

Do not transmit MediaPipe landmarks, camera frames, desktop coordinates, raw keyboard events, selected files, private memory or mic audio through Groq. Companion cloud remains synthetic-only text, Assistant local Qwen remains tools-authorized through separate explicit approval. Store only validated local settings; no plaintext raw recorded sensitive input in logs. No camera auto-start on launcher or settings open.

## 7. Documentation and progress handoff for EVERY milestone

The [C16 Gesture Progress Tracker](C16_GESTURE_PROGRESS_TRACKER.md) is the **living handoff**. For each G17/G18/... update, including small accepted increments, commit an update **on the same feature branch** with (1) parent and current branch, (2) changed source files and actions, (3) automated tests with **observed** counts vs targets, (4) native owner acceptance or explicit pending/failure reason, (5) screenshots only when intentionally shared and sanitized, (6) open blockers/regressions, (7) permissions/privacy invariants, (8) next exact Windows command and Git branch, and (9) relevant checkpoint/commit SHA. Update `docs/PROJECT_STATUS.md`, milestone QA document, and README when launch/UI changes. Do not promote `implemented` to `owner-accepted` without native evidence, and do not overwrite historical owner logs.

Acceptance levels: **PLANNED** → **IMPLEMENTED (unverified)** → **OFFLINE PASS** → **WINDOWS BUILD/SMOKE PASS** → **NATIVE OWNER ACCEPTED**; **BLOCKED** for a failed gate. Mark each stage independently, keep known failed cases on the tracker, and create an explicit `checkpoint/...` ref when a native milestone is accepted. Never reset/clean the working tree to move between milestones.

---

## 8. Immediate next work

1. Carry out **G17 native pointer+scroll reliability** audit first (source-level fault separation, mock reproduction, owner-approved real tests after offline QA).
2. Preserve G16 owner evidence here and create recovery checkpoint before new runtime input changes.
3. In parallel, design **G18 fixed gesture classifier** and **G19 JSON UI schema** as **pure offline** modules; don't wire destructive effects until G17 passes.
4. Implement **G20 slash popup** without a direct control or consent shortcut; add live actions only in G21 onwards.

## 9. Operator commands / source links

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g17-gesture-custom-actions-roadmap
# if existing local branch: git switch feature/c16-g17-gesture-custom-actions-roadmap

python -m unittest discover -s tests -p "test_c16_g16_unified_voice_gesture_source_contract.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
```

This planning branch changes **documentation only**: the new custom gesture controls, slash popup and keyboard injection are **NOT live yet**. Read `docs/C16_G16_CAPRI_UNIFIED_VOICE_CHAT_GESTURE_QA.md`, `docs/C16_G144_SUBPIXEL_SCROLL_CENTER_QA.md`, `docs/C16_G15_CAPRI_GESTURE_INTEGRATION_QA.md`, and `docs/PROJECT_STATUS.md` before changing code.
