## G25 — Windows QA AND native manual acceptance PASS (2026-11-28 WIB)

**LATEST VERIFIED OWNER EVIDENCE:** On `feature/c16-g25-final-qa-stable-checkpoint` at commit `2a4986b653ae3f6cef9345154929cf5dbe5d7f7a`, Windows checkpoint evidence `benchmarks/g25-checkpoints/20261128T093558Z-8a97a76884` has **15/15 automated stages PASS**: G25 contract **15/15**, 10 focused suites, Python syntax, G9 **1587/1587**, .NET build, avatar smoke **989 checks / failures=0**. Owner separately reported **all M01–M12 real-device manual cases PASS**, including consent/F12, Hold-first cursor, Auto Rearm, Rate/Cooldown, handoff, preview, Mic/slots, persistence, soak and recovery. **G25 QA ACCEPTED; release decision PENDING.** Do not merge/tag or call the branch formally released without explicit owner release authorization.

Historical entries below describe the *earlier* failed contract fixture and pre-retest pending status; they are superseded by this dated acceptance for this tested commit. Offline `summary.json` remains immutable at `PASS_PENDING_MANUAL` by design (manual validation occurred later and is separately attested). Preserve private/untracked evidence.

---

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

## C16-G24.5a1 — Hover hitbox initialization repair (2026-11-28 WIB)

**Newest branch:** `feature/c16-g24-5a1-hover-hitbox-init-fix`. [Exact owner failure and safe fix](C16-G24-5a1-hover-hitbox-failure-repair.md). Owner's G24.5a Windows log: theme 49/49, preview 43/43, keyboard 36/36 PASS, but new hover suite **26/29 PASS, 3 FAIL** (`test_minimize_dispatch_only_after_mouseup`, `test_maximize_dispatch_only_owned`, `test_close_only_requests_normal_owner_loop_stop`). Script stopped immediately: new G9 1443, .NET build and 953 smoke not run.

**Source-based root cause confirmed:** `PreviewHoverChrome.draw` short-circuited `pointer_over is not True or not self.update_dimensions(frame)`, leaving `width=height=0` on first nonhover frame. Subsequent real mouse callback could not hit-test Minimize/Maximize/Close. Corrected by updating image dimensions BEFORE hover-only early return. Test `test_no_hover_does_not_paint` now asserts geometry is primed and later close hits while zero pixels drawn before hover. No action assertions skipped, original failing tests remain. No changes to gate, input injection, Mic, camera consent, F12 or parent HWND safety.

**Fix committed, post-fix Windows QA pending.** Run `python -m unittest discover -s tests -p "test_c16_g245a_preview_hover_controls.py" -v` then `powershell -ExecutionPolicy Bypass -File .\scripts\g24_5a_windows_acceptance.ps1` on G24.5a1. Targets **29/29**, G9 **1443/1443**, build SUCCESS, smoke **953/953**; physical hover control and rate-text testing afterward. Preserve untracked/backup files; G25 blocked until owner acceptance.

---

## C16-G24.5a — Native preview hover controls + cursor hint visual test (2026-11-28 WIB)

**Working branch:** `feature/c16-g24-5a-rate-hint-hover-preview-controls`, from Windows-verified G24.5. [Full design, diagnosis and retest checklist](C16-G24-5a-rate-hint-hover-preview.md).

**ACTUAL OWNER G24.5 WINDOWS RESULTS:** theme **49/49 PASS**, preview **43/43 PASS**, keyboard **36/36 PASS**, G9 **1414/1414 PASS**, .NET build SUCCESS (legacy CS0649), smoke **952/952 PASS**. Native camera Night City/Dock screenshot confirms theme; cursor label **not seen**, but screenshots show `Gate=rearm`, `Map=off`, `HANDOFF physical_displacement` and the selected `Rate C30/5s D6/30s S100/60s`. Selected quotas are **not** actual denial. The real `MappedGestureGate` is the source; only `mapped_*_rate_limit` leads to verified `TRUE_RATE_DENIAL` and cursor toast. Do not mislabel dwell/rearm/physical handoff as rate limit.

**G24.5a COMMITTED / Windows NEW QA PENDING:** Added no-camera Settings button **TEST TEXT DI KURSOR · VISUAL SAJA** for current custom text/font/location without consuming an action quota. Camera preview ON now removes native Windows titlebar **only on verified OWN Python HWND** after installing a HighGUI mouse callback; hover draws 3 small custom buttons (min/max-restore/close). Close uses normal owner-loop stop and release; native styling failure retains original titlebar. Header drag remains nonblocking; HIDE/OFF stay camera-only/no painting. No rate-budget, gesture mapper, Mic or keyboard injection changes.

**NEW TARGETS, NOT YET PASS:** hover suite **29/29**, G9 **1443/1443**, build SUCCESS, avatar smoke **953/953**; then physical hover/maximize/minimize/close/F12 and preview ON/HIDE/OFF/overlay true denial tests. Run `powershell -ExecutionPolicy Bypass -File .\scripts\g24_5a_windows_acceptance.ps1`; keep untracked files and no auto-merge. G25 Final QA/Stable Checkpoint after owner acceptance.

---

## C16-G24.5 — Night City Dock preview and cursor rate-limit text (2026-11-28)

**New branch:** `feature/c16-g24-5-dock-theme-cursor-feedback` (base `feature/c16-g24-4a-mapping-runtime-fixture-fix`). [Source, contract, manual QA](C16-G24-5-dock-cursor-feedback.md).

**Owner G24.4a actual PASS** in log 20261128-053948: G19.3 **27/27**, preview themes **46/46**, G24.3 **43/43**, G24.2 **36/36**, voice **9/9**, G9 **1411/1411**, .NET build successful with existing CS0649, desktop smoke **940/0**. Native overlay and new G24.5 theme were not in that log.

**New implementation:** third `night_city_dock` preview theme for camera ON (magenta/cyan Dock HUD); custom near-cursor text (default `Cooldown`, editable, ON/OFF), four bounded font themes and AUTO/top/bottom/left/right with fallback. Renderer remains local and does not affect HIDE/OFF gesture input. The Capri-owned click-through HUD only reacts to verified **TRUE_RATE_DENIAL**, not generic `mapped_cooldown` or simply full quota. It follows cursor read-only, times out, and closes on Stop/F12. Saved old settings remain valid and migrate in memory without losing Mic/mapping preferences.

**After-code owner QA PENDING:** new themes **49/49**, full curated **1414/1414**, build, desktop smoke **952/952**, real Night City Dock/overlay/edge/focus/ON-OFF/camera HIDE-OFF, G24 keyboard/mic and F12 checks. Exact command `powershell -ExecutionPolicy Bypass -File .\scripts\g24_5_windows_acceptance.ps1` on new branch. No stable checkpoint or main merge. G25 QA/Checkpoint remains final next milestone.

---

## C16-G24.4a — Mapping runtime synthetic fixture / Windows failure follow-up (2026-11-28)

**Branch:** `feature/c16-g24-4a-mapping-runtime-fixture-fix`, based on `feature/c16-g24-4-preview-night-city-modern-black`. [QA failure diagnosis and retest commands](C16-G24-4a-g193-mapping-runtime-regression-fix.md).

**Owner evidence:** The 20261128-053222 log shows themes **46/46 OK**, G24.3 **43/43 OK**, keyboard **36/36 OK**, voice bridge **9/9 OK**; G9 stops at G19.3 `test_approved_fake_g14_runtime_actually_selects_mapping_gate`: observed **27**, failure **1**, errors **0**. Thus full curated **1411/1411 not proven**; `dotnet build` and **940 smoke** not reached.

**Repair:** Targeted G19.3 synthetic test-only renderer stub, preserving mapped gate construction, shown preview loop, camera release and renderer-call assertions. New HUD rendering is verified by G24.4's own 46 tests, not this legacy fake. No production runtime/permissions/keyboard/mic/preview source modified. **Post-fix Windows acceptance pending; no stable checkpoint; do not auto-merge.**

**Next owner command:** `python -m unittest discover -s tests -p "test_c16_g193_mapping_runtime_optin.py" -v` then `powershell -ExecutionPolicy Bypass -File .\scripts\g24_4_windows_acceptance.ps1`. If all automated green, complete G24.4 native ON/HIDE/OFF Night City/Modern Black/Capri/gesture tests, then G25 Final QA & Stable Checkpoint only.

---

## C16-G24.4 — FINAL FEATURE MILESTONE: Night City and Modern Black Preview (2026-11-28)

**Branch:** `feature/c16-g24-4-preview-night-city-modern-black` from G24.3. [G24.4 source/QA/Windows checklist](C16-G24-4-preview-night-city-modern-black.md). User reports G24.3 preview/gesture satisfactory; new G24.4 themes are implemented but OWNER WINDOWS ACCEPTANCE **PENDING**. Added actual color-distinct camera HUDs, 2-theme settings selector, allowlisted G20 child args, legacy preference migration, best-effort owned-window DWM dark chrome, preserved camera/gesture inference for HIDE/OFF, and retained G24.2 keyboard/G23 Mic.

**Synthetic regression targets (not observed PASS):** new G24.4 46; G24.3 43; G24.2 36; G9 1411; VoiceBridge 9; .NET desktop build SUCCESS; avatar smoke 940. Read `scripts/g24_4_windows_acceptance.ps1`. Document native observations before marking owner-accepted; no checkpoint branch yet.

**Approved roadmap closure:** **G24.4 Preview Themes → G25 Final QA & Stable Gesture Checkpoint → resume non-gesture Capri/Satou features.** User confirms G23 Hold-to-Talk Hold/Release and hand-loss end are already sufficient, so no expanded Mic milestone; G23.4c universal pointer issue closed without root-cause claim. Historic G17–G25 entries below retained as evidence, not newly required features.

---

## C16-G23.1 — Mic owner-scoped protocol + bounded replay ledger (2026-11-27 WIB; WINDOWS QA PENDING)

**Active feature branch:** `feature/c16-g23-1-owner-scoped-mic-protocol` from **owner-verified G23.0** `checkpoint/c16-g23-0-owner-windows-verified-20261127`. [G23.1 PRE-CODE BACKUP](C16_G231_PRECODE_OWNER_PROTOCOL_BACKUP_20261127.md) was committed first; [complete G23.1 QA and architecture](C16_G231_MIC_OWNER_PROTOCOL_QA_20261127.md).

**Owner actual Windows G23.0 acceptance (log 20261127-131418):** corrected G22.4 focused **25/25 PASS**, G9 curated **1025/1025 PASS** (camera OFF, cursor_moves 0, cloud OFF), .NET main build **SUCCESS** (existing CS0649), desktop smoke **882/0 PASS**, Capri Full successfully completed **real manual F9 microphone → Whisper “Hello.” → response → Supertonic playback**, returned to F9 ready. No native gesture-to-Mic accepted or enabled. [Permanent owner checkpoint](C16_G230_OWNER_WINDOWS_ACCEPTANCE_CHECKPOINT_20261127.md).

**G23.1 source now committed, WINDOWS TESTS PENDING:** Adds pure Python `satou/voice/gesture_mic_protocol_g231.py` strict 512-byte versioned local start/submit/cancel request grammar, one pending/one active owner lease, explicit independent human Gesture+Mic consent, exact recognized Hold 300ms, VoiceEngine ACK within 2s, 500ms min submit/20s max capture intention, owner-token/session ID/replay check (bounded max128 IDs) and pure no-input revoke. Matching pure C# `CapriGestureMicWirePolicy.cs` strict parser + smoke. **It is deliberately NOT wired to VisualVoiceFeed or VoiceEngine's audio actions**; legacy GUI Mic toggle/F9 untouched. **`capri_mic_hold` remains BLOCKED for runtime in both languages**. No camera/Mic/cloud/AI/tool/keyboard start introduced. The next G23.2 must build a separately consented VoiceEngine owner-authoritative start/submit/cancel event bridge, not generic toggle.

**New QA targets (NOT PASS until owner Windows):** focused G23.1 Python **25/25**, curated G9 **1050/1050** (G23.0 verified 1025+25), .NET build SUCCESS, desktop smoke **892 checks/0 failures** (882+10), manual Capri F9 voice unchanged. No live Hold-to-Talk in G23.1. Keep F12/STOP and owner manual F9 as authoritative.

---

## C16-G23.0 — Capri gesture Mic ownership preflight (2026-11-27 WIB; WINDOWS QA PENDING)

**Historical G23.0 implementation branch (owner Windows now verified; see new G23.1 section above):** `feature/c16-g23-0-mic-ownership-preflight`. Immutable [G23.0 pre-source backup](C16_G230_PRECODE_MIC_OWNERSHIP_BASELINE_20261127.md) committed `a0f803be9d037036b5e7172abfeca5a80e1e79d7` before any G23 code. Full [G23.0 QA and ownership architecture](C16_G230_MIC_OWNERSHIP_PREFLIGHT_QA_20261127.md).

**Actual owner Windows G22.4 results (log 20261127-130405):** main .NET build **SUCCESS** (existing CS0649), desktop smoke **867/0 PASS**, Capri F9 ready, **but G22.4 Python focused FAILED import** (`BUTTON_WINDOW_MS` imported from wrong module), curated G9 **FAILED** (G224 import, observed=1 expected=25), not 1025/1025. Test-only hotfix `486dc2e0` removed bad unused imports and TestCase re-discovery, Windows **retest PENDING**. [Exact owner receipt](C16_G224_OWNER_WINDOWS_QA_20261127.md). Subjective owner "sepertinya sudah aman" is NOT automatic all-PASS.

**G23.0 implemented ONLY as pure offline preflight:** Adds `CapriGestureMicOwnershipPolicy.cs` side-effect-free C# class gating future Mic gesture start on distinct live session/request IDs, **independent human Mic permission** besides gesture session consent, stable Hold-only pose >=300ms, managed Capri `voice.ready` and authoritative phase idle, zero pending GUI/gesture Mic/Studio/character switch. Future accepted VoiceEngine ACK with separate owner token required before any gesture release may intend `SubmitOwnerOnly` after >=500ms or `CancelOwnerOnly` (short/F12); stale/replaced owner/session, disconnected bridge, manual F9/other phases produce `None`. This does **NOT** implement IPC, enable microphone or alter Python VoiceEngine; `capri_mic_hold` remains explicitly **disabled at runtime** in C# and Python. 15 fake C# smoke checks and project link added. No newly active gesture, camera, sound, keyboard or cloud effects.

