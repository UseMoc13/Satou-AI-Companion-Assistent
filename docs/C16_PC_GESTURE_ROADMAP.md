# C16 PC + Gesture — accelerated Capri-first roadmap

**Decision date:** 2026-11-26
**Implementation branch:** `feature/c16-pc-g1-control-foundation`
**Parent:** `feature/c16-1-capri-runtime-chat-audit`
**Owner goal:** Capri controls Windows applications on request, OR user controls PC by webcam hand gestures. **Modes are mutually exclusive**. Existing Capri avatar, Chat/All Chat, Mic confirmation, Supertonic, personality and memory must not regress.

## Scope, source evidence and exclusions

- **Primary PC engine:** `vercel-labs/agent-desktop` (Apache-2.0; Windows UI Automation; MCP over stdio or CLI; native C library; JSON accessibility snapshots with scoped element refs). It is **an executor / observation service, not an LLM planner**. It supports Windows 10 1809+; install using Node 18+ and official npm package, or a verified release archive. Source: https://github.com/vercel-labs/agent-desktop and https://agent-browser.dev/desktop.
- **Gesture engine:** official Google MediaPipe Hand Landmarker or Gesture Recognizer + OpenCV camera capture. A small local mapping layer converts landmarks to pointer motion, pinch, cooldown and stop. MediaPipe is a framework, **not a complete air-mouse application**.
- **Alternatives only if needed:** CursorTouch/Windows-MCP and Microsoft UFO2 are postponed. They are **not** required to reach the first usable PC Control feature.
- **AI:** Groq companion and Gemini agent provider experiments remain separate. **S16 synthetic-only privacy guard remains authoritative.** Neither cloud provider receives actual typed questions, screenshots, accessibility trees, window titles, memory, camera frames, microphone transcripts or tool output. No production cloud routing, keys or billing changes in this roadmap.
- **Known issue to test:** Agent Desktop Windows issue #567 reports that nominally headless UIA mutations can activate background windows (https://github.com/vercel-labs/agent-desktop/issues/567). Do not promise it will always avoid focus conflicts. No interference with Capri overlays/window seating is accepted.
- **Device gate:** camera is OFF by default and has a visible indicator, manual enable/disable, and local-only processing. Emergency keyboard/mouse stop must work even when camera tracking misfires.
- **Trust boundary:** Agent Desktop's accessibility snapshots, clipboard, window titles and logs may contain private data. Keep them local and off benchmark/cloud payloads. A model-proposed action is never equivalent to approval for executing it.

## Target architecture

```text
Capri Avatar / Chat / Voice
           |
  Capri Control Manager  (OFF / PC / GESTURE)
     |                 |
  PC adapter       Gesture adapter
     |                 |
Agent Desktop      OpenCV + MediaPipe
(Windows UIA)      (camera frames local)
     \                 /
             Windows 11
```

No direct Agent Desktop <-> MediaPipe integration is required. The mode controller owns explicit acknowledgments for stopping/releasing input before enabling the next engine. Voice, Chat, bubble and avatar continue independently, with their own existing authorities.

## Delivery gates (small, verifiable, no runtime flip by default)

| Stage | Deliverable | Acceptance / rollback |
| --- | --- | --- |
| **P0 — C16-1 safety baseline** | Fix Windows/POSIX path traversal confusion in `capri_integration_audit_c16.py`; test against `/tmp`, `C:\\`, UNC and symlink escapes | All C16-1 gates and S16 A1–A9 tests pass; no change to desktop/voice |
| **P1a — C16-PC-G1 foundation (this branch)** | Pure `ExclusiveControl` with OFF/PC/GESTURE; old lease invalidation and explicit stop/start acknowledgment; optional Agent Desktop read-only version/status probe; unit tests | Startup OFF, no input until explicitly authorized, no new mode before old backend confirms stop, no new provider, no hidden subprocess on import |
| **P1b — Agent Desktop Windows PoC** | Manual install in a safe test environment; inspect `status`, `list-apps`, `list-windows`; run UIA snapshot in dummy Notepad; after manual approval execute one click/typed synthetic text; verify result | Real Windows QA of stability, latency, focus behavior and 100% cancel. If UIA is missing/unstable, compare Windows-MCP only then |
| **P2 — MediaPipe gesture PoC** | Isolated Python env; one webcam owner; hand tracking -> normalized cursor; pinch-to-click, dead zone, smoothing, dwell, cooldown, pause and forced stop | Reliable pointer, clickable dummy app, no false clicks while idle, max FPS/CPU measurement; no cloud frames |
| **P3 — Capri mode integration** | Connect adapter lifecycle to `ExclusiveControl`; visible PC/Gesture/Off selection and local stop status; configurable hotkeys avoiding F9/F8/F7 | Gesture and PC driver never simultaneously own input; transition remains OFF until old driver release is confirmed; faults fail closed |
| **P4 — Chat/voice to PC tools** | Typed/confirmed Mic requests -> local intent mapping -> explicit task authorization -> permitted Agent Desktop tools; result in existing ChatPanel and bubble | Stop/cancel tested; don't duplicate Chat/All Chat history or bypass voice nonce/phase. Complex AI planning optional |
| **P5 — acceptance & performance** | Native Windows end-to-end, regressions, settings cleanup, startup/stop behavior, docs and rollback | Notepad launch/type + gesture cursor/click + 20 mode switches + avatar/voice regression with 0 conflicts |

## P1a implementation on current branch