**G23.0 OWNER QA PENDING:** Python corrected G22.4 focused **25/25 target**, curated G9 **1025/1025 target**; main desktop .NET build SUCCESS target, desktop smoke **882 checks/0 failures target** (old 867+15); Capri Voice F9/manual Mic unchanged. Only after owner Windows + real F12/hold/mic ownership gate will G23.1 implement dual consent and single-recorder event IPC. Do not start native gesture Mic from G23.0.

---

## C16-G22.4 — Rate limit reason audit + fully adjustable Drag/Scroll windows (2026-11-27 WIB)

**Current implementation branch:** `feature/c16-g22-4-live-rate-reason-and-window-controls` · [pre-source backup](C16_G224_PREUPDATE_RATE_DIAGNOSTICS_BACKUP_20261127.md) committed first `5ee959dbc09d089805494b64393bbc0f3297ffb5` · [complete G22.4 root cause, code and native QA](C16_G224_RATE_DENIAL_DIAGNOSTICS_QA_20261127.md).

**Verified owner G22.3 Windows baseline:** focused **25/25 PASS**, curated G9 **1000/1000 PASS** (camera OFF, cursor_moves=0, cloud OFF), .NET desktop build SUCCESS (historical CS0649), desktop smoke **850/0 PASS**, Capri Voice F9 ready. `Pasted text(20261127-124443).txt` contained no native actual-gesture rate reason. User reports continued limit messages even after selecting index finger and moving slowly; selecting index as neutral REARMS but does NOT reset any real rate budget.

**G22.4 source committed, Windows QA PENDING:** Audit identified **premature mapped scroll quota check** before repeat cadence / actual 4-way wheel movement and ambiguous preview rate wording. Fix checks per-direction scroll limit only when a new wheel is due, and 4-way scroll through the existing displacement-sensitive helper. Preview displays actual decision state (TRUE `BLOCKED CLICK/NAV/DRAG/SCROLL` only when a new injection was denied, distinct `QUOTA FULL`, `REARM NEEDED (NOT RATE)`, `COOLDOWN ... (NOT RATE)`, `WAIT POSE/STABILITY`). Capri approved session displays validated `Rate Cn/ns Dn/ns Sn/ns` even with preview hidden, last actual denial for 4s; Python emits only bounded numeric/enum messages, C# rejects unrecognized stdout and never surfaces private frames/window/coordinates. Keep existing Click/Nav 6/12/20/30 per 5/10/15/30s, Drag 2/4/6 and Scroll 50/100/150 count selectors, **NEW: Drag 10/20/30s and Scroll 15/30/60s period selectors** (default 30s/60s). Session-frozen 21-field tuning/23-field mapped CLI supports legacy input lengths, old JSON migrates only in memory.

**Targets NOT YET OWNER-VERIFIED:** G22.4 focused **25/25**, curated G9 **1025/1025**, desktop smoke **867/0** (850+17), desktop .NET build SUCCESS, Capri Full F9 Voice, real live Scroll stationary-when-full and full quota action, finger neutral, immediate UP on F12/STOP. No OFF/unlimited, no altered STOP/release or 150ms rearm; G23 remains blocked until native QA. Do not claim actual user symptom fully resolved absent new native status evidence.

---

> **G22.3 new implementation:** See [G22.3 QA and handoff](C16_G223_SELECTABLE_NEUTRAL_REARM_QA_20261127.md), pre-code backup [G22.3 baseline](C16_G223_PREUPDATE_NEUTRAL_REARM_BACKUP_20261127.md). Owner G22.2 regression 975/975 PASS; G22.3 targets new focused 25/25, G9 curated 1000/1000, smoke 850/0 and native index-only + Open Palm acceptance. **Not tested on Windows yet.** Selected finger neutral requires that pose enabled Cursor Move, retains Open Palm ALWAYS. This does not change true rolling rate quotas.\n\n## Owner Windows result and synthetic test correction — 2026-11-27

Owner log `Pasted text(20261127-121600).txt`: G22.2 focused **19/19 PASS**, .NET desktop build **SUCCESS**, desktop smoke **842/0 PASS**, Capri Full F9 Voice ready. Curated G9 **FAILED** at G22.1 `test_nav_route_rejects_nonbool_flags_and_unknown_action` (41 discovered, 1 failure); **975/975 NOT achieved yet**. Root cause source-confirmed: the test mistakenly included the valid Python boolean `True` among malformed Trigger flags while `navigation_route("forward", trigger=True, hold=False, move_cursor=False)` must be permitted. The production dispatch's strict `type(trigger) is bool` is correct.

**Focused test-only fix** commit `7f0af2e33d459e0c46e437f1e31ddea71172b35f`: keep explicitly asserting that valid `True` routes to `navigate_forward`, test only malformed `1, 0, None, 1.0, "true", "__import__", "forward.exe"` for denial. No production input, UI, rate-limit or camera code was modified by this test fix. **Retest pending:** after `git fetch origin`, `git switch feature/c16-g22-2-responsive-gesture-rate-clarity`, `git pull --ff-only`, run G22.1 focused and curated G9 again; do not label G9 PASS before updated Windows log. Existing branch already present locally (earlier `git switch --track` showed 'branch already exists'), so do not use `--track` again.


---

# C16 — Capri Gesture Progress Tracker / Resume Handoff

**Dibuat:** 2026-11-27 (Asia/Jakarta)  
**Branch perencanaan:** `feature/c16-g17-gesture-custom-actions-roadmap`  
**Branch implementasi aktif:** `feature/c16-g23-0-mic-ownership-preflight` (pure Mic owner-token contract OFF; parent G22.4 Python import hotfix, owner retest PENDING)





> **G22.2 OWNER REQUEST — RATE LIMIT BISA DI SETTING:** branch `feature/c16-g22-2-responsive-gesture-rate-clarity` from G22.1. Before-code backup commit `94901410773051e6a42271931cbb54d1c1969c2c` [backup](C16_G222_PREUPDATE_RATE_LIMIT_BACKUP_20261127.md), [G22.2 implementation / QA](C16_G222_CONFIGURABLE_RATE_LIMITS_QA_20261127.md). Fix **false action-rate warning**: one-shot pose after success no longer rechecks budget every video frame; actual capacity checked just before new OS Trigger/Hold injection. Live status differentiates READY / DONE / requires Open Palm 150ms / actual RATE wait Ns. Capri Gesture Control now saves **Click+Nav 6/12/20/30 actions per rolling 5/10(default)/15/30s (default count 12)**, **Drag 2/4(default)/6 starts per 30s**, **Scroll 50/100(default)/150 steps per 60s**. No unlimited/Off, all limits are bounded. Existing JSON missing fields migrates in memory; new 18-field typed local CLI with optional 20-field mapping suffix, legacy CLI preserved. F12/STOP, explicit G20.2 Mulai permission, active lease, physical takeover and button UP never disabled. **G22.2 owner Windows QA PASS**: focused 19/19, curated G9 **975/975**, desktop smoke **842/0**, .NET build SUCCESS target, plus native mapped gesture Back/Forward, click, drag/scroll rate choices and release tests. G22.1 standalone 41/41, 956/956, 834/0 also **not yet owner verified**. G21.5 owner verified 18/18, 915/915, 824/0 stays baseline. Do not start G23 until G22.1+G22.2 verified.


> **G21.5 OWNER WINDOWS CHECKPOINT (2026-11-27 log 112725):** focused **18/18 PASS**, curated G9 **915/915 PASS** (camera OFF, cursor_moves 0, cloud OFF), .NET desktop build SUCCESS (historical CS0649), smoke **824/0 PASS**, Capri Voice F9 ready. Owner "sepertinya sudah aman" and requests G22. Automated+startup verified; detailed native F12/Hold edge-case matrix not separately evidenced. [Permanent G21.5 acceptance checkpoint](C16_G215_OWNER_WINDOWS_ACCEPTANCE_CHECKPOINT_20261127.md).

> **G22.1 NEW IMPLEMENTATION BRANCH:** `feature/c16-g22-1-bounded-foreground-navigation`. [Pre-source backup](C16_G221_PREUPDATE_BASELINE_BACKUP_20261127.md) committed `5463b92e2102c30eb0372a92c107d442ade4a4ea` before code edits. G22.1 implements strictly **Trigger-only Forward / Backward** mouse XBUTTON1/XBUTTON2, never Hold, MoveCursor, keyboard, URL, Mic or cloud. User-selected pose is OFF by default; only next separately approved Mulai session authorizes native input. Pure foreground-window policy checks exact Chrome/Edge/Firefox/File Explorer executable+class and cursor under same foreground root HWND; unknown/unrecognized target disarms, no injected action and no auto-press on later focus switch. F12/STOP, physical takeover including XBUTTON, 150ms Open Palm rearm, 20ms min trigger/cooldown, 12 button/navigation events / rolling 30s and XBUTTON failed DOWN+UP `UP-only` recovery remain enforced. G21.5 17 pose IDs, saved mapping, selected cursor landmark intact. **G22.1 Windows QA PENDING**: synthetic focused **41/41 target**, curated G9 **956/956 target**, .NET smoke **834/0 target**, desktop build SUCCESS target and live browser/Explorer navigation/F12/rearm pending. [G22.1 QA/handoff](C16_G221_BOUNDED_FOREGROUND_NAVIGATION_QA_20261127.md). G23/Mic hold and G24/keyboard remain future separate permission gates.


> **Owner G21.4 Windows VERIFIED (2026-11-27, log 110709):** new G214 focused **19/19 PASS**, curated G9 **897/897 PASS** (camera OFF; cursor moves=0; cloud OFF), .NET desktop build SUCCESS (old warning CS0649), desktop smoke **818/0 PASS**; Capri Full Voice F9 ready. Subsequent native preview reports `OPEN PALM then retry after limit` on Shaka and both 3-finger poses despite recognition, plus cursor shifting when opening other fingers. **Root cause source-confirmed**: preview used identical quota hint for `mapped_requires_neutral` (not a true rate limit); cursor_only/move used palm landmark 9 whereas moving actions used index-tip 8.

> **G21.5 pre-source backup committed:** `d50d3f14bc808f55e1539ac698382a88932ec06c` [Backup](C16_G215_PREUPDATE_BACKUP_20261127.md). Owner explicitly added requirement for **selectable cursor landmark**. Code uses a strict local allowlist `8` (tip/default), `6` (index PIP), `5` (index MCP), `9` (palm); one anchor for all cursor-moving poses (mapped or legacy), no automatic pose-based coordinate source switch. Saved preferences migrate missing field in memory (no disk rewrite); new local C#→Python positional field validated, works with optional mapping suffix. Gesture Control dropdown saves on request and only takes effect at next manually consented START. Scroll remains palm9 stationary; G14.4 fine smoothing preserved. Distinct rate/rearm/hold hints; real quotas/F12/STOP/UP-only remain. **G21.5 Windows QA PENDING**: focused **18/18 target**, G9 curated **915/915 target**, desktop smoke **824/0 target**, .NET build SUCCESS target. [Full QA and native instructions](C16_G215_RATE_HINT_CURSOR_LANDMARK_QA_20261127.md). Do not claim new tests pass or start G22 until native Windows evidence.


> **Owner G21.3 actual Windows evidence (2026-11-27 log 104544):** G213 18/18 PASS, G181 16/16 PASS, G193 27/27 PASS, curated G9 **878/878 PASS**, desktop main build SUCCESS (old CS0649), **G21.3 desktop smoke FAIL** at emoji-label assertion `Program.cs:4494`; 813/0 was **NOT** achieved. Capri Full F9 Voice ready. Live camera/action reliability not demonstrated. Owner reports two 3-finger patterns plus Shaka sometimes recognized without injected action and requests **minimum 20ms for Trigger, Hold and Cooldown**, plus pre-update documentation backup.

> **G21.4 baseline first committed BEFORE changes:** `bf458ecb14a2143337ac51acbc43fb174f87d2df` — [Pre-update backup](C16_G214_PREUPDATE_BASELINE_BACKUP_20261127.md). G21.4 source changes: all three timing minima 20ms in GUI/C#/Python; values already saved unaffected; mapped action dwell no longer stuck at 150ms; profile cooldown no longer floored at G14 legacy 1400ms; one pre-action classifier blip tolerated, no release delay or rearm bypass; emoji-label smoke root cause fixed. Explicit G20.2 consent, F12/STOP, mouse UP, limits and camera isolation preserved. **Windows QA PENDING:** G214 focused **19/19 target**, curated G9 **897/897 target**, smoke **818/0 target**, main .NET build SUCCESS target. No claim of PASS until native user logs. [Full G21.4 QA](C16_G214_LOW_LATENCY_POSE_COOLDOWN_QA_20261127.md). **Do not start G22** until Windows testing and native gestures pass.


> **Owner G21.2 actual Windows automated QA (2026-11-27, log 101649):** G212 Drag **23/23 PASS**, G211 **13/13 PASS**, G193 **27/27 PASS**, curated G9 **860/860 PASS** (camera OFF/cursor moves 0/cloud OFF), .NET desktop build SUCCESS (old CS0649), C# smoke **805/0 PASS**, Capri Voice F9 ready. Owner confirms G21.2 good. Real camera F12/STOP, actual Drag release tests not in the shared transcript.

> **G21.3 new source committed (Windows QA PENDING):** add `middle_only`, `pinky_only`, `thumb_index_middle`, and `index_middle_ring` as exact distinct five-bit signatures. No old finger pattern changes. Capri Gesture Mapping dropdown now shows **17 emoji-prefixed** Indonesian pose labels, original 13 indexes unchanged and 4 new appended. Old saved schema-v1 **exact 13-row** JSON is expanded to 17 rows in C# on Load without file writes and in Python on strict snapshot parse; old actions/timing/options remain, new four are **disabled/no input**. Reject malformed/incomplete/unknown/duplicate subsets. No change to G21.1.2 popup stacking fix, G21.2 Drag safety, G20.2 consent, Chat/Mic/Voice. New regression targets (unverified): G213 **18/18**, G181 **16/16**, G193 **27/27**, G9 curated **878/878**, C# smoke **813/0**, .NET build SUCCESS. Live camera recognition of new four and Settings emojis still pending. [G21.3 QA](C16_G213_FOUR_NEW_POSES_EMOJI_MIGRATION_QA_20261127.md). Only afterward resume separately permission-gated G22.



> **Owner G21.1.2 actual Windows acceptance (2026-11-27, log 095858):** G211 focused **13/13 PASS**, G9 curated **837/837 PASS** (camera OFF/cursor moves 0/cloud OFF), main .NET desktop build SUCCESS (old CS0649), desktop smoke **797/0 PASS**, Capri Full Voice F9 ready. Owner explicitly confirms dropdown safe. Owner has not supplied native drag/F12/STOP/held-button release evidence, so do not mark those accepted.

> **G21.2 code committed (Windows QA PENDING):** `Drag kiri` runtime is now enabled only for an active validated mapping **Trigger OFF, Hold ON, MoveCursor ON**; two independent checks in C# `RuntimeSupported` and Python v1 snapshot parser. GUI selects this safe combination automatically for enabled drag without modifying other poses. G19.3 gate uses existing `press_left` / bounded `_move` / `release_left`, neutral rearm/dwell, F12, STOP, camera gap, lease/takeover detection, maxHold (≤15s), UP-only retry. On drag timeout, disarm cursor until rearm. Drag starts capped at **4 per rolling 30s**, separate from existing 12 button/30s budget; no permanent lockout and no auto-press after refill. No keyboard/Mic/Forward/Backward input authorized. **Targets only:** new G212 fake **23/23**, G211 **13/13**, G193 **27/27**, curated **860/860**, C# smoke **805/0**, .NET build. Owner Windows native Drag/Release/F12 acceptance required before next **G22**. [G21.2 QA](C16_G212_BOUNDED_DRAG_RELEASE_QA_20261127.md). G21.1.2 dropdown fix, G20.2 Night City consent, Capri Voice/Chat unaffected.



> **Owner G21.1.1 actual Windows acceptance (2026-11-27):** focused G211 **13/13 PASS**, G193 **27/27 PASS**, G9 curated **837/837 PASS** (camera OFF, cursor moves 0, cloud OFF), .NET desktop build **SUCCESS** (old CS0649), desktop smoke **789/0 PASS**, Capri Full Voice F9 ready. **But native screenshots show dropdown regression**: Gesture Mapping pose/action list won't close, multiple lists overlap, and an old list remains floating over Teleport FX after tab change. Native F12/STOP/UP-only release not yet evidenced.

> **G21.1.2 implemented, Windows QA PENDING:** With `ToolStripDropDown.AutoClose=false`, WinForms cancels `popup.Close` for non-`CloseCalled` reasons. The old code incorrectly forwarded `AppClicked`, `ItemClicked`, `Keyboard` and `AppFocusChange`, so `Closed` never cleaned the menu. New `CapriMappingPopupClosePolicy` always requests `CloseCalled` for user-triggered explicit closure and preserves deferred `Dispose`. New pure `CapriMappingPopupSessionGate` restricts Settings to one mapping dropdown and queues next open only after actual `Closed`; page navigation, Settings hide/close or native ComboBox opening cancels pending. Eight C# smoke checks added: **797/0 target**, previous Python G9 **837/837** target unchanged. Native click/ESC/outside/other-tab/no-overlap/teardown acceptance mandatory. [G21.1.2 QA](C16_G2112_SINGLE_POPUP_LIFECYCLE_QA_20261127.md). Only then proceed to G21.2 Drag.



> **Actual owner G21.1 Windows results (2026-11-27, log 094011):** py_compile PASS, G211 focused **26/26 PASS** but **13 unintended G193 tests** also auto-discovered; G193 dedicated **27/27 PASS**. G9 curated **FAILED count contract**, G211 expected 13 vs observed 26, failures/errors=0; curated **837 NOT passed**. .NET main desktop build SUCCESS (historical CS0649), desktop smoke **CS0246 SettingsForm** compilation error (smoke project does not link SettingsForm). **789/0 NOT passed**. No native dropdown/gesture evidence yet.

> **G21.1.1 committed (Windows QA PENDING):** G211 imports G193 fixture as module alias to avoid unittest rediscovering imported TestCase. C# dropdown focus state extracted to pure `CapriSettingsDropdownFocusGate` inside already-linked SettingsVisualTheme; SettingsForm uses the SAME gate in real ComboBox and mapping popup events; smoke tests shared gate instead of unavailable `typeof(SettingsForm)`. **Targets unchanged:** G211 13/13, G193 27/27, G9 837/837, C# smoke 789/0, desktop build SUCCESS. No input/approval/F12/Stop/gesture UI behavior changes. [G21.1.1 QA](C16_G2111_QA_DISCOVERY_SMOKE_HOTFIX_20261127.md). Native UI and real F12/STOP acceptance before G21.2.



> **Owner G20.2 actual Windows acceptance (2026-11-27):** focused G20 **10/10 PASS**, G9 curated offline **824/824 PASS** (camera OFF/cursor moves 0/cloud OFF), .NET desktop build SUCCESS (old CS0649), smoke **786/0 PASS**, Capri Full Voice F9 ready; owner confirms popup simplified works. New issue: a Settings dropdown immediately disappears when clicked; which selector is not specified. No native physical F12/STOP/release tests in terminal log.

> **G21.1 code committed, Windows QA PENDING:** New `gesture_mouse_dispatch_g211.py` pure, fixed mouse/scroll routes (no string-derived OS calls; preserves legacy left/right Trigger+Hold, middle click Trigger-only); mapped gate uses same G19.3 sliding quotas, F12, takeover and UP-only cleanup, no new Drag/keyboard/Mic. New 13 Python fake tests: curated target **837/837**, focused G211 **13/13**; prior G193 27/27 regression expected. Settings tracks all existing native ComboBox lists and the custom Gesture Mapping list; Capri suspends only its avatar z-order reassert while any dropdown open. Gesture Mapping ToolStrip now uses an explicit inside/outside click filter instead of brittle AutoClose; deferred close/dispose and ESC preserved; custom popup also closes on page change/Settings hide. Three new C# smoke assertions → **789/0 target**. Actual Windows native dropdown and F12/Stop QA must be checked. [G21.1 QA](C16_G211_DISPATCHER_DROPDOWN_QA_20261127.md); next G21.2 Drag **after** acceptance.



> **Owner G20.1 actual Windows QA (2026-11-27):** G20 Python **8/8 PASS**, curated G9 **822/822 PASS** (camera OFF/cursor_moves=0/cloud OFF), desktop .NET build **SUCCESS** (old CS0649), smoke **784/0 PASS**, Capri Full Voice F9 ready. Screenshot shows popup G20.1 visible. Owner explicitly requests UX simpler: duration, preview, F12/STOP and Batal/Mulai; no input text; center on-screen; says Settings dropdown works, **do not touch dropdown**.

> **G20.2 implementation committed, Windows QA PENDING:** shared Settings and Capri Chat `/` Start Gesture popup is now a compact Night City `500x264` window centered on screen, with only BATAL/MULAI and a brief warning; `CapriGestureConsentDialog` no longer contains typed input. Confirmed button click is the permission event; `CapriGestureStartFlow` saves only Settings snapshot after click and invokes the existing trusted gesture process; slash uses saved preferences. The fixed G20 `Mulai Gesture` value remains *internal C#→Python pipe token* sent only after clicking Mulai and verified before native camera/import/desktop input; do not confuse with a user-entered phrase. Cancel/ESC, invalid prefs, failed save block Start. G15 CLI still separately typed, all STOP/F12/timer/camera/mouse release and mapping semantics unchanged. `Start-Capri-Full.cmd` and G20 Python prompt now match button semantics. **New target:** G20 focused Python **10/10**, G9 curated **824/824**, C# desktop smoke **786/0**, .NET build success; all unverified on G20.2 Windows. [G20.2 QA](C16_G202_MINIMAL_BUTTON_CONSENT_QA_20261127.md). After native popup and STOP/F12 pass: G21.



> **Owner G20 actual Windows QA (2026-11-27):** G20 Python **8/8 PASS**, G15 **24/24 PASS**, curated G9 **822/822 PASS** (camera OFF/cloud OFF), desktop .NET build **SUCCESS** (old CS0649). **Desktop smoke FAIL** at summary-popup case; expected `Mouse Windows` but summary used lowercase `mouse Windows` at Program.cs around 4737; `778/0` **NOT reached**. Full Capri Voice F9 ready, but owner says START confirmation popup not showing/visible and local `/` entry should show the popup directly instead of Settings. Owner explicitly says dropdown Settings is fine; avoid further changes to it.

> **G20.1 corrective hotfix (Windows QA PENDING):** Correct popup summary string, make `CapriGestureStartFlow.PromptAndStart` the single typed-consent path used by Settings START and Capri Chat local `/` **Start Gesture**. Slash never opens Settings or calls cloud/tools; both display an explicit short-lived topmost local modal, require manually typed exact `Mulai Gesture`, and defer Start until approval; Settings saves new editor snapshot after confirmation while slash uses only saved profile. Cancel/invalid/failed save fail closed. Six added C# smoke contracts → **784/0 TARGET**; Python **822/822** inherited but must rerun on branch. No dropdown changes. [G20.1 QA](C16_G201_SHARED_POPUP_SLASH_START_QA_20261127.md). G21 follows after native popup/F12/Stop acceptance.



> **G19.6 actual owner Windows automated QA (2026-11-27):** focused G196 **13/13 PASS**, G9 curated **814/814 PASS** (camera OFF/cursor_moves=0/cloud OFF), desktop .NET build **SUCCESS** (existing CS0649), smoke **771/0 PASS**. Full Capri gesture actual FPS/F12/sustained cursor quality not verified by this log.

> **G20 newly implemented (Windows QA PENDING):** Start uses exact manually typed `Mulai Gesture` in local Night City modal, then separately versioned Python `--capri-gesture-g20` authorization; wrong/old phrase/Cancel blocks native camera/input. `/` Capri Chat palette exposes local-only Gesture Control page; never an AI tool. Custom Gesture Mapping pose/action dropdown openings deferred with `BeginInvoke` past mouse-up and a one-opening gate to avoid instant auto-dismiss. Existing deferred Close/Dispose stays. **New QA targets:** G20 focused 8/8, G9 822/822, .NET smoke 778/0, build SUCCESS; native popup/dropdown/Stop/F12 acceptance PENDING. [G20 QA](C16_G20_LOCAL_CONSENT_SLASH_DROPDOWN_QA_20261127.md). Next G21 only after stable native consent and no stuck mouse input.



> **Owner G19.5.1 Windows acceptance evidence (2026-11-27):** G14.2 **28/28 PASS**, G19.5.1 focused **4/4 PASS**, G9 curated **801/801 PASS** (camera OFF; cursor_moves=0; cloud OFF), desktop .NET build **SUCCESS** (existing CS0649), smoke **769/0 PASS**, Capri Voice F9-ready. Owner reports real cursor **lebih baik tetapi masih patah-patah**, especially over time or minimized preview. Previous G19.5.1 Windows pending claims below are historical and superseded for offline QA only; real gesture latency/FPS remains **unmeasured**.

> **G19.6 next implementation (native Windows QA PENDING):** Separate already-approved native `VideoCapture.read` into a one-slot freshest-frame worker; no input/MediaPipe/preview in worker; stale >250ms frames rejected, 750ms stall stops after first frame (2s warmup), 3 capture failures (prearm-only sync fallback on incompatible drivers; active gate fails closed) and stop/join fail-closed; F12, Stop, takeover, local consent, release, G19.5 middle click, G19.5.1 smoothing, Capri Night City preserved. Display fixed numeric `Frame drop` alongside existing FPS/Infer/Preview/Kamera timing, without image content. **New targets:** G196 fake-only **13/13**, curated G9 **814/814**, desktop smoke **771/0**, .NET build; not yet owner-verified. Native A/B shown/minimized/Preview OFF+fresh-consent and stop/release acceptance before G20. [G19.6 QA](C16_G196_FRESH_FRAME_CAPTURE_QA_20261127.md). Roadmap after G19.6: G20 Night City `/` popup and versioned `Mulai Gesture` consent (do NOT use until implemented).


> **Owner G19.5 native Windows report (2026-11-27):** G14.1 **19/19**, G19.5 focused **8/8**, .NET build SUCCESS (old CS0649), smoke **769/0 PASS**, Capri Voice F9-ready, but G9 full **FAILED** in G14.2 `test_jitter_below_deadzone_does_not_move` (1 failed of 28). G19.5.1 adjusts only EMA's small-delta cap 0.45->0.28 with four new fake-only tests including 1800-frame offset-jitter stability and slow deliberate motion. G9 new **801/801 target**, focused G14.2 **28/28 target** and G19.5.1 **4/4 target**; Windows retest and real-frame smoothness PENDING. [QA](C16_G1951_CURSOR_MICROJITTER_STABILITY_QA_20261127.md). No measured camera timeline or proof of frame-cache accumulation.


> **Owner G19.4.1 Windows evidence (2026-11-27):** Python G19.3c **14/14 PASS**, G19.4 **19/19 PASS**, tetapi curated G9 **GAGAL pada G14.1 small alternating palm jitter**; build .NET sukses (CS0649 lama), desktop smoke **765/0 PASS**, Capri Full F9-ready. Cursor masih terasa patah setelah berjalan lama dan ketika preview diminimalkan. G19.5 membatasi EMA micro-noise, memisahkan telemetry `VideoCapture.read()` (read_ms/read_peak_ms), dan memberi dukungan aman `middle_click` untuk menekan tombol roda mouse (bukan scrolling); Hold tengah ditolak. **Target baru** G9 **797/797**, smoke **769/0**, G14.1 **19/19**, G19.5 focused **8/8** — semuanya masih **Windows PENDING**. Lihat [G19.5 QA](C16_G195_CURSOR_JITTER_MIDDLE_MOUSE_READ_QA_20261127.md). Tidak ada bukti cache gesture tumbuh tak terbatas atau bottleneck kamera spesifik tanpa pengukuran.
  
> **Owner G19.4 Windows evidence (2026-11-27):** focused G19.3c dan G19.4 **ERROR saat import** di `satou/control/gesture_runtime_g14.py:454` (`SyntaxError: unmatched ')'`); G9 berhenti di G14 setelah grup sebelumnya PASS. Desktop .NET build SUCCESS (warning CS0649 lama); smoke **765/0 PASS** pada branch G19.4 asli. **G19.4.1** memperbaiki hanya opening parenthesis pada multiline `if` preview pump; Python 14/14, 19/19 dan curated 789/789 **belum diverifikasi ulang**. Lihat [G19.4 QA](C16_G194_SESSION_DURATION_AND_CURSOR_PACING_QA_20261127.md). Jangan mulai kamera sebelum QA offline selesai.

**Basis yang harus dijaga:** `feature/c16-g16-capri-unified-voice-chat-gesture`  
**Roadmap utama:** [G17–G25 Gesture Custom Actions](C16_G17_GESTURE_CUSTOM_ACTIONS_ROADMAP_20261127.md)  
**Dokumen status lintas proyek:** [PROJECT_STATUS](PROJECT_STATUS.md)