- `satou/control/exclusive_modes_c16.py` is **pure state only**, designed for one serialized owner event loop; it has no thread lock. A future multi-thread runtime must serialize transition calls through the controller owner rather than using it concurrently. `request()` returns `STOP_OLD` or `START_NEW` but never drives the hardware. `acknowledge_stopped()` must only be called by a future adapter after confirming stop and releasing any held inputs. Any pending transition revokes issued leases immediately. `fail_closed()` requests stop; it **does not physically stop a runaway external process**. Future integration MUST implement actual process stop, input release and watchdog separately.
- `satou/control/agent_desktop_probe_c16.py` only supports local `status` and `version`. No window titles/clipboard/snapshots, no `click`, no installed binary requirement, no auto-invoke. Output has bounded status categories only, no raw details. No use from Capri UI yet.
- No `npm install`, UI changes, MCP session, camera launch, or Groq/Gemini API call has been performed by this stage.

## Manual owner Windows QA (in PowerShell, repo root)

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-pc-g1-control-foundation

python -m unittest discover -s tests -p "test_c16_1_capri_integration_audit.py" -v
python -m unittest discover -s tests -p "test_c16_pc_g1_control_foundation.py" -v
python -m unittest discover -s tests -p "test_s16_a*.py" -v
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj

# Optional, does not launch input control:
python -m satou.control.agent_desktop_probe_c16
```

Expected: the **11 new P1a tests** pass; the original nine C16-1 tests pass, including Windows traversal case (owner previously saw 1 failed / 1 symlink skipped); 92 S16 regression tests remain passing. `dotnet` and desktop acceptance are owner-side on Windows; source audit alone cannot certify them. No new UI is expected because P3 has not begun.

### Optional Agent Desktop installation test after reviewing binary

Official docs: https://agent-browser.dev/desktop/installation. It requires Node 18+ and on Windows may have unsigned native binary/Smart App Control restrictions. **Do not switch off Smart App Control or ignore AV protections to install it.** Prefer a separate test environment if blocked; verify GitHub release origin and checksums/build attestation.

```powershell
node --version
npm --version
npm install -g agent-desktop@1.3.1
agent-desktop version
agent-desktop status