> **Historical G19.1 failure (superseded by G19.1.1):** Python 10/10 and curated 702/702 owner PASS; initial G19.1 desktop build failed WFO1000 at `DeadzonePercent`. G19.1.1 fixed the WinForms designer policy and owner subsequently confirmed **698/0 desktop smoke and build PASS**. Kamera/gesture nyata dan scroll/klik tetap tidak diuji dalam hasil build ini.

> **Latest owner G19.1.1 Windows result (2026-11-27):** desktop smoke **698 checks / 0 failures PASS**, .NET desktop build **SUCCESS** with one pre-existing CS0649 warning. Capri Full reached voice ready and camera remained OFF. Owner reports custom deadzone working. These are not new Python 10/702 results nor vertical deadzone acceptance. **G19.1.2** has now added independent 60–140% vertical sizing (default 100), local JSON compatibility, Night City height preview and Python classifier wiring. **Target, Windows PENDING:** 11 new focused Python, 713 curated offline, 706 smoke, .NET build and camera-OFF visual check. See [G19.1.2 QA](C16_G192_VERTICAL_DEADZONE_QA_20261127.md).

> **New G19.1.2 owner Windows evidence:** focused 11/11 + legacy 10/10 Python PASS, desktop smoke 706/0 PASS, .NET build SUCCESS (old CS0649), launcher F9-ready. Owner reports custom deadzone works. **Full G9 offline FAILED**, specifically meta `test_counts_are_fixed_and_consistent` hardcoded old 702 instead of new 713, not a device failure. **G19.1.3** repairs this mismatch, extends width/height to 10–200% and adds 2 smoke checks (target 708). **Windows QA PENDING**. [G19.1.3 QA](C16_G193_EXTENDED_DEADZONE_QA_20261127.md).

> **G18.1 newly committed (Windows QA PENDING):** 13 immutable pose IDs, including ring_only/shaka/ok/horns/ily, tip-contact ambiguity guard and 150ms candidate stabilizer in pure Python. **Never wired to native G14 action engine or camera; no gesture permission changes.** Adds 16 synthetic tests to curated total **729**; desktop smoke remains **708 target** after G19.1.3 +2 checks. [G18.1 QA](C16_G181_EXTENDED_POSE_CATALOG_QA_20261127.md).

> **Owner G18.1 verified on Windows (2026-11-27):** G18.1 focused **16/16 PASS**, G19.1 **10/10**, G19.1.2 **11/11**, G9 meta **4/4**, full offline bundle **729/729 PASS** (camera OFF, cursor_moves=0, cloud OFF), desktop smoke **708/0 PASS**, .NET build SUCCESS (only existing CS0649), Capri Voice F9-ready. G9 702/713 stale count now fixed. **New G19.2**: separate Capri Gesture Mapping sidebar and local draft profile, +12 new smoke checks → **720 target**, Windows QA PENDING. No new runtime OS actions. [G19.2 QA](C16_G192_GESTURE_MAPPING_SEPARATE_UI_QA_20261127.md).

> **Owner G19.2 actual Windows:** Python curated **729/729 PASS**, main .NET build **SUCCESS** (old CS0649). New **.NET smoke FAILED TO COMPILE** with CS0103/CS0246 for `CapriGestureMappingPreferences` because `Satou.Desktop.Smoke.csproj` explicitly enumerated sources and omitted new mapping preferences file. **G19.2.1** adds only required `<Compile Include>` line on new branch. **720/0 smoke target not observed yet**; rerun via [G19.2.1 QA](C16_G1921_SMOKE_MAPPING_LINK_FIX_QA_20261127.md).

> **Owner G19.2.1 Windows accepted automated QA:** Python curated **729/729 PASS**, desktop smoke **720 checks/0 failures PASS**, .NET desktop build SUCCESS (only old CS0649), Capri Voice F9-ready. But owner screenshot shows Gesture Mapping dropdown menu **behind subsequent Settings rows/window**. **G19.2.2** replaces two mapping ComboBoxes with top-level ToolStripDropDown/scrollable ListBox and adds six monitor-aware popup placement smoke checks. Expected **726 smoke / 729 curated**, Windows build and **visual native popup QA PENDING**. [G19.2.2 QA](C16_G1922_MAPPING_DROPDOWN_POPOVER_FIX_QA_20261127.md).

> **Owner G19.2.2 actual Windows:** curated Python **729/729 PASS**, desktop smoke **726 checks/0 failures PASS**; **main .NET build FAILED** with `WFO1000` at `SettingsForm.cs(1994,22)` on new runtime-only `CapriMappingPopupChoice.SelectedIndex`. `Start-Capri-Full.cmd` aborted at desktop compile and neither Voice nor Gesture launched. New branch **G19.2.3** adds `DesignerSerializationVisibility.Hidden` to the control property (consistent with older G19.1.1 WinForms fix); **726/729/build/visual acceptance pending** on fix branch. [QA](C16_G1923_WFO1000_SELECTEDINDEX_QA_20261127.md).

> **Owner G19.2.3 observed Windows:** .NET main desktop build SUCCESS (WFO1000 fixed, old CS0649 warning), desktop smoke **726/0 PASS**, gesture Python curated **729/729 PASS**, Voice F9-ready twice. **New owner-visible defect:** avatar/Settings vanishes after some time editing Gesture Mapping although terminal voice continues. Exact cause unknown without desktop log/PID; code audit confirms malformed JSON display event could previously exit feed then `Close()` main avatar silently. **G19.2.4** bounds/rejects per-packet errors, logs local lifecycle (no content), detects GUI exit 0, disposes owned mapping popups; added 4 smoke cases (**730 target**) with Python 729 target and .NET build still pending. [QA](C16_G1924_AVATAR_SETTINGS_LIFECYCLE_QA_20261127.md).

> **G19.2.4.1 hotfix (2026-11-27; owner Windows retest pending):** owner G19.2.4: main desktop build SUCCESS (old CS0649), Python curated **729/729 PASS**, Voice F9-ready. **Smoke FAILED TO COMPILE**, `Program.cs(4325,5) CS0165 resumedPacket`: out variable inside short-circuited `&&` may never be assigned. Branch `feature/c16-g19-2-4-1-smoke-resumedpacket-cs0165-fix` evaluates both parser calls separately and keeps the same four tests, so smoke target remains **730/0 UNVERIFIED**. No production runtime changes; avatar disappearance diagnosis still pending long-session Windows reproduction. [G19.2.4 QA](C16_G1924_AVATAR_SETTINGS_LIFECYCLE_QA_20261127.md).

> **Owner G19.2.4.1 verified Windows:** Python curated **729/729 PASS**, desktop smoke **730/0 PASS**, main desktop build **SUCCESS** (old CS0649), Voice F9-ready. **Owner screenshot and local log confirm UI ObjectDisposedException:** native `System.Windows.Forms.ToolStripDropDown` disposed while WinForms `ToolStripManager.ModalMenuFilter` still handles it; second stack in `SettingsForm.CapriMappingPopupChoice.CommitSelected` on mouse up. **G19.2.4.2** defers popup Close/Dispose to next UI message, adds per-popup close gate (+4 pure smoke checks), expected **734/0**; native 20× choice/ESC/outside/Settings-close test still PENDING. [QA](C16_G19242_MAPPING_POPUP_DISPOSAL_RACE_QA_20261127.md).

> **Owner G19.2.4.2 Windows PASS:** desktop .NET build SUCCESS (old CS0649 only), **734/0 smoke PASS**, Python curated **729/729 PASS**, Capri Voice F9-ready; owner says popup `sepertinya sudah aman`, not exhaustive native stability/F12 proof. **New G19.2.5** adds per-pose independent **Trigger** and **Hold** checkboxes (one or both) and mode-aware timing; enabled draft requires at least one mode, protected release immutable. Old v1 draft JSON omitting new flags still loads safe defaults without losing action/timing. New 9 smoke assertions → **743/0 target / Windows pending**, Python **729/729 target**, .NET build pending. All new pose mapping remains non-executing draft-only. [QA](C16_G1925_TRIGGER_HOLD_MODE_QA_20261127.md).

> **Owner G19.2.5 Windows verified:** main desktop .NET build SUCCESS (old CS0649 warning), **743/0 desktop smoke PASS**, Python offline G9 **729/729 PASS**, Voice F9-ready. Owner noticed gesture mapping and Trigger/Hold were NOT applied on real session because editor was only draft. **G19.3a newly implemented**: opt-in default OFF, snapshot after Save and separate G15 manual consent on NEW session; strict parser and mapped G14 mouse/scroll gate with per-pose Trigger/Hold and inherited F12/Stop/release, unsupported Mic/keyboard/forward/backward remain blocked. New 27 Python synthetic tests → **756/756 TARGET**, +10 C# smoke → **753/0 TARGET**, desktop build and native real movement/click/scroll still Windows PENDING. [G19.3a QA](C16_G193A_RUNTIME_MAPPING_MOUSE_OPTIN_QA_20261127.md).

> **Owner G19.3a Windows actual:** 27/27 focused Python, **756/756 curated**, **753/0 desktop smoke**, .NET build SUCCESS (old CS0649), Voice F9-ready; **real mapped gesture still not applied** per owner. Native pose/status/counters not shared. **G19.3b** removes two competing Save buttons and independent default-OFF runtime checkbox; one **SIMPAN MAPPING** becomes authoritative on next separately G15 consented Start even for old `RuntimeEnabled=false` saved files; absent profile -> G15 legacy only, malformed/unsupported -> STOP before camera. Camera preview displays pose=>action; F12/release unchanged. +5 C# smoke checks → **758/0 target**, Python **756/756 target**; Windows/native QA pending. [QA](C16_G193B_SINGLE_ACTIVE_MAPPING_NO_DRAFT_QA_20261127.md).

> **Owner G19.3b actual Windows:** .NET desktop build SUCCESS (historical CS0649), smoke **758/0 PASS**, Python curated **756/756 PASS**, Voice F9-ready. **New native symptom:** after prolonged use, Trigger/Hold no longer fires but cursor moves. Source confirmed mapped action quota was a **permanent 12-button/session or 100-scroll/session cap**, with no refill; exact cause of owner's run unproven without camera State/counters. **G19.3c** uses bounded rolling **12/30s** and **100/60s** budgets for mapped sessions, returns retry-after/rate reason on preview, retains F12/Stop, release, 10min session/15s Hold caps and G15 legacy.  +14 offline synthetic cases → **770/770 TARGET**, C# smoke **758/0 TARGET**, Windows native acceptance PENDING. [QA](C16_G193C_RECOVERABLE_ACTION_RATE_LIMITS_QA_20261127.md).

> **Owner G19.3c Windows actual:** .NET build SUCCESS (old CS0649), **758/0 smoke PASS**, **14 focused: 13 PASS/1 FAIL**, curated G9 also FAIL at `scroll_hold_cap` != `up` in scroll synthetic test, Voice F9-ready. New real gesture usability report: Trigger not noticeably rate limited; cursor increasingly jerky especially when preview minimized/closed; no native FPS metrics supplied. **G19.4** fixes test rearm simulation (<3s MaxHold), adds **5/10/15/30/60min or Manual until Stop**, default visible preview ON/OFF, 14FPS preview rendering separate from camera detection, frame-time-aware cursor EMA, safe numeric FPS/inference/preview telemetry in Capri status. F12/Stop, release, click/scroll caps unchanged. **19 new Python tests → 789 target**, +7 C# smoke → **765/0 target**; native Windows QA PENDING. [QA](C16_G194_SESSION_DURATION_AND_CURSOR_PACING_QA_20261127.md).

## 1. Status lintas milestone (sumber utama untuk melanjutkan)

| Milestone | Perencanaan | Implementasi | Offline / build | Uji nyata / penerimaan owner | Lanjut dari |
| --- | --- | --- | --- | --- | --- |
| **G16 — Capri Full Voice/Chat/Gesture Settings** | Selesai | Selesai | **5/5** kontrak, **617/617** gesture offline, **653/653** desktop smoke, .NET build sukses (warning lama CS0649) | Mic F9 → Whisper → AI → Supertonic **1 sesi berhasil**; gesture camera/cursor bersamaan voice **belum teruji** | `feature/c16-g16-capri-unified-voice-chat-gesture` |
| **G17 — Working G15 startup; full input QA deferred** | Selesai | G17.8.1 startup preload + fixed mock tests, no runtime regression | **Owner actual G17.8.1:** 10/10 focused and **692/692 offline PASS**; prior 691/0 desktop smoke + .NET build PASS | **Owner reports real Gesture START working**; scroll/click/drag tests intentionally deferred **until custom mapping**. F12/Stop/release acceptance remains mandatory before G21 release | `feature/c16-g17-8-1-qa-stability-checkpoint` / `C16_G1781_OWNER_STARTUP_ACCEPTANCE_QA_20261127.md` |
| **G18 — Extended pose recognizer** | Selesai didokumentasikan | **G18.1 read-only fixed pose IDs / OK contact / 150ms stability IMPLEMENTED**; live camera pose preview/real classifier acceptance NOT implemented | **G18.1 16/16 focused, 729/729 curated + .NET smoke 708/0 + build OWNER WINDOWS PASS** | No real pose detection or input mapping accepted. G18.1 labels are not wired to G14 mouse/camera engine | `feature/c16-g18-1-extended-pose-classifier-offline` / `C16_G181_EXTENDED_POSE_CATALOG_QA_20261127.md` |
| **G19 — Custom mapping + Night City preview settings** | Selesai didokumentasikan | G19.1.3 horizontal/vertical deadzone **10–200%**, owner Windows verified G18.1 parent. **G19.2 separated Gesture Mapping sidebar from Control**, with legacy toggles and 13-pose / 20-action versioned draft-only JSON. G19 full runtime mapping/preview pending | Parent G18.1 curated **729/729**, desktop smoke **708/0**, .NET build PASS; G19.2 new **720 smoke target / Windows pending** | G15 existing mapping live after manual typed consent only; new draft NEVER wired to OS, camera, keyboard or mic | `feature/c16-g19-2-gesture-mapping-separated-ui` / `C16_G192_GESTURE_MAPPING_SEPARATE_UI_QA_20261127.md` |
| **G20 — Slash / + Night City popup consent** | Selesai didokumentasikan | **Belum mulai** | PENDING | PENDING | Setelah G19; frasa ketik **Mulai Gesture** diverifikasi ganda |
| **G21 — Mouse+scroll action dispatcher** | Selesai didokumentasikan | **Belum mulai** | PENDING | PENDING | Setelah G17 safety dan G19 mappings |
| **G22 — Forward/backward** | Selesai didokumentasikan | **G22.1 implemented (foreground XBUTTON guard)** | **956 curated/834 smoke QA TARGETS, unverified** | **Native Windows acceptance PENDING** | Dari owner-verified G21.5 |
| **G23 — Gesture hold Capri Mic** | Selesai didokumentasikan | **Belum mulai** | PENDING | PENDING | Setelah G20/21 dan VoiceEngine concurrency QA |
| **G24 — Five keyboard shortcuts** | Selesai didokumentasikan | **Belum mulai** | PENDING | PENDING | Setelah input safety dan per-capability confirmation |
| **G25 — Full integration / Night City acceptance** | Selesai didokumentasikan | **Belum mulai** | PENDING | PENDING | Setelah feature gates diterima |

Khusus G19–G20: frasa `Mulai Gesture` adalah **persyaratan produk yang telah didokumentasikan**, belum menggantikan izin G15 dalam kode. Saat ini WinForms `CapriGestureProcess.Consent` dan Python runtime masih menggunakan `IZINKAN KONTROL GESTUR DESKTOP G15`; jangan memberi instruksi pemakaian frasa baru sebelum commit implementasi G20 lolos tes.

**Daftar blocker nyata:** G14.4 `cursor_move_failed`, `manual_pointer_takeover`, micro-jitter cursor pelan/scroll, belum ada concurrent real camera + Mic QA; output model Capri runtime `gemma3:4b` / `response_runtime=legacy` tidak sesuai target arsitektur Groq Companion, ditangani sebagai audit provider yang **terpisah**.

## 2. Baseline dan keputusan desain yang tidak boleh mundur

1. **G16 terbukti Windows engineering** oleh owner: 5/5 G16 offline source contracts, 617/617 offline gesture suite, 653/653 desktop smoke; .NET build sukses dengan warning lama CS0649. Voice F9 satu sesi selesai dengan transkrip dan TTS. Jangan menyebut gesture native dan concurrent voice sudah lulus.
2. Capri Full diluncurkan lewat `.\Start-Capri-Full.cmd`. Python VoiceEngine menjadi satu-satunya pemilik mic; avatar WinForms Night City tetap mempunyai Chat, All Chat, toolbar Mic serta Gesture Settings.
3. Kamera gesture **tidak menyala saat startup, menyimpan profil, atau membuka Settings**; butuh persetujuan manual per sesi. F12 dan Stop/Release tetap jalur keluar independen. Cloud dan AI tidak menerima frame/kursor/keyboard/izin alat.
4. Default G14.4/G15 dipertahankan ketika bermigrasi: ✊ scroll universal, cursor diam; 👍+👆 left hold OFF; ✌️ right hold OFF; 🖐️ pause/release; pose lain cursor-only; 150ms neutral readiness; startup center sekali; batas gesture/input yang sudah diuji tetap.
5. New poses: 🤙 shaka, 👌 OK, 👍 thumb, 🤘 horns, 🤟 ILY, jari manis, dan opsi tanpa aksi/cursor-only; tidak menyalakan aksi tanpa pemetaan/persetujuan.
6. New action types: klik kiri/kanan, hold, drag, scroll universal/up/down, forward/backward, middle click, Capri Mic hold-to-talk, serta **5 slot keyboard**. Semuanya opt-in yang tidak termasuk default aktif.
7. **Camera preview:** ON default untuk menjaga behavior display lama; OFF berarti **hanya jendela tersembunyi** sementara sesi kamera/deteksi yang sudah diizinkan berjalan, dengan indikator jelas + Stop/F12. Posisi corner/custom, ukuran dan aspect ratio, multi-monitor/DPI. Preview termasuk dalam penerimaan tema Night City/Dock. `cv2.imshow` yang masih dipakai sekarang belum memenuhi final tema dan harus dipisahkan dari stop lifecycle.
8. **Konfirmasi baru** yang direncanakan: user mengetik tepat `Mulai Gesture`, lalu klik **Mulai** di popup Night City; perubahan dua sisi Python/C# harus atomik, versioned, fail closed. Tidak boleh disamakan dengan slash chat teks, output AI, atau persetujuan tersimpan.
9. Semua UI khusus Capri harus konsisten tema Night City/Dock: editor, scrollbar, kamera preview, menu `/`, popups, peringatan izin, notifikasi, status. Satou non-Capri tetap modern dark minimalis sesuai desain yang dibedakan sebelumnya.

## 3. Wajib dilakukan SETIAP update, sub-milestone atau acceptance

**Sebelum mengubah kode:** `git status --short --branch`, `git fetch origin`, baca branch terverifikasi terakhir, roadmap, status dan file QA milestone. Jangan menimpa perubahan lokal; jangan `git reset --hard`, `git clean`, `git add -A` atau force-push. Gunakan branch fitur kecil; catat parent & diff sebelum perubahan.

**Setelah bagian kecil selesai:** commit kode dan tes terbatas; kirim ke GitHub branch terkait. Update **file ini**, `docs/PROJECT_STATUS.md`, dan QA milestone terkait dalam **commit dokumentasi pada branch sama**. Bila UI/launcher berubah, update `README.md` dan langkah menjalankan. Catat sebagai `IMPLEMENTED (NOT YET VERIFIED)` bila belum ada owner result.

**Setelah user mengirim hasil tes:** tulis versi/perintah, observed count vs expected, PASS/FAIL/pending, apakah kamera/keyboard/mouse/voice sungguhan, sanitized failure reason, perubahan lain yang mungkin regresi, serta `next safe command`. Ubah status ke **NATIVE OWNER ACCEPTED** hanya untuk kemampuan yang benar-benar diverifikasi. Jangan mengubah status seluruh milestone karena subset lulus. Bila diterima, buat checkpoint ref eksplisit tanpa menghapus branch lama.

**Saat pindah chat/sesi:** gunakan format entry di bawah. Dokumentasi ini, roadmap, `PROJECT_STATUS.md`, dan commit branch adalah sumber utama; jangan mengandalkan riwayat percakapan saja.

### Template log update (copy for each increment)

```md
### YYYY-MM-DD HH:MM WIB — Gxx.<sub> <singkat>
- Branch / parent / current commit SHA:
- Scope selesai: (nama fitur dan file yang benar-benar berubah)
- Unchanged baseline & safety:
- Test offline: command, expected, observed, PASS/FAIL/PENDING
- Test Windows build/smoke: command, expected, observed, PASS/FAIL/PENDING
- Native owner device/UI: device, operation, observed, PASS/FAIL/PENDING
- Known issues / regression / blocked:
- Approved checkpoint ref: (only after owner acceptance; otherwise NONE)
- Resume next: branch + command + next atomic task
- Updated docs: this tracker, PROJECT_STATUS, milestone QA, README (if applicable)
```

## 4. Recorded updates

### 2026-11-27 — G19.4 selected session length and cursor/preview pacing

- Owner G19.3c actual logs: **14 focused tests: 1 FAIL** (`test_directional_scroll_throttles_and_refills_without_pointer_moves`, synthetic hold expired at 3s); G9 curated also FAIL on this test. .NET desktop build SUCCESS (CS0649 historical), **758/0 smoke PASS**, Voice F9-ready. User reports cursor progressively jerky and asks manual or configurable timer; no objective frame timings yet. Do not call previous 770/770 successful.
- Fix new G19.4 branch `feature/c16-g19-4-session-duration-cursor-pacing`: simulate scroll neutral rearm every 8*350ms (<3000ms MaxHold) instead of every 30*350ms, **not** weaken scroll safety.
- Capri Gesture Control new persisted session duration **5/10(default)/15/30/60min or Manual Stop**, preview ON(default) / explicitly OFF; old JSON missing fields remains **10min and visible** rather than default(T) unlimited hidden camera. No implicit camera permission, exact G15 typed consent every start, no hot-swap in active session.
- Python runtime timer honors user choice without old 120k frame cutoff; manual only disables fixed session expiry, not F12/Stop/camera failure/takeover/exclusive lock/button UP/15sec Hold and rate limits.
- Render overlays at ~14 FPS, skip minimized/hidden preview, cache Windows native minimization query; keep hand inference/input each frame, use frame-time-normalized smoothing and expose strictly numeric FPS/inference/render latency in Capri. X/ESC/Q on visible preview still Stop; OFF preview user selection is explicit.
- **New tests:** +19 fake Python -> G9 **789 TARGET**; +7 C# smoke -> **765 TARGET**; existing G19.3c 14 case failure target fixed. Owner Windows build, synthetic and live FPS A/B tests **PENDING**. [QA details](C16_G194_SESSION_DURATION_AND_CURSOR_PACING_QA_20261127.md). Preserve user backups.



### 2026-11-27 — G19.3c mapped click/scroll quota never refilled

- **Owner G19.3b actual:** .NET build PASS (old CS0649), smoke **758/0 PASS**, Python curated **756/756 PASS**, Voice F9-ready. Native gesture stops triggering after time although cursor still moves; user did not share camera State or actual action counters, so device-specific cause not proven.
- **Confirmed source bug:** cumulative `MAX_ACTIONS=12` and `SCROLL_MAX_PER_SESSION=100` checks in `MappedGestureGate` caused permanent trigger/scroll lockout for rest of same 10min session even when no action was currently held.
- **G19.3c fix:** new pure sliding action budget caps successful mapped buttons at **12 in rolling 30s** and mapped wheel events at **100 in rolling 60s**, with automatic recovery without re-consent until existing session lifetime expires. Base G14 hooks retain old G15 legacy cap. No loose unlimited input, no synthetic mouse retry spam, no reset of cumulative audit metrics. New camera preview rate message and open-palm rearm hint.
- **Preserved:** 10-minute session stop, 15-second Hold, 15-second continuous scroll, mandatory neutral/pose re-arm and 1.4s action cooldown; F12/Stop, physical takeover and release-on-hand-loss unchanged; no camera/OS action on Save.
- **QA:** 14 new fake-only Python tests → G9 total **770/770 TARGET**, desktop smoke **758/0 unchanged**; Windows compile/QA/live gestures PENDING. [G19.3c checklist](C16_G193C_RECOVERABLE_ACTION_RATE_LIMITS_QA_20261127.md).
- Preserve all owner untracked files/backups. Use on-camera `MAPPING`, `State`, `Rate` when testing real pose after 12 clicks.



### 2026-11-27 — G19.3b single authoritative pose mapping; remove draft/duplicate saves

- Owner G19.3a actually verified Python focused **27/27**, curated **756/756**, desktop smoke **753/0**, .NET build SUCCESS with historical CS0649, and Voice F9-ready. Nevertheless real gesture did not reflect custom mapping; log lacked the on-camera recognized pose/session mode.
- Audited SettingsForm: **two competing mapping Save buttons**, one for old G15 flags and another for G19 draft, plus `Aktifkan G19.3` opt-in default OFF. That UI could save a correct custom mapping while continuing legacy G15 on Start. Root cause of device-specific no-input not yet proven.
- G19.3b branch `feature/c16-g19-3b-single-active-mapping-no-draft` removes old G15 duplicate toggles/Save, draft caption/button and separate runtime opt-in. Single `SIMPAN MAPPING` stores all per-pose Trigger/Hold settings. `TryBuildMappingSnapshot` always chooses valid saved file for next approved session even with old `RuntimeEnabled=false` metadata, without deleting user JSON; absent mapping falls back to old G15; corrupted/unsupported blocks Start.
- Camera preview now prints fixed `MAPPING pose => action` and `State:` to separate detection vs config; F12/Stop, prearm, manual G15 consent, no background camera and open-palm releases preserved. No action hot-swap mid-Hold.
- +5 headless C# smoke tests → **758/0 TARGET**; Python curated **756/756 TARGET** unchanged. Native Windows test of Shaka click/hold, cursor-stationary scroll and Stop/F12 remains PENDING. [QA](C16_G193B_SINGLE_ACTIVE_MAPPING_NO_DRAFT_QA_20261127.md).
- Preserve all user's untracked files/backups and prior G19.3a checkpoint.



### 2026-11-27 — G19.3a fixed G19.2 draft-only limitation by connecting opt-in mapped mouse runtime

- **Owner G19.2.5 actual:** desktop smoke **743/0 PASS**, Python curated **729/729 PASS**, .NET desktop build PASS (one old CS0649), Voice F9-ready. They confirmed save/checkboxes worked but real gesture did not change; reboot/restart would not apply draft-only profile.
- **New source branch:** `feature/c16-g19-3a-mapping-runtime-optin-mouse` from G19.2.5. Separate Capri Mapping page adds an explicit default OFF **next-session runtime** checkbox. Save alone cannot start camera/input. After Stop, fresh exact G15 typed approval and Start, C# sends one bounded Base64 snapshot in fixed CLI argument; Python validates it prior to any native imports and chooses `MappedGestureGate` only for mapped opt-in.
- **Runtime supported** cursor_move, pause_release/none, left/right click and hold with Trigger/Hold, scroll up/down/4-way with max caps. Existing 13 pose registry, protected neutral/open-palm release, 150ms rearm, mouse takeover, readback, F12/Stop and 10min session cap retained. Unsupported selected Mic, keyboard, middle, forward, backward, drag actions cannot activate; no 2nd recorder or cloud data. v1 JSON backward compatible; existing corrupted profile blocks Start.
- **QA:** +27 strict synthetic Python tests including fake camera/real gate selection → **756 curated target**, +10 desktop smoke assertions → **753 target**; new G19.3a tests/build/native-camera acceptance **PENDING**. [G19.3a exact commands/checklist](C16_G193A_RUNTIME_MAPPING_MOUSE_OPTIN_QA_20261127.md).
- **Next:** user run static regression; if pass test one enabled Shaka left-click with operator on disposable window, then Hold release/F12, scroll cursor stationary; do NOT proceed to keyboard/Mic/forward/backward before acceptance. Preserve local untracked files/backups.



### 2026-11-27 — G19.2.5 Trigger / Hold independent per-pose draft toggles

- **Owner G19.2.4.2 actual:** desktop build SUCCESS with old CS0649, smoke **734/0 PASS**, Python offline **729/729 PASS**, Voice F9-ready. Popup described by user as stable; no new ObjectDisposedException evidence.
- **New branch:** `feature/c16-g19-2-5-trigger-hold-mode-checkboxes` from G19.2.4.2. Capri Gesture Mapping now has `Trigger` and `Hold` checkbox per pose; trigger-only, hold-only, both are valid. Enabled draft with neither is rejected, disabled draft may have neither. Protected open palm/neutral release remain locked. Mode preview updates and timing spinners follow selected modes.
- **Schema compatibility:** adds init-only JSON bool properties (default Trigger ON, Hold OFF) without changing version 1, preserving old pose/action/timing fields when flags absent. Separate G15 active toggle JSON remains untouched; draft actions still never fed to dispatcher; no mic/camera/keyboard input.
- **New tests:** 9 pure C# smoke checks (legacy JSON missing flags, persistence, safety, combinations) → **743/0 TARGET**; Python curated **729** unchanged; Windows compile/runtime QA PENDING. [G19.2.5 QA](C16_G1925_TRIGGER_HOLD_MODE_QA_20261127.md).
- Preserve owner untracked backups. Native popup safety still merits check when new checkbox row is used.