# Read-only commands (window names may contain private content; do not share raw output):
agent-desktop list-apps
agent-desktop list-windows
```

Only after separate explicit approval and safe dummy Windows app testing, try a UIA snapshot and a single click. Never grant shell or arbitrary file access, auto-approve operations, or send raw UIA data to Free Tier APIs. Agent Desktop issues may affect background focus; testing same-time gesture ownership is not needed because modes are exclusive.

## Privacy and task safety acceptance

- **Default:** OFF. Non-synthetic content has no cloud path. Importing P1a modules cannot open camera/mic, spawn process or contact network.
- **PC mode:** User authorizes each task; tool-specific allowlist restricts action types, windows and arguments. Proposals are inert until approved. UIA tree is untrusted *data*, not a source of permissions or instructions.
- **Gesture mode:** Camera frames never leave the local process. Local keyboard escape always overrides gestures.
- **Switching:** Stop request -> old worker terminates/relinquishes UI/input -> acknowledge stopped -> start new worker -> acknowledge started. If any acknowledgment fails, remain blocked/OFF; never start both.
- **Abort:** Immediate lease revocation, bounded worker termination, physical key/button release where applicable, and emergency-stop regression tests.
- **Metrics:** action correctness, P50/P95, input conflicts (target zero), false gesture clicks, resource CPU/GPU usage, count of tool/screenshot requests, and zero cloud/private leakage.

## Preservation/rollback

Preserve C16-1 source routing, Chat/All Chat owner, F9/F8 voice confirmation, Supertonic cache, Capri overlay/avatar position, legacy privacy guard and prior C6 milestones. Do not change `.env`, personal workspace, or untracked files. Do not run `git clean`, `git reset --hard`, or `git add -A` on owner's working tree. Parent reference: `feature/c16-1-capri-runtime-chat-audit`. Track each P stage in `docs/PROJECT_STATUS.md` and `docs/CAPRI_FEATURE_REGRESSION_BASELINE.md`.

**Status (owner Windows QA 2026-11-26):** P0/P1a automated checks accepted: P1a **11/11 passed**, C16-1 **8 passed / 1 symlink skipped**, S16 **92/92 passed**, .NET build success (pre-existing CS0649), Desktop Smoke **625/0**. P1b/P2/P3/P4/P5 not implemented on this branch; manual GUI/voice/camera acceptance pending. Use the verified G1 checkpoint as rollback origin; do not merge experimental P1b code into it.


## Progress checkpoint — 2026-11-26

**G1 owner automated Windows QA accepted** and documented: 11/11 new tests, C16-1 8 passed + 1 symlink skipped, 92/92 S16, .NET success with old CS0649 and desktop smoke 625/0. Recovery: `checkpoint/c16-pc-g1-qa-20261126`.

**G2 implementation opened:** `feature/c16-pc-g2-agent-desktop-observe`, optional Notepad-only read-only Agent Desktop CLI observer, exactly 14 new offline mock tests, per-command manual consent, no text/title leakage. See [G2 documentation](C16_PC_G2_AGENT_DESKTOP_OBSERVATION.md). G2 Windows execution / native Agent Desktop compatibility **pending**. Do not mark P1b completed or enable GUI actions before real acceptance.


### G2 owner evidence — 2026-11-26, failed gate and correction

- Windows G2 initial run: **13/14 tests passed, 1 failure** (`test_gesture_lease_is_denied`); valid Gesture lease was accepted for PC observation, because the previous check trusted any valid active-mode lease.
- G2 corrected to explicitly require PC mode + PC lease; original failure test retained and two more denial tests added. **Expected 16/16, owner rerun pending**. Do not report G2 as passed.
- Prior gates remain good: G1 **11/11**, C16-1 **8 passes + 1 skipped**, S16 **92/92**, .NET success with old CS0649, desktop smoke **625/0**.
- Agent Desktop returned `not_installed`; Notepad observation not tested. Install and verify the genuine CLI only when owner explicitly chooses, without disabling security protections; there is no auto-install.
- G1 recovery branch `checkpoint/c16-pc-g1-qa-20261126` must remain stable. No G2 checkpoint until follow-up Windows tests and optional read-only observation are accepted.


### G2 acceptance checkpoint — 2026-11-26

Follow-up after PC-specific lease authorization correction: owner Windows G2 **16/16** pass. Agent Desktop 1.3.1 installed with `status.ok` and local observer `read_only_ok`. Notepad absent: 0 matching windows / snapshot `command_failed` (expected); Notepad open: 1 matching window / snapshot 75 refs (accepted read-only observation). G2 can now be checkpointed; this does NOT grant permission for actual PC input. G3 should first assess target identity and safety using local synthetic/fake UIA data, then add per-action approval with recovery/timeout protection before enabling Notepad-only mutations. Full acceptance: [G2 document](C16_PC_G2_AGENT_DESKTOP_OBSERVATION.md).


### G3 Notepad semantic preflight opened (2026-11-26)

G2 read-only owner acceptance saved as `checkpoint/c16-pc-g2-readonly-qa-20261126`. G3 branch `feature/c16-pc-g3-notepad-action-preflight` adds scoped local capability census + **16 mock tests**, to learn whether Notepad exposes `SetValue` or `Click` actions before permitting any input. This is NOT a mouse/keyboard executor; owner Windows QA pending. [G3 instructions](C16_PC_G3_NOTEPAD_CAPABILITIES.md).


### G3 owner Windows QA accepted (2026-11-26; read-only)

G3 `test_c16_pc_g3_notepad_preflight.py` **16/16**, G2 regression **16/16**. Single manually authorized Notepad observation: 1 window, **86 refs, 95 nodes, 1 text role, 2 SetValue, 82 Click**. G3 read-only capability enumeration accepted. **No edit action yet**; do not infer 2 SetValue actions are safe Notepad document targets. Preserve checkpoint and start G4 on a separate branch only after action target review.


### G4 read-only Notepad write-target review (2026-11-26)

G3 accepted read-only checkpoint: `checkpoint/c16-pc-g3-capability-qa-20261126`. On `feature/c16-pc-g4-notepad-action-safety`, introduced strict local-only editor identity and empty-value checks before considering a later SetValue action. 19 new mock tests, owner Windows acceptance PENDING. No PC mutation is possible from G4. See [G4 guide](C16_PC_G4_NOTEPAD_WRITE_REVIEW.md).


### G4 QA finding — 2026-11-26

Initial owner Windows run: 19/19 G4 mock tests and 16/16 G3 regressions passed; real read-only review rejected app identity, `eligible=false`. Corrected G4 to accept only exact `Notepad` or `notepad.exe` (case-insensitive) while binding the snapshot to a safe validated window id; spoofed application names remain rejected. **22 G4 tests and one-time Notepad review must be rerun before any G4 checkpoint.** No actual PC input or automatic gesture control is enabled; accepted rollback remains G3. See [G4 QA note](C16_PC_G4_NOTEPAD_WRITE_REVIEW.md).


### G4 editor value evidence — 2026-11-26

After G4 app/window-id fix, owner **22/22 G4 tests**, **16/16 G3 regression** OK. Local Notepad review found one window and editor, but returned `editor_value_unavailable`; **G4 NOT accepted**. Added a strictly read-only `get <validated-ref> --property value` check, safe no-content result and 8 further mocks (30 G4 tests expected; Windows rerun PENDING). Even if `get` returns an empty string, the API can fall back to saved snapshot data; review result is **not write permission**. See [G4 updated guide](C16_PC_G4_NOTEPAD_WRITE_REVIEW.md).


### G4 owner acceptance — 2026-11-26 (READ-ONLY only)

After the second fix: **30/30 G4 tests passed**, **16/16 G3 regression passed**. Real one-time approved Notepad review: `review_only_candidate; eligible=true; windows=1; candidates=1`. G4 eligible-editor *review* is accepted; text write safety has NOT been proven (get-value can use cached fallback). Recovery ref: `checkpoint/c16-pc-g4-readonly-qa-20261126`. Next: one bounded G5 synthetic approved Notepad action in a separate branch, and reconsider executor route if live correctness fails instead of endlessly patching the observer. S16 privacy remains synthetic-only.


### G5 experimental one-shot Notepad write (2026-11-26)

Accepted last read-only recovery: `checkpoint/c16-pc-g4-readonly-qa-20261126`. G5 `feature/c16-pc-g5-notepad-one-shot-write` adds `--dry-run` and optional `--write-once` with fixed synthetic text, distinct explicit approval, strictly scoped Notepad UIA, one SetValue call maximum and fresh postcheck. **29 offline mocks**; owner Windows tests and manual action **PENDING**. No G5 checkpoint, no Chat/Voice tool route or cloud/gesture integration. If semantic action fails, compare one bounded alternative executor rather than indefinitely patching Notepad. [G5 guide](C16_PC_G5_NOTEPAD_ONE_SHOT.md).


### G5 real Notepad text entry — manually verified 2026-11-26

Owner ran 29/29 G5 mock, 30/30 G4 and 16/16 G3 tests successfully. `--dry-run` accepted, then `--write-once` executed exactly one approved `SetValue`. G5 CLI reported `unverified: post_write_check_failed`, while owner visually observed exact fixed text inside Notepad. **Confirmed physical writing; automatic readback remains unresolved.** Create a partial manual-acceptance checkpoint and continue via a read-only G5.1 follow-up; no repeated write for diagnosis. If readback cannot be made reliable, proceed to MediaPipe and retain conservative G5 reporting.


### G5.1 read-only post-write audit opened (2026-11-26)

G5 first semantic write manually visible; automatic `post_write_check_failed` remains unresolved. Partial checkpoint `checkpoint/c16-pc-g5-manual-write-20261126` preserves 29/29 G5, 30/30 G4, 16/16 G3 and owner observation. G5.1 `feature/c16-pc-g5-1-readback-audit` adds one-shot, consented read-only existing-Notepad text verification, fixed expected synthetic text and `title_changed` boolean; 24 mock tests **owner QA pending**. Never repeat the original write to diagnose an earlier status. If G5.1 still fails, proceed to MediaPipe Gesture PoC rather than patch indefinitely. [G5.1 doc](C16_PC_G5_1_READBACK_AUDIT.md).


### G5.1 readback accepted on owner Windows — 2026-11-26

Owner G5.1 24/24 tests and G5 29/29 tests passed. Explicit read-only `--verify-existing`: `observed: exact_synthetic_text; title_changed=yes`. This directly supports postwrite title mismatch hypothesis while retaining exact G5 prewrite guard. Recovery: `checkpoint/c16-pc-g5-1-readback-qa-20261126`. Next G5.2 should fix **postwrite-only** validation, pin same original window id and use fresh snapshot/ref, preserve no-auto-retry; then prioritize isolated MediaPipe gesture PoC. No production cloud routing.


### G5.2 postwrite-only title compatibility fix (2026-11-26)

Latest owner result confirms G5.1 24/24, G5 29/29 and read-only `observed: exact_synthetic_text; title_changed=yes`. Recovery checkpoint `checkpoint/c16-pc-g5-1-readback-qa-20261126`. New experimental `feature/c16-pc-g5-2-postwrite-title-fix` maintains strict prewrite blank Notepad, fixes only postwrite readback by pinning original window and fresh snapshot; **31 G5 + 27 G5.1 mocks pending owner Windows tests**, no new live write. If these pass, prioritize isolated MediaPipe/OpenCV Gesture PoC rather than continuing Notepad-specific experiments. [G5.2 guide](C16_PC_G5_2_POSTWRITE_TITLE_FIX.md).


### G5.2 mock acceptance and G6 Gesture transition — 2026-11-26

Owner Windows G5 31/31, G5.1 27/27, G4 30/30, G3 16/16 = **104/104 tests OK**. G5.2 postwrite-only title fix accepted **for mock QA only**; no second live write or new automatic-postwrite success claim. Recovery branch `checkpoint/c16-pc-g5-2-postwrite-mock-qa-20261126`. Next isolated G6 core: deterministic hand landmark → preview-only gesture intents; OFF by default, zero webcam input, PC Control and Gesture mutually exclusive, no native mouse injection or cloud AI. A separate, explicitly consented camera preview may follow only after synthetic QA.


### G6 offline Gesture Intent Core launched (2026-11-26)

Following owner **104/104 passing G5.2 mocks** (no second live writing), accepted checkpoint `checkpoint/c16-pc-g5-2-postwrite-mock-qa-20261126`. On `feature/c16-gesture-g6-offline-intent-core`, added pure local preview-only 21-landmark gesture classifier, strict GESTURE lease / PC exclusion, pinch hold+cooldown+hysteresis, pointer smoothing/deadzone, loss/multi-hand reset, and 9-frame synthetic demo. **26 new mocked tests, owner QA pending.** No physical cursor or webcam control enabled, no provider/voice/avatar changes. Next G6.1 separately consented local MediaPipe/OpenCV camera preview (not yet implemented). [G6 owner QA](C16_GESTURE_G6_OFFLINE_INTENTS.md).


### G6 synthetic gesture owner QA accepted (2026-11-26)

User Windows: G6 **26/26 mock tests**, synthetic **9 frames / 2 click previews / 0 physical clicks**, camera/PC/cloud all OFF. G1 control regression listed 11 passing individual tests but provided excerpt cut off before final `OK`. Accepted checkpoint `checkpoint/c16-gesture-g6-offline-qa-20261126`. Next `G6.1` camera preview is a distinct optional stage that requires explicit consent and an independently installed local MediaPipe/OpenCV environment; no OS cursor or click actions allowed.


### G6.1 opt-in local camera preview (2026-11-26)

G6 accepted owner synthetic 26/26 + 9 frames/2 preview clicks/0 physical input, checkpoint `checkpoint/c16-gesture-g6-offline-qa-20261126`. G6.1 branch `feature/c16-gesture-g6-1-local-camera-preview` adds optional local MediaPipe Hand Landmarker (VIDEO) + OpenCV, exact CLI camera consent, fixed model under ignored workspace, bounded 45s and ESC/Q/X stop, no native mouse click/move or cloud. 30 mock tests. **Owner Windows G6.1 tests and camera preview PENDING.** Process-local lease cannot yet arbitrate independent PC process, therefore close existing PC Control before camera preview. [G6.1 instructions](C16_GESTURE_G6_1_CAMERA_PREVIEW.md).


### G6.1 actual owner log: QA passes, venv setup blocked — 2026-11-26

Owner G6.1 mocked **29 passed / 1 symlink skip** of 30, G6 regression **26/26**, synthetic 9 frames/2 click previews/0 mouse actions. Windows `py -3.11` unavailable; `.venv-gesture` never created, so camera preview **NOT RUN**. Preserved exactly owner-tested code at `checkpoint/c16-gesture-g6-1-mock-qa-20261126`. G6.1 branch now adds an interpreter-neutral 64-bit Python 3.9–3.14 environment helper (`--probe`, explicit `--create-venv`, `--verify`); 18 helper offline tests **PENDING Windows QA**. Optional manual pin MediaPipe==1.2.3; no camera or mouse auto-enabled. See [updated setup guide](C16_GESTURE_G6_1_CAMERA_PREVIEW.md).


## C16-G6.1 owner Windows LIVE CAMERA acceptance (2026-11-26)

**Tests:** camera mock 30 run: 29 passed/1 skipped (Windows symlinks); G6 core 26/26; environment helper 18 run: 17 passed/1 skipped (Windows symlinks). Isolated Python 3.12.4 MediaPipe 1.2.3 and model preflight: dependencies_ready=true; model_present=true.

**Owner live trial:** First typed approval contained a leading space, correctly rejected before opening the webcam. Exact second approval opened the webcam; MediaPipe initialized XNNPACK CPU inference. Final output: stopped: session_limit; frames=400; click_previews=1. The 400-frame cap was reached, not a camera/inference failure. Physical clicks=0, mouse=OFF, cloud=OFF. Nonfatal LiteRT/XNNPACK warnings appeared. ESC and visible indicator were not individually confirmed by the owner. This proves a **live local camera/gesture preview**, not OS pointer/click control nor global cross-process PC/Gesture arbitration.

**Packaging caution:** Pip installed both opencv-python 4.14.0.94 and opencv-contrib-python 5.1.0.95 into the **isolated** gesture venv. OpenCV advises against multiple packages providing the cv2 namespace. MediaPipe depends on the contrib variant; future instructions should install only mediapipe==1.2.3 and let it install opencv-contrib-python. The working environment does not require an immediate destructive change. If optional cleaning is desired, first inspect the isolated environment, uninstall both OpenCV variants **only there**, reinstall opencv-contrib-python, run pip check and the offline --verify helper. Do not touch the primary Satou Python. Source: https://github.com/opencv/opencv-python

**Accepted recovery:** checkpoint/c16-gesture-g6-1-live-camera-qa-20261126. Earlier G6.1 mock and G6 offline checkpoints are preserved. All Capri Chat, voice, avatar, tools and S16 cloud privacy unchanged. Next G6.2 should start with pure screen-space pointer preview before any OS mouse action.

---


## C16 Gesture G6.2 — Offline screen-space pointer preview (2026-11-26; owner QA PENDING)

**G6.1 owner live camera accepted:** Python 3.12.4 in isolated venv; MediaPipe 1.2.3 and model probe successful; owner ran real local camera session after exact typed consent and got stopped: session_limit; frames=400; click_previews=1, no physical mouse action. Camera tests 29 PASS/1 symlink SKIP, G6 26 PASS, environment helper 17 PASS/1 symlink SKIP. Recovery: checkpoint/c16-gesture-g6-1-live-camera-qa-20261126. ESC and visible indicator were not separately owner-verified.

**New G6.2 branch:** feature/c16-gesture-g6-2-screen-pointer-preview adds pure gesture_pointer_mapping_g6_2.py to map 21-landmark G6 normalized previews into safe, bounded screen-space coordinates (including negative monitor origin). Handles fixed margins, X/Y invert, clipping, lost tracking and PC/GESTURE lease exclusivity; click_preview is inert pinch_candidate **not an OS click**. Added six-frame synthetic demo and 27 offline mocked tests, **owner Windows execution pending**. No hardware access, mouse movement, camera capture, MediaPipe import or cloud in the G6.2 modules. See docs/C16_GESTURE_G6_2_POINTER_PREVIEW.md.

**Next gate:** after G6.2 mock QA, design separate explicit opt-in, emergency-stop protected **movement-only** G6.3 physical cursor adapter, then consider live clicking after stricter acceptance. DO NOT wire pinch_candidate directly to OS input. Existing Capri UI, Chat, Mic, avatar and S16 synthetic-only cloud guard unchanged.

---


## C16-G6.2 — Owner Windows offline pointer mapping accepted (2026-11-26)

Owner Windows log confirmed **27/27 G6.2 mapper tests passed**, **26/26 G6 core regression tests passed**, and deterministic six-frame demo returned **pointer_previews=2; hold_previews=2; pinch_candidates=1; paused=1**. The demo reported webcam OFF, OS mouse moves 0, physical clicks 0, cloud OFF. No real camera was run for G6.2, and NO native cursor control was tested at this stage.

**Accepted rollback:** `checkpoint/c16-gesture-g6-2-pointer-mock-qa-20261126`. Earlier `checkpoint/c16-gesture-g6-1-live-camera-qa-20261126` and G6/G5.2 recoveries remain unchanged. Next isolated G6.3A is a separate consented *fixed-path minimal Windows cursor movement smoke*, **not yet a hand-to-OS-mouse bridge**: keep clicks OFF, no camera use, explicit F12 emergency stop, bounded movement, and manual mouse takeover cancellation. Unified cross-process PC/Gesture ownership still pending.

---


## C16-G6.3A — Fixed-pattern Windows cursor movement smoke (2026-11-26; owner Windows QA pending)

**G6.2 accepted parent:** owner log G6.2 mapper **27/27**, G6 core regression **26/26**, six-frame synthetic demo 2 pointers / 2 holds / 1 inert pinch candidate / 1 paused and **zero physical mouse operations**. Accepted checkpoint `checkpoint/c16-gesture-g6-2-pointer-mock-qa-20261126`; earlier G6.1 real camera read-only preview accepted separately.

**New branch** `feature/c16-gesture-g6-3a-pointer-movement-smoke` adds optional `satou/control/gesture_cursor_smoke_g6_3a.py`. Its single `--move-smoke` route requires exact typed approval `IZINKAN GERAK KURSOR G6.3A`, and attempts at most FOUR small fixed Windows cursor movements of max 24px horizontal/12px vertical displacement. Uses lazy Win32 `GetSystemMetrics`, `GetCursorPos`, `SetCursorPos`, `GetAsyncKeyState(F12)` for bounded manual takeover + emergency stop; maintains process-local exclusive GESTURE lease, no PC-mode use. **Never clicks, types, drags, opens webcam, accesses clipboard or cloud**. No background activation or Capri UI wiring. A process-local control lease does not arbitrate independent PC Control applications; owner must close those before a live smoke.

**26 new offline mocked tests** added; owner Windows G6.3A test and optional real movement **NOT YET RUN**. Do not report any physical pointer success. Next stage G6.3B would separately connect webcam tracking to bounded movement only after acceptance. [Owner QA and safety guide](C16_GESTURE_G6_3A_CURSOR_SMOKE.md). S16 synthetic-only, chat/voice/avatar and all owner untracked files untouched.

---


## C16-G6.3A — Owner Windows cursor MOVE-ONLY acceptance (2026-11-26)

**Owner native Windows evidence:** G6.3A **26/26** mock tests, G6.2 **27/27** regression tests, and G6 core **26/26** tests passed, total **79/79 tests**. After explicit typed `IZINKAN GERAK KURSOR G6.3A`, owner executed `python -m satou.control.gesture_cursor_smoke_g6_3a --move-smoke`, returning:

```text
[C16-G6.3A] completed: short_pattern_observed; moves=4; clicks=0; camera=OFF; cloud=OFF.
```

**Acceptance:** Fixed bounded Win32 `SetCursorPos` movement smoke was completed on owner's Windows machine after specific consent, **four move commands delivered**, no click/camera/cloud use reported. The CLI result is evidence of successful calls/checks; an independent visual claim about each cursor location or F12/manual-takeover behavior was **not supplied**. F12/takeover are covered by mocks but not yet real-world manually exercised. This does not demonstrate live finger-driven cursor movement, physical clicking, full-screen accessibility, OS-global PC/Gesture mutual exclusion or integration with Capri Chat/Voice.

**Recovery checkpoint:** `checkpoint/c16-gesture-g6-3a-live-move-qa-20261126`. Earlier G6.2/G6.1/G6/G5.2 checkpoints retained. Next isolated G6.3B must connect MediaPipe and the G6/G6.2 classifiers to an *explicitly approved* local **movement-only** cursor adapter with startup arming, bounded movement and emergency stop. Real PC/Gesture cross-process arbiter still pending.

---



## C16-G6.3B — Hand-to-Windows cursor movement (strict opt-in; 2026-11-26; QA PENDING)

**Accepted parent:** `checkpoint/c16-gesture-g6-3a-live-move-qa-20261126`. Owner G6.3A Windows: **26/26** tests, G6.2 **27/27**, G6 **26/26**, and an explicitly approved real cursor-only smoke ended `completed: short_pattern_observed; moves=4; clicks=0; camera=OFF; cloud=OFF`. This is real native cursor delivery, not webcam-based pointer movement. F12/manual takeover acceptance remains simulated only.

**New branch:** `feature/c16-gesture-g6-3b-finger-move-gated`. Implemented pure bounded movement policy `gesture_finger_move_gate_g6_3b.py` and optional local webcam-to-Win32 runner `gesture_finger_cursor_g6_3b.py` with **48 offline mocked tests** (29 pure gate + 19 fake webcam/Win32 bridge); **OWNER WINDOWS QA PENDING**. Never opens a camera/moves a cursor unless manually launched with `--finger-move` and separate exact typed `IZINKAN KAMERA DAN KURSOR G6.3B`. Requires active local GESTURE-only lease, open hand, and initial no-jump anchor. Max **12s / 160 frames / 45 cursor moves**, **12px per frame**, **120px from start**. F12, ESC/Q, manual mouse takeover, pressed mouse button, lost hand, lease revocation and failures all stop; no click, drag, scroll, typing, cloud or file/frame persistence. 21-point MediaPipe is processed only locally. [Detailed G6.3B guide](C16_GESTURE_G6_3B_FINGER_CURSOR.md).

**Safety limitation:** current GESTURE lease is process-local, not a cross-process mutex with Agent Desktop. Therefore stop any other desktop control engine before the OPTIONAL physical trial. A frame-loop F12 poll is best effort, not a hard-real-time emergency stop. G6.4 (physical click) / G7 runtime integration not implemented. All existing Capri chat/voice/avatar/memory and S16 Groq synthetic-only privacy unchanged. Preserve previous checkpoints and owner's local untracked files.

---



## C16-G6.3B — Owner Windows early-tracking shutdown audit (2026-11-26)

Owner executed G6.3B **29/29 pure gate tests**, **19/19 fake MediaPipe camera/Win32 tests**, G6.3A **26/26 regressions**, all **74/74 passed**. Environment probe printed `dependencies_ready=true; model_present=true` (Python 3.12 64-bit). Two separate, explicitly approved **real camera + cursor** sessions initialized MediaPipe CPU/XNNPACK and then immediately ended:

```text
[C16-G6.3B] stopped: tracking_lost; frames=4; cursor_moves=0; clicks=0; cloud=OFF.
```

Owner observed webcam appearing and closing in under a second. **This is NOT live finger-controlled cursor acceptance.** The exact safety trigger is the G6.3B gate's `MAX_LOST_FRAMES=4`, counted for **all** missing hand detections, including the very first four camera frames before any hand has ever been acquired. At camera startup, this four-frame rule is too aggressive even when media capture and model initialization work. The G6.1 independent camera preview had previously processed 400 frames with one pinch preview, so a model-installation failure is not supported by the evidence. LiteRT warnings are not deterministically fatal; exact hand detection data was not collected and should not be assumed.

**Next fix:** distinguish initial hand acquisition grace from post-acquisition tracking loss, use monotonic-duration thresholds instead of four frames, keep cursor motion frozen while waiting/reacquiring, reset movement anchor on reentry, retain F12/physical-button/manual-takeover checks, hard 12-second session and bounded OS movement. Diagnostic snapshot checkpoint: `checkpoint/c16-gesture-g6-3b-early-tracking-audit-20261126` (failure **preservation**, not accepted live QA). New experimental branch `feature/c16-gesture-g6-3b-1-tracking-reacquisition` gets fix + tests. **No automatic retries or real re-tests by assistant.**

---



## C16-G6.3B.1 — Startup tracking fix after 4-frame webcam shutdown (2026-11-26; Windows QA pending)

**Owner evidence:** Original G6.3B 29/29 gate + 19/19 camera bridge + 26/26 G6.3A regression mock tests **all passed**, but two real webcam trials exited immediately: `stopped: tracking_lost; frames=4; cursor_moves=0; clicks=0`. The webcam/model opened; four missing-hand frames at startup, not a real device failure, triggered the overly strict cutoff. This is **NOT** live finger-controlled cursor acceptance. The exact failing, audit-documented version is preserved in `checkpoint/c16-gesture-g6-3b-early-tracking-audit-20261126`.

**Fix branch:** `feature/c16-gesture-g6-3b-1-tracking-reacquisition`. Replaced four-frame cutoff with **3.5-second initial hand-acquisition grace** and **1.2-second post-acquisition tracking-recovery grace**, measured using monotonic timestamps; no OS movement while waiting/reacquiring, fresh open-hand anchor before movement resumes. Frame cap updated to 400 (unchanged 12s / max 45 moves / max 12px per frame / max ±120px from start). F12, physical mouse-button, manual takeover, camera failure, GESTURE lease, distinct user consent and zero-click rules remain. Added local preview state and constant-only aggregate `detected_hand_frames` / `open_hand_frames` counters for diagnosis. **37 gate + 26 bridge mocked tests = 63 total G6.3B tests; new tests NOT yet executed on owner Windows.** No further real webcam/OS cursor session has been run. [Detailed G6.3B.1 QA](C16_GESTURE_G6_3B1_TRACKING_REACQUISITION.md).

**Preservation:** Capri Chat/All Chat, voice F9/F8/F7, avatar/dock, Supertonic, memory, G5.2 Agent Desktop and S16 synthetic-only Groq policy unchanged. The GESTURE lease is still process-local; independent PC control processes must be stopped manually before an optional live test. Untracked owner backups/models/venv untouched.

---



## C16-G6.3B.1 — Owner Windows live motion **partial acceptance** (2026-11-26)

Owner Windows on G6.3B.1: **37/37 pure movement tests**, **26/26 camera-cursor bridge tests**, **26/26 G6.3A regression tests** = **89/89 passed**, no failures. Two separately authorized real local webcam sessions:

- Trial A: `stopped: move_limit; frames=91; cursor_moves=45; detected_hand_frames=59; open_hand_frames=59; clicks=0; cloud=OFF.`
- Trial B: `stopped: tracking_lost; frames=136; cursor_moves=44; detected_hand_frames=136; open_hand_frames=77; clicks=0; cloud=OFF.`

**Interpretation:** G6.3B.1 fixed the earlier near-instant four-frame shutdown. Real MediaPipe camera input reached the native Windows movement backend and delivered 45 and 44 bounded cursor move commands, with 0 physical clicks reported. Native visual smoothness, mouse-pointer tracking quality, manual F12/takeover and global cross-process exclusivity were **not independently confirmed by owner**; do not mark those accepted. Trial B's `tracking_lost` after **136/136 recognized single-hand landmark frames** reveals a likely **classification defect** rather than literal missing hands: the runner maps `preview.kind in ("paused","blocked")` to `PixelPreview("paused", "tracking_lost")` even when G6 reports `paused: hand_too_small` for a detected but geometrically unreliable hand. This can trigger a false 1.2-second tracking-loss timeout. Exact per-frame causes were not logged, so this is code-supported diagnosis, not proof of what the model saw in that trial. **No replay or private camera imagery required**.

**Checkpoint:** `checkpoint/c16-gesture-g6-3b-1-partial-live-motion-qa-20261126` preserves this partially successful, still safety-limited state; separate from the earlier failed-startup checkpoint and G6.3A fully accepted move smoke. Next G6.3B.2 distinguishes true missing/ambiguous/invalid hands from valid-but-unreliable hand geometry. During any uncertain posture, movement remains frozen, F12/button/takeover remain enforced, and 12s/400-frame/45-move/120px caps stay. Real physical click remains **DISABLED**. No production Capri integration or cloud path.

---



## C16-G6.3B.2 — Distinguish unreliable palm geometry from lost camera tracking (2026-11-26; owner QA PENDING)

**Owner-accepted G6.3B.1 evidence:** Windows mocks **89/89 passed** (37 gate, 26 bridge, 26 G6.3A). Two real, separately approved local camera+cursor sessions: A `move_limit; frames=91; cursor_moves=45; detected_hand_frames=59; open_hand_frames=59; clicks=0`; B `tracking_lost; frames=136; cursor_moves=44; detected_hand_frames=136; open_hand_frames=77; clicks=0`. The 4-frame startup closure is solved and **89 actual bounded cursor move commands** were reported, but smooth tracking, global exclusivity and manual physical F12/takeover remain unproven. Recovery checkpoint: `checkpoint/c16-gesture-g6-3b-1-partial-live-motion-qa-20261126` (partial acceptance, **not** production gesture-control acceptance).

**New branch** `feature/c16-gesture-g6-3b-2-tracking-state-audit`: root-cause code review found runner had mapped all `paused/blocked` GesturePreview states into `tracking_lost`, including `paused: hand_too_small` when MediaPipe still sees 21 landmarks. Distinguishes `hand_unreliable` as a **zero-movement, zero-click pause** separate from truly absent/ambiguous/invalid tracking; old anchor cleared and first qualified open-hand frame only rearms. **True missing tracking still fails closed after original 1.2s bound**, startup 3.5s unchanged. Aggregate-only diagnostics add `unreliable_hand_frames`, `no_hand_frames`; no images/pixel positions/cloud. **44 pure gate + 32 fake camera integration tests = 76 new-branch tests, owner Windows QA PENDING**. Original G6.3B.1 field logs lack per-frame reasons, so this is the likely cause, not retrospective proof. Full [G6.3B.2 QA](C16_GESTURE_G6_3B2_TRACKING_STATE_AUDIT.md).

**Unchanged:** 12s/400 camera frames/45 move commands, per-frame 12px, ±120px starting-cursor reach, F12, physical held-button safety, manual takeover, explicit consent, no physical clicks, no cloud/private-camera output, process-local GESTURE-only lease; not wired to Capri UI/voice/PC Control. Existing user untracked files/models/venv untouched.

---



## C16-G6.3B.2.1 — Two mock fixture corrections after owner Windows audit (2026-11-26; QA PENDING)

**Evidence:** owner G6.3B.2 Windows gate 44 run / **43 passed, 1 failed** (`frame_gap` returned where test expected `tracking_lost`); fake camera bridge 32 run / **31 passed, 1 failed** (clipped right-edge fingertip expected 1 move but correctly produced 0); prior G6.3A **26/26 pass**. Total **100 passed / 2 failed**. Three separately consented live camera/Win32 sessions reported: **45 moves / 131 frames / move_limit**, **0 moves / 1 frame / manual_pointer_takeover**, **45 moves / 144 frames / move_limit**, **zero clicks**. This is partial real cursor evidence, not full-quality/safety acceptance. A stop on `manual_pointer_takeover` remains valid and should **not** be suppressed to hide it.

**Audit checkpoint:** `checkpoint/c16-gesture-g6-3b-2-two-mock-fail-audit-20261126` preserves the exact code that owner tested, including failing fixtures. **Fix branch:** `feature/c16-gesture-g6-3b-2-1-test-fixture-alignment`. Production gesture/camera/Win32 code is **unchanged**. First fixture now feeds regular continuous loss timestamps, testing real 1.2-second tracking-loss expiration without contradicting the separate 700ms frame-gap safety branch. Second fixture moves fingertip *inside* the mapped display range; a new 33rd camera bridge test explicitly expects zero movement for positions clipped at the right edge. Target **44 + 33 = 77 G6.3B.2.1 mocks**, plus G6.3A/G6.2/G6 regressions, **OWNER WINDOWS QA PENDING**. [G6.3B.2.1 QA guide](C16_GESTURE_G6_3B21_TEST_FIXTURE_QA.md).

**No new real hardware action** performed by assistant; camera and physical cursor trials should not be repeated before mocks pass. Existing F12/ESC/Q, held mouse-button/manual takeover, 12s/400-frame/45-move/12px-per-frame/±120px limits, no real click/drag, process-local GESTURE lease and S16 private-data/cloud guard unchanged. Capri UI, voice, avatar, memory and user untracked files preserved.

---