### 2026-11-27 — G19.2.4.2 Mapping ToolStripDropDown disposed race confirmed

- **Owner on G19.2.4.1:** Python **729/729**, smoke **730/0**, .NET build SUCCESS (old CS0649), Voice F9 ready. Reproducible **WinForms UI exception** in screenshot when choosing Gesture Mapping. Local `desktop-errors.log` specifically shows `System.ObjectDisposedException` on `ToolStripDropDown`: native `ToolStripManager.ModalMenuFilter.CloseActiveDropDown` + `SettingsForm.CapriMappingPopupChoice.CommitSelected` in `ListBox.WmMouseUp`. The earlier lifecycle EOF/UserClosing markers are not evidence of the popup failure cause.
- **Confirmed source root:** `popup.Close` occurred synchronously in mouse callback while `popup.Closed` disposed the native dropdown immediately; native message filter could still access it, causing the exception.
- **Branch fix:** `feature/c16-g19-2-4-2-popup-disposal-race-fix` from G19.2.4.1. Deferred native Close and Dispose through captured WinForms `SynchronizationContext.Post` (after input message); per-popup close gate prevents double close. Click, Enter, ESC, click outside, Settings dispose paths protected. No new OS action, voice, camera, mapping persistence, G15 consent/F12 change.
- **G19.2.4.2 tests:** +4 pure C# smoke gate checks so **734/0 TARGET**, Python **729/729 TARGET**, desktop build PASS TARGET; none owner-tested yet. Manual 20+ open/select/close cycles, keyboard, scroll, Settings close/reopen and 5–10 min runtime crucial. [QA](C16_G19242_MAPPING_POPUP_DISPOSAL_RACE_QA_20261127.md).
- Preserve all user untracked files/backups; inspect only log timestamps if exception returns, do not clear existing logs.



### 2026-11-27 — G19.2.4 avatar disappears during Settings / GUI lifecycle audit

- **Observed G19.2.3:** main desktop **build PASS** (previous SelectedIndex WFO1000 resolved; CS0649 warning remains), C# smoke **726/0 PASS**, Python curated **729/729 PASS**; Voice F9 ready on both owner launches.
- **New owner complaint:** Capri avatar or Settings disappears after prolonged gesture configuration; terminal Voice stays active. Owner logs do **not** yet contain the desktop error file, PID or form/pipe close reason; root cause **not proven**.
- **Confirmed code vulnerability:** malformed JSON in C# visual event feed was previously caught outside the full while loop, causing `finally → Close()` primary `AvatarForm`. Per-packet parsing/validation now recovers, prevents a single malformed display packet from closing desktop.
- **Added diagnostics:** bounded content-free local lifecycle markers `avatar_hidden`, `avatar_form_closing_*`, `voice_feed_eof`, `voice_feed_error_*`, `voice_packet_*`; Python terminal reports GUI exit even 0. Mapping popups now owned, one per picker, disposed on Settings close.
- **G19.2.4 Windows targets (UNVERIFIED):** `dotnet build` success, **730/0** smoke, **729/729** curated; owner manually opens/edit/saves mapping for several minutes with camera OFF, checks front-order dropdown and avatar, and captures `desktop-errors.log` tail and dotnet process listing if missing again. No automatic re-launch, permission or input changes. [QA](C16_G1924_AVATAR_SETTINGS_LIFECYCLE_QA_20261127.md).
- Preserve user's untracked files/backups; do not reset or clean.



### 2026-11-27 — G19.2.3 designer serialization WFO1000 fix

- **Owner G19.2.2 observed:** Python curated **729/729 PASS**; C# smoke **726/0 PASS**; .NET desktop build **FAILED** with `WFO1000` for new control `SelectedIndex` (`SettingsForm.cs:1994`). `Start-Capri-Full.cmd` failed desktop build, Voice/Gesture NOT started; cannot claim popup visual acceptance.
- **New branch:** `feature/c16-g19-2-3-winforms-wfo1000-popup-fix` from G19.2.2. Add `using System.ComponentModel;` and `[DesignerSerializationVisibility(DesignerSerializationVisibility.Hidden)]` to runtime-only mapping popup SelectedIndex. No changes to popup choice behavior, G15 consent, mouse/scroll, privacy, Mic or camera. Preexisting CS0649 warning unrelated.
- **Next exact Windows checks:** `python -m satou.control.gesture_qa_bundle_g9 --offline` expected 729; `dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj` expected **726/0**; `dotnet build apps/satou-desktop/Satou.Desktop.csproj` expected build SUCCESS; `.\\Start-Capri-Full.cmd` voice F9-ready then visual Gesture Mapping popup checks. All fix-branch results pending.
- Preserve local untracked files, no reset or clean. [G19.2.3 QA](C16_G1923_WFO1000_SELECTEDINDEX_QA_20261127.md).



### 2026-11-27 — G19.2.2 popup layer bug from owner screenshot

- **Owner actual G19.2.1:** Python **729/729 curated PASS** (camera OFF/cloud OFF), .NET **720/0 desktop smoke PASS**, .NET build SUCCESS (old CS0649), `Start-Capri-Full.cmd` F9-ready. This proves G19.2.1 source-link hotfix resolved prior smoke compile errors.
- **Owner screenshot:** Gesture Mapping `Pilih pose` / `Aksi untuk pose` combo list is **obscured behind the scrolling rows/Settings form** and extends beyond its bottom. Separate Mapping page itself displays correctly.
- **New branch:** `feature/c16-g19-2-2-mapping-dropdown-popover-fix` from G19.2.1. Only the mapping editor's two pickers now open a top-level Night City `ToolStripDropDown` hosted `ListBox`, supports mouse/keyboard, scrolling and screen-bounds above/below placement. Generic Settings combos are unchanged. New six pure smoke geometry checks.
- **New QA targets (UNVERIFIED on G19.2.2):** **729/729 Python**, **726/0 desktop smoke**, .NET build PASS; owner must validate overlay screenshot including scroll/keyboard/multi-monitor. [G19.2.2 QA](C16_G1922_MAPPING_DROPDOWN_POPOVER_FIX_QA_20261127.md).
- **No gesture action runtime changes:** user mapping JSON, G15 consent, STOP/F12, local input lock, camera OFF default, Chat/Mic and all local backup files preserved.



### 2026-11-27 — G19.2.1 smoke project source-link compile fix

- **Owner G19.2 Python suite 729/729 PASS; main desktop build PASS** (old CS0649). **Desktop smoke build FAIL** with `CS0103/CS0246 CapriGestureMappingPreferences` in `Program.cs`, so 720 checks were not performed.
- **Confirmed root:** manual smoke csproj `Compile Include` list missing `CapriGestureMappingPreferences.cs` introduced by G19.2 while default-globbing main app already includes it.
- **Branch fix:** `feature/c16-g19-2-1-smoke-mapping-source-link-fix` (from G19.2) adds one `<Compile Include="../satou-desktop/CapriGestureMappingPreferences.cs" Link="CapriGestureMappingPreferences.cs" />`. No changes to Gesture Control vs Mapping UI, JSON migration, G15 runtime/mic, F12 or camera permission. Windows smoke **720/0 TARGET/PENDING**; [QA](C16_G1921_SMOKE_MAPPING_LINK_FIX_QA_20261127.md).
- Preserve all untracked owner backups; no `git clean` / reset.



### 2026-11-27 — Owner G18.1 validation and G19.2 separate Gesture Mapping UI

- **Owner-provided real Windows evidence G18.1:** 16/16 G18.1, 10/10 G19.1, 11/11 G19.1.2, 4/4 G9 meta, full **729/729** curated offline PASS, **708 checks/0 failures** desktop smoke, .NET build SUCCESS (existing CS0649), `Start-Capri-Full.cmd` voice F9-ready. This resolves old meta-count failure; not proof of real camera new poses or native gesture action safety.
- **Current implementation:** `feature/c16-g19-2-gesture-mapping-separated-ui` from G18.1. New **Gesture Mapping** separate Capri-only Night City sidebar page; Gesture Control retains camera/consent/session/deadzone tuning. Existing G15 three action toggles moved to Mapping and their actual local save/runtime semantics preserved. Snapshot on Control reads current stored toggle flags, avoiding accidental reset.
- **New draft-only editor**: 13 fixed pose IDs, 20 action options, bounded dwell/hold/cooldown/repeat, cursor flag, enabled flag; protected open_palm/neutral release. Separate versioned local JSON; no new OS actions/voice/Mic/camera permission; native dispatcher disabled.
- **New QA**: 12 pure C# smoke checks, so **target 720/0** and .NET build, Python curated remains **729/729**; G19.2 actual Windows QA **pending**. [G19.2 exact QA](C16_G192_GESTURE_MAPPING_SEPARATE_UI_QA_20261127.md).
- **Next:** owner visual acceptance of both separate pages and file persistence with camera OFF; then G18.2 read-only live pose preview and G20 permission popup before G21 action mapping activation. Preserve untracked backups and F12/Stop semantics.



### 2026-11-27 — G18.1 extended pose read-only catalog committed

- **Branch / parent:** `feature/c16-g18-1-extended-pose-classifier-offline` from G19.1.3. This carries G19.1.3 both palm axes 10–200 and fixed G9 702→713 baseline, neither yet owner-verified.
- **Scope:** pure `gesture_pose_catalog_g18.py` finite immutable IDs preserving historical poses plus ring-only, shaka, OK, horns, ILY. Tip-contact and ambiguous-safe rules; 150ms / 2-frame candidate dwell; open_palm/neutral immediate, loss/reset and timestamp guards.
- **Safety:** offline-only label candidate. G14/G15 runtime, camera startup, typed consent, F12/Stop, Win32 input and Mic/Chat untouched. No new pose causes mouse/keyboard/scroll/voice input.
- **New QA:** `test_c16_g181_extended_pose_catalog.py` 16 synthetic-only cases; curated **729 expected**, smoke **708 expected**, .NET build expected. **Actual owner G18.1 tests: PENDING**. Parent G19.1.2 11/11, 10/10, 706/0 + build PASS; G9 failed due stale count.
- **Resume:** [G18.1 QA](C16_G181_EXTENDED_POSE_CATALOG_QA_20261127.md), then G18.2 read-only live preview and G19 pose/action mapping editor. Owner untracked backup and environment files must remain untouched.



### 2026-11-27 — G19.1.2 actual Windows result and G19.1.3 extension

- **Parent owner G19.1.2 verified:** focused 11/11, old 10/10, .NET smoke 706/0, desktop build PASS (CS0649 old), `Start-Capri-Full.cmd` F9-ready. User confirms deadzone working; no detailed native gesture/scroll/Stop acceptance in attached log.
- **Parent offline bundle actual FAIL:** `test_c16_g9_offline_qa_bundle.py` had 4 collected tests but one failure `test_counts_are_fixed_and_consistent` (hardcoded 702 vs new 713). Runner ended before finishing the full curated suite; cannot claim 713/713.
- **Current branch:** `feature/c16-g19-1-3-extended-deadzone-10-200-qa` from G19.1.2. Both thumb/palm axes extended to 10–200%, still default 100/100, legacy JSON/G15 stable. Adjust G9 meta + G15/G19 old boundary assertions, add two C# headless checks. New Windows target 713/713 curated, 708/0 smoke and .NET build **PENDING**.
- **Preservation:** camera OFF without new consent, G17.8 import startup, F12/STOP lease/lock, cursor input defaults, Capri Voice/Chat, privacy and local untracked owner files unchanged.
- **Next:** [G19.1.3 QA](C16_G193_EXTENDED_DEADZONE_QA_20261127.md), then G18 synthetic-only pose recognition milestone. Do not enable new actions or mark G19 complete.



### 2026-11-27 — G19.1.1 owner Windows build accepted, G19.1.2 vertical dimension committed

- **Parent accepted:** `feature/c16-g19-1-1-winforms-serialization-fix` owner Windows `dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj`: **698 checks/0 failures PASS**; `dotnet build apps/satou-desktop/Satou.Desktop.csproj`: **SUCCESS**, old `CS0649` warning. Launcher: Voice F9 ready, not a gesture-camera acceptance. Owner says custom thumb deadzone working; full native scroll/click/drag not yet tested.
- **New branch / parent:** `feature/c16-g19-1-2-vertical-deadzone` from G19.1.1. Added vertical **60–140%** (default 100) independently from horizontal width, shared Python classifier/polygon and static Night City preview, local JSON compatibility, 11-token opt-in G15 CLI with legacy 10-token accepted as height 100. No changes to consent/camera startup/F12, mouse movement, single VoiceEngine or Night City Chat/All Chat.
- **Test code added:** `test_c16_g192_vertical_deadzone_contract.py` **11 fake-only tests** and **8 desktop smoke checks**; curated `gesture_qa_bundle_g9` includes these. **Target only:** focused 11 + old focused 10, curated **713**, smoke **706**, desktop build. **Actual tests on owner Windows: PENDING**. No live camera/mic/input test was run by this implementation.
- **Known risks:** Windows `.NET` build/WinForms visual layout cannot be verified here; test Settings visual with camera OFF and save/reopen before new features. Real G17 input safety and provider `model=gemma3:4b` discrepancy stay separate.
- **Resume:** run [G19.1.2 QA](C16_G192_VERTICAL_DEADZONE_QA_20261127.md), then G18 pose catalog and G19 custom mapping editor. No full G19 acceptance yet. Preserve user untracked files/backups.
- **Updated:** `README.md`, `PROJECT_STATUS.md`, G17–G25 roadmap, G19.1.1 QA, G19.1.2 QA, this tracker.



### 2026-11-27 — G16 Windows owner logs received

- **Branch / basis:** `feature/c16-g16-capri-unified-voice-chat-gesture`; source unchanged by documentation.
- **Offline:** `test_c16_g16_unified_voice_gesture_source_contract.py` **5/5 PASS**; `gesture_qa_bundle_g9 --offline` **617/617 PASS**, reported camera OFF, cursor moves 0, cloud OFF.
- **Desktop smoke/build:** **653/653 PASS**, .NET build success with old CS0649 warning.
- **Native voice:** manual F9 -> Whisper transcription `Hello.` -> AI response -> Supertonic output completed; only one observed session.
- **Native gesture + concurrent voice:** **NOT PROVIDED**; stop conditions & pointer reliability unproven. Do not mark G17 or camera+mic interaction as accepted.
- **Open:** previous G14.4 errors; separate provider routing discrepancy.
- **Updated docs:** G16 QA, PROJECT_STATUS and G17–G25 roadmap.
- **Resume:** G17 pointer/scroll reason-coded audit, not keyboard/mic injection.

### 2026-11-27 — G17–G25 plan expanded with camera preview / confirmation / Night City

- **Branch / parent:** `feature/c16-g17-gesture-custom-actions-roadmap` based on G16.
- **Scope:** docs-only design acceptance target: Preview ON/OFF, selectable on-screen corner or custom draggable placement, small/medium/large/custom display size, local status overlay, themed local preview, `Mulai Gesture` typed permission, popup shared by Settings and Capri `/`.
- **Source runtime changed:** **NONE**. In current G15/G16, OpenCV camera preview is always shown and G15 consent is still active.
- **Tests:** none required for documentation-only change. No new source tests executed.
- **Milestone status:** G17–G25 **PLANNED**, not implemented; owner acceptance pending.
- **Resume:** create a focused G17 reliability implementation branch from G16, run owner-verified offline QA, then collect careful native evidence before OS action expansion. Keep this tracker up to date on each successive branch.

### 2026-11-27 — G17.1 pointer readback/scroll reliability implementation (WINDOWS QA PENDING)

- **Branch / parent:** `feature/c16-g17-1-pointer-scroll-diagnostics` dari `feature/c16-g17-gesture-custom-actions-roadmap`; G16 accepted baseline tetap pada branch sebelumnya dan belum diubah.
- **Source selesai:** `gesture_three_modes_g14.py` OS readback sync ≤6px, SetCursorPos no-retry fail-closed, pembedaan invalid cursor/takeover; fist threshold 0.018→0.014, axis dominance 1.20→1.10, diagonals ambiguous remain idle. `gesture_runtime_g14.py` emits only sanitized bounded counters; `CapriGestureAuditPolicy.cs` and `CapriGestureProcess.cs` decode them to OFF status; `SettingsForm.cs` adds themed legend.
- **Tests ditulis (belum dieksekusi owner):** **11** mock-only Python assertions (`test_c16_g171_cursor_scroll_audit.py`), fixed curated aggregate target **628**, six .NET smoke audit checks bringing target to **659**, .NET build expected. **Actual observed G17.1: PENDING; do not mark PASS.**
- **Native camera/cursor/scroll, F12, hold-release:** **PENDING**. No auto-camera, no new gesture remap, new consent, shortcut, Mic hold, UI preview controls.
- **Safety unchanged:** 6px physical takeover guard, F12, input lease/lock, fail-closed Windows denial, 15s held mouse, 10min session, scroll 85ms min/100 max, separate human typed consent. Cloud remains OFF; no frame, coordinates or private information published.
- **Known issues:** previous `cursor_move_failed`/takeover not confirmed fixed; low-speed user-perceived smoothness and actual app wheel responsiveness need native acceptance. Keep G16 provider routing discrepancy separate.
- **Checkpoint:** NONE until owner confirms G17 native device acceptance.
- **Next:** run the exact tests and optional native scenario from [G17.1 QA](C16_G171_CURSOR_SCROLL_RELIABILITY_QA_20261127.md). If failed, fix G17.1. If all pass and physical input accepted, take checkpoint and continue G18 classifier; otherwise proceed only with mock-safe work.
- **Docs updated:** G17.1 QA, this tracker, PROJECT_STATUS, README. No local untracked files modified by GitHub commits.

### 2026-11-27 — G17.1 owner Windows PASS offline, native STARTING failure (reported)

- **Actual branch:** `feature/c16-g17-1-pointer-scroll-diagnostics` tracking origin. Owner preserved all local untracked items listed in their `git status` and fetched/switch branch without reset/clean.
- **Verified real Windows offline:** G17.1 focused **11 tests PASS** (0.002s), curated gesture **628/628 PASS** with camera OFF, desktop smoke **659 checks / 0 failures**, `dotnet build` PASS (preexisting `CS0649`). The `camera_active` lines appearing inside the fake-only offline suite are **not** real camera activations.
- **Native GUI finding:** `.\\Start-Capri-Full.cmd` reached `Siap menerima input F9`. In Night City Capri Settings the user pressed START after one-session consent, then UI remained `STARTING · Izin terkirim; kamera hanya untuk sesi ini`. After pressing STOP/RELEASE, gesture appeared to begin but stopped immediately. No successful native cursor/scroll session; G17.1 not accepted for native.
- **Source-level issue discovered:** redirected `input(prompt)` in Python could concatenate the first `[C16-G15] camera_active` line with the consent prompt, while WinForms only matches exact lines; this can hide camera status. Also stop was not checked consistently before the slow tracker/camera startup stages. Exact root cause of *all* delay remains unconfirmed without child phases.
- **Separate:** Launcher observed `model=gemma3:4b` (not target Groq companion); not identified as gesture cause.
- **Checkpoint:** NONE; native G17 not accepted. Next: G17.2 start/stop fix and native rerun, not G18.

### 2026-11-27 — G17.2 startup stages, typed-consent stdout and Stop race fix (WINDOWS QA PENDING)

- **Branch / parent:** `feature/c16-g17-2-startup-stop-lifecycle` from G17.1. Do not reset G16, erase untracked files or force-push.
- **Implemented:** G15-only fixed phase markers and elapsed UI, line-delimited `input()` permission handshake (same G15 manually typed phrase), C# whitelist decoder and `stop_at=` diagnostic, Stop checks before model/imports/HandLandmarker and before/after VideoCapture plus before center; cleanup on cooperative stop. Do not claim a real loading-speed optimization.
- **Safety unchanged:** explicit typed per-session permission, F12, STOP, no process Kill that could strand held mouse, local-only camera, cursor safety, G17.1 offline actions, one managed Capri Mic, no AI approval.
- **New tests (code written, not owner-run):** **8** new fake-only G17.2 Python, curated total **636**, desktop smoke +8 -> **667** checks, .NET build. Existing G15 early-stop test changed to assert NO camera opened.
- **Native acceptance:** **PENDING**. If STOP is received before camera open, no future camera window should appear. STOP during uninterruptible native camera-open call may be cleaned after the OS call returns; do not claim literal instant cancellation.
- **Checkpoint:** NONE. **Resume:** run [G17.2 QA](C16_G172_GESTURE_STARTUP_STOP_LIFECYCLE_QA_20261127.md). If startup remains blocked, capture last visible phase + elapsed, reason `OFF · ... stop_at=<phase>` and any audit counters, then investigate exactly that stage before continuing to G18.
- **Docs:** this tracker, PROJECT_STATUS, G17.2 QA and README.

### 2026-11-27 — G17.2 native import hang + count mismatch (owner actual Windows evidence)

- **Branch:** `feature/c16-g17-2-startup-stop-lifecycle`; no destructive reset, untracked files still present.
- **Focused Python:** `test_c16_g172_startup_stop_lifecycle.py` **14 tests PASS**, but **6 imported G14 fixture tests** were collected in addition to 8 intended G17.2 tests. Curated bundle **FAILED** `observed=14 expected=8`, failures=0/errors=0, so **636/636 PASS was NOT observed**.
- **Desktop smoke/build:** **667 checks/0 failures PASS**; .NET build PASS with legacy `CS0649`.
- **Real Capri gesture:** status `STARTING · Memuat OpenCV / MediaPipe · 189s · Masih memuat; STOP dapat membatalkan` after three minutes; NO camera/ACTIVE/cursor/scroll demonstrated. This narrows stall to combined import stage, not specifically OpenCV or MediaPipe.
- **Voice:** launcher reached `Siap menerima input F9`; Groq-vs-legacy model mismatch remains separately tracked.
- **Status:** native G17 BLOCKED; no checkpoint and do not proceed to G18.

### 2026-11-27 — G17.3 isolated dependency diagnostics (source committed; native Windows PENDING)

- **Branch:** `feature/c16-g17-3-import-hang-diagnostics` from G17.2; preserves G16/G17.1/G17.2.
- **Implemented:** G17.2 unittest imports G14 mock **module** to prevent extra test-class discovery; more granular `cv2` vs `mediapipe` phases in Python+Night City status; `_abort_requested` between imports; independent offline-only Python import probe via the gesture venv with a separate subprocess and **30s timeout per module**, no camera/input/cloud.
- **New tests:** G17.2 should now discover **8** (rather than 14), G17.3 adds **10** fake-only tests, total curated **646**, desktop smoke target **671**. **Actual G17.3 Windows results PENDING**, do not mark target counts PASS.
- **Privacy/permissions:** no device access by probe, subprocess stdout/stderr discarded, no pip install/repair, G15 exact manual consent and F12 untouched, no live gesture auto-start. No owner files removed.
- **Next safe command:** checkout G17.3 and run offline tests (see [G17.3 QA](C16_G173_DEPENDENCY_IMPORT_HANG_QA_20261127.md)); then `& ".\\workspace\\.venv-gesture\\Scripts\\python.exe" -m satou.control.gesture_dependency_probe_g173 --offline-import-check`. If a module returns `timeout` or `import_failed`, audit only that dependency before native gesture retest.
- **Checkpoint:** NONE; native G17 still blocked.

### 2026-11-27 — G17.3 owner Windows offline PASS; gesture native still BLOCKED

- **Branch:** `feature/c16-g17-3-import-hang-diagnostics` checked out successfully; owner untracked backups/files untouched.
- **Observed offline tests:** G17.2 focused **8/8 PASS**, G17.3 focused **10/10 PASS**, curated gesture **646/646 PASS** (camera OFF/cursor_moves 0/cloud OFF), smoke **671 checks, 0 failures**, `.NET build` succeeded (old CS0649 only).
- **Gesture Python:** `workspace/.venv-gesture/Scripts/python.exe` version **3.12.4**. G17.3 standalone probe reported `cv2=ready`, `mediapipe=ready`, `result=ready`. These were separate `-I` subprocesses without voice workload.
- **Real Capri:** `.\\Start-Capri-Full.cmd` reaches managed voice ready. User reports **"Masih tidak bisa start"**. This upload did **not** include the newest gesture window's exact phase, OFF reason or native camera evidence. The previous 189-second combined import stall was on G17.2; do not misattribute that exact phase/timing to G17.3.
- **Acceptance:** G17.3 OFFLINE PASS, **native gesture BLOCKED**, no safe G17 checkpoint.
- **Next:** G17.4 bounded offline import matrix before any more native gesture starts.

### 2026-11-27 — G17.4 combined import/environment matrix (source committed; Windows PENDING)

- **Branch:** `feature/c16-g17-4-startup-import-matrix` from G17.3. No production gesture, voice, consent or Night City UI behavior modified.
- **New capability:** `satou.control.gesture_startup_matrix_g174 --offline-matrix`: three bounded (45s per scenario) subprocess import checks using the gesture Python: `isolated_pair` (`-I` cv2 then mediapipe), `normal_pair` (ordinary combined import), `runtime_pair` (Satou gesture runtime module import then cv2 then mediapipe). No hardware, mouse, mic, cloud, or arbitrary input. Only fixed status + last stage exposed.
- **Tests:** 9 mock-only tests added; curated offline target **655**, desktop smoke unchanged **671**. **Windows G17.4 PENDING**, no claim PASS.
- **Next command:** after checkout/test gate, `& ".\\workspace\\.venv-gesture\\Scripts\\python.exe" -m satou.control.gesture_startup_matrix_g174 --offline-matrix`. If all ready while Capri voice OFF, rerun same offline matrix with voice ready **without activating gesture**. See [G17.4 QA](C16_G174_GESTURE_IMPORT_MATRIX_QA_20261127.md).
- **Privacy/rollback:** no source replaces venv packages, no camera or cursor commands, no force-kill gesture sessions, no destructive Git operations. Native G17 still blocked; future pose/mapping changes deferred.

### 2026-11-27 — G17.4 actual Windows import-matrix PASS (owner evidence)

- **Branch:** `feature/c16-g17-4-startup-import-matrix` fetched/tracked; old G17.3 untracked owner files remain unmodified.
- **Focused tests:** **9/9 PASS** G17.4.
- **Curated offline:** **655/655 PASS** (camera OFF/cursor moves 0/cloud OFF).
- **Gesture Python `workspace/.venv-gesture/Scripts/python.exe`:** `isolated_pair=ready`, `normal_pair=ready`, `runtime_pair=ready`, each `last_stage=mediapipe_ready`, so imports succeed even after Satou gesture runtime preloading in the offline probe.
- **Not tested in this log:** G17.4 native camera/ACTIVE, HandLandmarker.create_from_options, actual cursor/scroll. Desktop smoke 671 previously observed in G17.3; not rerun with this latest G17.4 log.
- **Acceptance:** G17.4 *offline import* PASS, native **BLOCKED**. Do not claim 189s G17.2 status is current G17.4 phase.

### 2026-11-27 — G17.5 actual model initialization preflight (source implemented; owner QA pending)

- **Branch:** `feature/c16-g17-5-landmarker-preflight`, based on G17.4. No change to Capri runtime, voice/Chat, gesture permission, camera or UI.
- **Implemented:** `gesture_landmarker_preflight_g175 --offline-landmarker` uses the gesture Python in one bounded 60s child to load the same fixed local hand_landmarker.task model and instantiate/close MediaPipe Tasks HandLandmarker with VIDEO/2 hands. Fixed stage/result tokens, no webcam, synthetic input, microphone or cloud. Timeout kills *only* this diagnostic subprocess, never a live gesture child.
- **Test targets only:** 9 new fake-only checks, **664 curated offline**, desktop smoke remains 671. **G17.5 Windows tests PENDING**.
- **If preflight fails:** no real Start Gesture; use last_stage to separate model invalidity, graph initialization and import. If succeeds with voice off, rerun once while Capri Voice ready but gesture still OFF; then report new exact Settings STARTING phase if native gesture remains blocked.
- **Next read:** [G17.5 QA](C16_G175_LANDMARKER_PREFLIGHT_QA_20261127.md). **No checkpoint**, G17 native still BLOCKED.

### 2026-11-27 — G17.5 owner Windows PASS offline, native Capri OpenCV phase blocked

- **Owner branch:** `feature/c16-g17-5-landmarker-preflight` from G17.4. Untracked local files/backups remain present, not deleted/reset.
- **Observed:** G17.5 focused `test_c16_g175_landmarker_preflight.py` **9/9 PASS**, curated offline **664/664 PASS** (camera OFF/cursor_moves 0/cloud OFF), desktop smoke **671 checks/0 failures PASS**, `.NET build` succeeded from launcher with old CS0649.
- **Actual gesture-venv HandLandmarker model:** `result=ready; last_stage=landmarker_closed` with camera OFF. This proves standalone VIDEO/2-hands task initialization outside full Capri, not a managed voice child or real camera.
- **Real Capri:** `.\\Start-Capri-Full.cmd` reached Voice F9 ready, but Settings image reads **`STARTING · Mengimpor OpenCV (cv2) · 89s`**. Time is cumulative since child start; do not claim direct OpenCV import consumed exactly 89s. No CAMERA ON/ACTIVE or cursor/scroll acceptance.
- **Scope of mismatch:** PowerShell child differs from actual voice→WinForms→gesture env/stdio, G15 stdin listener and desktop input lock. No confirmed singular root cause. **Native G17 BLOCKED**.
- **Checkpoint:** NONE.

### 2026-11-27 — G17.6 managed startup parity doctor in Night City (CODE COMMITTED, WINDOWS QA PENDING)

- **Branch:** `feature/c16-g17-6-managed-startup-audit` based on G17.5, no destructive operations.
- **Source:** new Python `gesture_launch_parity_g176.py` requires fixed **nonconsent** `AUDIT STARTUP G176` token; no camera/frame/mouse/mic/cloud, loads G14+cv2+mediapipe and creates/closes same model task. New C# `CapriGestureStartupDoctor` launches it from **actual Capri WinForms** with same interpreter/working directory/redirected stdin/stdout/parent environment as live gesture. Includes fixed stage grammar, timeout **60s**, sanitary 8-bit env *presence* fingerprint (no values), cancellation and safe diagnostic-only process cleanup. `CapriGestureProcess`, `SettingsForm` and `AvatarForm` route a themed **DIAGNOSA STARTUP · TANPA KAMERA** action. Start is blocked while doctor runs; Stop cancels doctor without killing real gesture.
- **Targets (NOT actual results):** **10** Python fake-only focused cases, **674** curated gesture offline, **682** desktop smoke, .NET build. No native G17.6 doctor result until owner sends one.
- **Safety:** G15 typed per-session approval and F12 unchanged, no additional camera authorization, input lock retained for real gesture; diagnostic-only child may be terminated on timeout (do not copy this to live gesture).
- **Next:** [G17.6 full audit](C16_G176_FULL_GESTURE_STARTUP_AUDIT_20261127.md): run tests; launch full Capri Voice, leave Gesture OFF, press **DIAGNOSA STARTUP · TANPA KAMERA** once, report `OFF · DIAG <result> | last_stage=<phase> | env_flags=<8-bit-or-unknown> | camera=OFF`. If doctor times out, investigate parent env/stdio/voice interaction. If doctor is ready but Start fails, focus on G15 stop listener, lock/timing and true camera stage. **Do not claim native acceptance yet.**
- **Checkpoint:** NONE; G18–G25 remain planned.

### 2026-11-27 — G17.6 actual Windows PASS + managed no-camera doctor ready

- **Owner branch:** `feature/c16-g17-6-managed-startup-audit`, untracked local files/backups remained intact.
- **Verified tests/build:** G17.6 focused **10/10 PASS**, curated **674/674 PASS** (camera OFF/cursor moves 0/cloud OFF), desktop smoke **682 checks/0 failures PASS**, .NET build PASS with old CS0649 warning.
- **Actual managed Capri:** `.\\Start-Capri-Full.cmd` reached F9 Voice ready; Settings → Gesture Control → **DIAGNOSA STARTUP · TANPA KAMERA** returned **`OFF · DIAG ready | last_stage=landmarker_closed | env_flags=00000000 | camera=OFF`** (screenshot). Child launched from live WinForms while voice active; local venv, stdout/stdin, OpenCV, MediaPipe and model Tasks completed without camera. The eight flags are presence-only, not secrets.
- **Native acceptance:** NO camera start/gesture input from G17.6; last prior G17.5 actual G15 stuck at `Mengimpor OpenCV (cv2) · 89s`. Source showed elapsed time was since process launch, not per import.
- **Checkpoint:** G17.6 *diagnostic* PASS only; **G17 native BLOCKED**.

### 2026-11-27 — G17.7 compare G15 lock/thread with same no-camera process (implemented, Windows QA PENDING)

- **Branch:** `feature/c16-g17-7-g15-lock-thread-isolation` from G17.6; preserve G16 Night City Chat/Voice/F9 and G15 consent/F12/safety.
- **Added:** `--offline-g15-lock-parity` doctor mode requiring internal `AUDIT STARTUP G176` (not G15 permission) and replicating **stdin STOP daemon thread**, **cooperative Windows input lock**, and unsuppressed G15 stdout during library imports while remaining strictly camera/mouse/mic/cloud OFF.
- **Night City UI:** separate **DIAGNOSA G15 · LOCK/STOP · TANPA KAMERA** button; status `OFF · DIAG G15 <result> | last_stage=<phase> | env_flags=<8bits> | camera=OFF`; 60s diagnostic-only limit, no overlapping real gesture session, Stop can cancel.
- **Status accuracy:** original G15 `STARTING` clock previously showed total process age; it now resets on each exact Python phase marker. Value on `Mengimpor OpenCV` therefore denotes **time in that stage**, not total startup time.
- **New tests:** **8** synthetic fake-only, curated target **682** (G17.6 actual was 674), desktop smoke **686** (G17.6 actual 682); all **G17.7 Windows PENDING**. No native G17 checkpoint.
- **Next:** [G17.7 QA](C16_G177_G15_LOCK_STOP_PARITY_QA_20261127.md) and run the new doctor **without starting a real camera session**, then use its fixed phase result to choose narrow repair.

### 2026-11-27 — G17.7 actual Windows offline PASS, managed G15 parity OpenCV TIMEOUT

- **Branch:** `feature/c16-g17-7-g15-lock-thread-isolation` correctly tracked, user untracked files/backups untouched. Another similarly named remote branch exists; the owner used exactly `feature/c16-g17-7-g15-lock-thread-isolation`.
- **Verified:** **8/8** focused G17.7 mock-only PASS, curated gesture **682/682 PASS** camera OFF/cursor moves 0/cloud OFF, desktop smoke **686 checks/0 failures**, .NET build PASS with existing CS0649 only.
- **Actual Capri managed G15 parity:** Settings screenshot `OFF · DIAG G15 timeout | last_stage=opencv_loading | env_flags=00000000 | camera=OFF` after 60s. **No camera or input used**. G17.6 no-thread/no-lock/suppressed-stdout managed doctor was READY. G17.7 adds three conditions together, so **individual cause unproven** (STOP reader vs cooperative input lock vs unsuppressed Python stdout).
- **Checkpoint:** Native G17 remains **BLOCKED**, not accepted.

### 2026-11-27 — G17.8 production startup reorder (code committed, Windows tests PENDING)

- **Branch:** `feature/c16-g17-8-prelock-native-import` from exact G17.7. **Actual runtime change**, not another diagnostic-only button.
- **After exact typed G15 consent**, G15 main thread imports cv2 then mediapipe **before** creating stdin STOP-reader daemon or acquiring the cooperative desktop input lock. While importing, redirect only Python stdout/stderr to devnull (matching proven successful G17.6 doctor) and report fixed progress phase markers. Cached module objects are passed to real `run_g14`; no re-import. Wrong consent, CLI validation errors, and dependency import failure all fail closed with camera OFF/input OFF.
- **STOP safety:** input pipe queues STOP during native import; after import, STOP listener starts, consumes queued STOP and has a bounded 50ms head start before any input lock is acquired. `run_g14` retains stop checks before camera, F12 and release/hold/session limits. Native import cannot be interrupted instantaneously; no forced kill of actual gesture process.
- **UI:** Night City fixed statuses for preloading OpenCV/MediaPipe, completed imports, STOP listener and sanitized failure. Existing per-stage elapsed clock stays.
- **Tests/QA targets ONLY:** **10** new Python fake-only, **692** curated offline, **691** smoke and .NET build. None yet owner-run on G17.8. Existing G15/G17.2 main mocks updated to prevent actual native imports.
- **Next:** [G17.8 QA and owner commands](C16_G178_PRELOCK_NATIVE_IMPORT_FIX_QA_20261127.md). If offline tests PASS, attempt one explicitly consented G15 native session in Notepad with holds OFF and F12 ready; record CAMERA ON/ACTIVE, cursor/scroll and Stop. No G17 checkpoint before full native acceptance.

### 2026-11-27 — G17.8 owner-reported REAL gesture startup working; G17.8.1 QA-only hotfix

- **Actual owner report:** `saya test sudah bisa berjalan gesturnya` after checking out G17.8. **Keep the working consent-first native preloading fix** as baseline; do not revert it to G17.7.
- **Screenshot caveat:** the attached Settings image still displays `OFF · DIAG G15 timeout | last_stage=opencv_loading | env_flags=00000000 | camera=OFF` from a **diagnostic**; it does not establish the outcome of the owner-described subsequent real G17.8 Start. The uploaded terminal log stops after full Capri Voice reports F9 ready. **Full actual CAMERA ON/ACTIVE, cursor movement, scroll and F12/Stop are not individually evidenced.** Mark startup working per owner, not blanket G17 completed.
- **Windows observed:** focused G17.8 **10 tests, 6 OK + 4 ERROR**; curated G17.8 suite **FAIL** on the same four errors (do not mark 692/692 PASS); desktop smoke **691 checks/0 failures PASS**; .NET build PASS with old CS0649 warning. Untracked owner backups/files untouched.
- **Root cause of four errors:** tests patched `satou.control.gesture_runtime_g14.importlib.import_module`, which monkeypatches process-global `importlib.import_module` needed by later `unittest.mock.patch` resolution. Errors were raised during test fixture setup (`AttributeError`, `KeyError('satou')`, synthetic `OSError`), not by real OpenCV.
- **G17.8.1 branch:** `feature/c16-g17-8-1-qa-stability-checkpoint`. Changes only `tests/test_c16_g178_prelock_native_import.py` to use dependency injection into `_capri_preload_dependencies(..., importer=...)` for four cases, **preserving production runtime/permissions/UI unchanged**. New focused Windows **10/10**, curated **692/692** are **PENDING**, not claimed PASS.
- **Safety/status:** Need separate confirmation of slow cursor/scroll (cursor remains still), F12/Stop and no stuck mouse holds before accepting full G17. G18–G25 planned only. See [G17.8.1 owner acceptance and test QA](C16_G1781_OWNER_STARTUP_ACCEPTANCE_QA_20261127.md). **Resume from G17.8.1**.

### 2026-11-27 — G17.8.1 owner tests PASS; owner reorders G17 physical action QA

- **Owner tested** `feature/c16-g17-8-1-qa-stability-checkpoint`: G17.8 focused Python **10/10 PASS**; curated gesture **692/692 PASS**, camera OFF/cursor moves 0/cloud OFF. G17.8.1 four importlib mock fixture errors are thus resolved. Previous owner-run G17.8 desktop smoke **691/0 PASS**, .NET build passed with old CS0649.
- **Owner requests:** defer detailed *physical* scroll/click/drag tests until custom gesture mapping editor is available. Do **not** remove failsafe test gate; F12, Stop and release remain required before G21 can be accepted.
- **Owner feedback:** native G17.8 gesture startup previously worked, do not revert the production prelock-native import ordering.

### 2026-11-27 — G19.1 adjustable thumb deadzone with Night City static hand diagram (CODE COMMITTED; WINDOWS PENDING)

- **Branch:** `feature/c16-g19-1-deadzone-hand-visual` from verified G17.8.1.
- **Implementation:** existing Capri-only local **ThumbDeadzonePercent** extended from 80–120% to **60–140%**, retaining default **100%** and migrated JSON support. Matching Python G15 CLI validation, thumb classification and local camera polygon width updated. No new consent, OS input or camera effect from Save.
- **Night City UI:** Settings → CAPRI AVATAR → Gesture Control has **HAND VISUALIZER // AREA DEADZONE (KAMERA OFF)** showing a **stylized hand and cyan palm area** whose width/relative span label updates instantly when thumb-zone spinner changes. Static GDI+ schematic only, no live camera; Save applies next approved session. Clarifies this zone suppresses false thumb extension; it is *not* cursor motion deadzone.
- **Validation targets only:** **10** new Python fake tests, curated **702** offline; **6** new desktop smoke checks for **697** total; .NET build; visual owner acceptance camera OFF. **G19.1 Windows results PENDING.**
- **Next:** [G19.1 QA](C16_G191_DEADZONE_HAND_VISUAL_QA_20261127.md); after pass, implement G18 extended pose classification and G19 mapping profiles/editor, then test scroll/hold with chosen poses, F12/Stop and safe release.

### 2026-11-27 — G19.1 actual Windows Python PASS; .NET build blocked by WFO1000

- **Owner branch:** `feature/c16-g19-1-deadzone-hand-visual` fetched and checked out; existing unrelated untracked files/backups intact.
- **Actually PASS:** G19.1 Python focused **10/10**, curated gesture **702/702** camera OFF/cursor_moves 0/cloud OFF.
- **Actually FAIL:** Desktop smoke never started: compile **WFO1000** `CapriGestureDeadzonePreview.cs(60,18)`, property `DeadzonePercent` lacks required designer serialization policy. Desktop .NET build hit **same WFO1000**, plus preexisting CS0649. Previous **697 smoke target was not met**.
- **G19.1.1 fix:** `feature/c16-g19-1-1-winforms-serialization-fix` created from G19.1. Add `System.ComponentModel` import and **`[DesignerSerializationVisibility(DesignerSerializationVisibility.Hidden)]`** to the runtime-only deadzone property; add **1** smoke contract for the attribute; no runtime geometry, mapping, camera, startup, voice or input changes.
- **Pending owner validation:** rerun focused 10, curated 702, desktop **698** smoke, .NET build, then Night City hand visual display with camera OFF. **Do not claim build PASS until Windows result arrives.** [Detailed WFO1000 QA](C16_G1911_WFO1000_WINFORMS_FIX_QA_20261127.md).
- **Test order:** scroll/click/drag physical tests remain deferred until custom pose/action mapping. F12/Stop safety remains release gate.

## 5. Safe read-only operator commands

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g19-1-1-winforms-serialization-fix
# If a local tracking branch exists:
# git switch feature/c16-g19-1-1-winforms-serialization-fix

# No camera/desktop input:
python -m unittest discover -s tests -p "test_c16_g191_deadzone_visual_contract.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
```

**Do not start a real camera or OS gesture session during these offline checks.** Existing `.env.backup`, untracked items, custom asset packs, models, virtual environments and other local files belong to the owner and must remain untouched.
