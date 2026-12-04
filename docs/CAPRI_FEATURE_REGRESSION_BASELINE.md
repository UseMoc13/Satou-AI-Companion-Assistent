## C16-G6.3B.2.1 — Two mock fixture corrections after owner Windows audit (2026-11-26; QA PENDING)

**Evidence:** owner G6.3B.2 Windows gate 44 run / **43 passed, 1 failed** (`frame_gap` returned where test expected `tracking_lost`); fake camera bridge 32 run / **31 passed, 1 failed** (clipped right-edge fingertip expected 1 move but correctly produced 0); prior G6.3A **26/26 pass**. Total **100 passed / 2 failed**. Three separately consented live camera/Win32 sessions reported: **45 moves / 131 frames / move_limit**, **0 moves / 1 frame / manual_pointer_takeover**, **45 moves / 144 frames / move_limit**, **zero clicks**. This is partial real cursor evidence, not full-quality/safety acceptance. A stop on `manual_pointer_takeover` remains valid and should **not** be suppressed to hide it.

**Audit checkpoint:** `checkpoint/c16-gesture-g6-3b-2-two-mock-fail-audit-20261126` preserves the exact code that owner tested, including failing fixtures. **Fix branch:** `feature/c16-gesture-g6-3b-2-1-test-fixture-alignment`. Production gesture/camera/Win32 code is **unchanged**. First fixture now feeds regular continuous loss timestamps, testing real 1.2-second tracking-loss expiration without contradicting the separate 700ms frame-gap safety branch. Second fixture moves fingertip *inside* the mapped display range; a new 33rd camera bridge test explicitly expects zero movement for positions clipped at the right edge. Target **44 + 33 = 77 G6.3B.2.1 mocks**, plus G6.3A/G6.2/G6 regressions, **OWNER WINDOWS QA PENDING**. [G6.3B.2.1 QA guide](C16_GESTURE_G6_3B21_TEST_FIXTURE_QA.md).

**No new real hardware action** performed by assistant; camera and physical cursor trials should not be repeated before mocks pass. Existing F12/ESC/Q, held mouse-button/manual takeover, 12s/400-frame/45-move/12px-per-frame/±120px limits, no real click/drag, process-local GESTURE lease and S16 private-data/cloud guard unchanged. Capri UI, voice, avatar, memory and user untracked files preserved.

---

## C16-G6.3B.2 — Distinguish unreliable palm geometry from lost camera tracking (2026-11-26; owner QA PENDING)

**Owner-accepted G6.3B.1 evidence:** Windows mocks **89/89 passed** (37 gate, 26 bridge, 26 G6.3A). Two real, separately approved local camera+cursor sessions: A `move_limit; frames=91; cursor_moves=45; detected_hand_frames=59; open_hand_frames=59; clicks=0`; B `tracking_lost; frames=136; cursor_moves=44; detected_hand_frames=136; open_hand_frames=77; clicks=0`. The 4-frame startup closure is solved and **89 actual bounded cursor move commands** were reported, but smooth tracking, global exclusivity and manual physical F12/takeover remain unproven. Recovery checkpoint: `checkpoint/c16-gesture-g6-3b-1-partial-live-motion-qa-20261126` (partial acceptance, **not** production gesture-control acceptance).

**New branch** `feature/c16-gesture-g6-3b-2-tracking-state-audit`: root-cause code review found runner had mapped all `paused/blocked` GesturePreview states into `tracking_lost`, including `paused: hand_too_small` when MediaPipe still sees 21 landmarks. Distinguishes `hand_unreliable` as a **zero-movement, zero-click pause** separate from truly absent/ambiguous/invalid tracking; old anchor cleared and first qualified open-hand frame only rearms. **True missing tracking still fails closed after original 1.2s bound**, startup 3.5s unchanged. Aggregate-only diagnostics add `unreliable_hand_frames`, `no_hand_frames`; no images/pixel positions/cloud. **44 pure gate + 32 fake camera integration tests = 76 new-branch tests, owner Windows QA PENDING**. Original G6.3B.1 field logs lack per-frame reasons, so this is the likely cause, not retrospective proof. Full [G6.3B.2 QA](C16_GESTURE_G6_3B2_TRACKING_STATE_AUDIT.md).

**Unchanged:** 12s/400 camera frames/45 move commands, per-frame 12px, ±120px starting-cursor reach, F12, physical held-button safety, manual takeover, explicit consent, no physical clicks, no cloud/private-camera output, process-local GESTURE-only lease; not wired to Capri UI/voice/PC Control. Existing user untracked files/models/venv untouched.

---

## C16-G6.3B.1 — Owner Windows live motion **partial acceptance** (2026-11-26)

Owner Windows on G6.3B.1: **37/37 pure movement tests**, **26/26 camera-cursor bridge tests**, **26/26 G6.3A regression tests** = **89/89 passed**, no failures. Two separately authorized real local webcam sessions:

- Trial A: `stopped: move_limit; frames=91; cursor_moves=45; detected_hand_frames=59; open_hand_frames=59; clicks=0; cloud=OFF.`
- Trial B: `stopped: tracking_lost; frames=136; cursor_moves=44; detected_hand_frames=136; open_hand_frames=77; clicks=0; cloud=OFF.`

**Interpretation:** G6.3B.1 fixed the earlier near-instant four-frame shutdown. Real MediaPipe camera input reached the native Windows movement backend and delivered 45 and 44 bounded cursor move commands, with 0 physical clicks reported. Native visual smoothness, mouse-pointer tracking quality, manual F12/takeover and global cross-process exclusivity were **not independently confirmed by owner**; do not mark those accepted. Trial B's `tracking_lost` after **136/136 recognized single-hand landmark frames** reveals a likely **classification defect** rather than literal missing hands: the runner maps `preview.kind in ("paused","blocked")` to `PixelPreview("paused", "tracking_lost")` even when G6 reports `paused: hand_too_small` for a detected but geometrically unreliable hand. This can trigger a false 1.2-second tracking-loss timeout. Exact per-frame causes were not logged, so this is code-supported diagnosis, not proof of what the model saw in that trial. **No replay or private camera imagery required**.

**Checkpoint:** `checkpoint/c16-gesture-g6-3b-1-partial-live-motion-qa-20261126` preserves this partially successful, still safety-limited state; separate from the earlier failed-startup checkpoint and G6.3A fully accepted move smoke. Next G6.3B.2 distinguishes true missing/ambiguous/invalid hands from valid-but-unreliable hand geometry. During any uncertain posture, movement remains frozen, F12/button/takeover remain enforced, and 12s/400-frame/45-move/120px caps stay. Real physical click remains **DISABLED**. No production Capri integration or cloud path.

---

## C16-G6.3B.1 — Startup tracking fix after 4-frame webcam shutdown (2026-11-26; Windows QA pending)

**Owner evidence:** Original G6.3B 29/29 gate + 19/19 camera bridge + 26/26 G6.3A regression mock tests **all passed**, but two real webcam trials exited immediately: `stopped: tracking_lost; frames=4; cursor_moves=0; clicks=0`. The webcam/model opened; four missing-hand frames at startup, not a real device failure, triggered the overly strict cutoff. This is **NOT** live finger-controlled cursor acceptance. The exact failing, audit-documented version is preserved in `checkpoint/c16-gesture-g6-3b-early-tracking-audit-20261126`.

**Fix branch:** `feature/c16-gesture-g6-3b-1-tracking-reacquisition`. Replaced four-frame cutoff with **3.5-second initial hand-acquisition grace** and **1.2-second post-acquisition tracking-recovery grace**, measured using monotonic timestamps; no OS movement while waiting/reacquiring, fresh open-hand anchor before movement resumes. Frame cap updated to 400 (unchanged 12s / max 45 moves / max 12px per frame / max ±120px from start). F12, physical mouse-button, manual takeover, camera failure, GESTURE lease, distinct user consent and zero-click rules remain. Added local preview state and constant-only aggregate `detected_hand_frames` / `open_hand_frames` counters for diagnosis. **37 gate + 26 bridge mocked tests = 63 total G6.3B tests; new tests NOT yet executed on owner Windows.** No further real webcam/OS cursor session has been run. [Detailed G6.3B.1 QA](C16_GESTURE_G6_3B1_TRACKING_REACQUISITION.md).

**Preservation:** Capri Chat/All Chat, voice F9/F8/F7, avatar/dock, Supertonic, memory, G5.2 Agent Desktop and S16 synthetic-only Groq policy unchanged. The GESTURE lease is still process-local; independent PC control processes must be stopped manually before an optional live test. Untracked owner backups/models/venv untouched.

---

## C16-G6.3B — Owner Windows early-tracking shutdown audit (2026-11-26)

Owner executed G6.3B **29/29 pure gate tests**, **19/19 fake MediaPipe camera/Win32 tests**, G6.3A **26/26 regressions**, all **74/74 passed**. Environment probe printed `dependencies_ready=true; model_present=true` (Python 3.12 64-bit). Two separate, explicitly approved **real camera + cursor** sessions initialized MediaPipe CPU/XNNPACK and then immediately ended:

```text
[C16-G6.3B] stopped: tracking_lost; frames=4; cursor_moves=0; clicks=0; cloud=OFF.
```

Owner observed webcam appearing and closing in under a second. **This is NOT live finger-controlled cursor acceptance.** The exact safety trigger is the G6.3B gate's `MAX_LOST_FRAMES=4`, counted for **all** missing hand detections, including the very first four camera frames before any hand has ever been acquired. At camera startup, this four-frame rule is too aggressive even when media capture and model initialization work. The G6.1 independent camera preview had previously processed 400 frames with one pinch preview, so a model-installation failure is not supported by the evidence. LiteRT warnings are not deterministically fatal; exact hand detection data was not collected and should not be assumed.

**Next fix:** distinguish initial hand acquisition grace from post-acquisition tracking loss, use monotonic-duration thresholds instead of four frames, keep cursor motion frozen while waiting/reacquiring, reset movement anchor on reentry, retain F12/physical-button/manual-takeover checks, hard 12-second session and bounded OS movement. Diagnostic snapshot checkpoint: `checkpoint/c16-gesture-g6-3b-early-tracking-audit-20261126` (failure **preservation**, not accepted live QA). New experimental branch `feature/c16-gesture-g6-3b-1-tracking-reacquisition` gets fix + tests. **No automatic retries or real re-tests by assistant.**

---

## C16-G6.3B — Hand-to-Windows cursor movement (strict opt-in; 2026-11-26; QA PENDING)

**Accepted parent:** `checkpoint/c16-gesture-g6-3a-live-move-qa-20261126`. Owner G6.3A Windows: **26/26** tests, G6.2 **27/27**, G6 **26/26**, and an explicitly approved real cursor-only smoke ended `completed: short_pattern_observed; moves=4; clicks=0; camera=OFF; cloud=OFF`. This is real native cursor delivery, not webcam-based pointer movement. F12/manual takeover acceptance remains simulated only.

**New branch:** `feature/c16-gesture-g6-3b-finger-move-gated`. Implemented pure bounded movement policy `gesture_finger_move_gate_g6_3b.py` and optional local webcam-to-Win32 runner `gesture_finger_cursor_g6_3b.py` with **48 offline mocked tests** (29 pure gate + 19 fake webcam/Win32 bridge); **OWNER WINDOWS QA PENDING**. Never opens a camera/moves a cursor unless manually launched with `--finger-move` and separate exact typed `IZINKAN KAMERA DAN KURSOR G6.3B`. Requires active local GESTURE-only lease, open hand, and initial no-jump anchor. Max **12s / 160 frames / 45 cursor moves**, **12px per frame**, **120px from start**. F12, ESC/Q, manual mouse takeover, pressed mouse button, lost hand, lease revocation and failures all stop; no click, drag, scroll, typing, cloud or file/frame persistence. 21-point MediaPipe is processed only locally. [Detailed G6.3B guide](C16_GESTURE_G6_3B_FINGER_CURSOR.md).

**Safety limitation:** current GESTURE lease is process-local, not a cross-process mutex with Agent Desktop. Therefore stop any other desktop control engine before the OPTIONAL physical trial. A frame-loop F12 poll is best effort, not a hard-real-time emergency stop. G6.4 (physical click) / G7 runtime integration not implemented. All existing Capri chat/voice/avatar/memory and S16 Groq synthetic-only privacy unchanged. Preserve previous checkpoints and owner's local untracked files.

---

## C16-G6.3A — Owner Windows cursor MOVE-ONLY acceptance (2026-11-26)

**Owner native Windows evidence:** G6.3A **26/26** mock tests, G6.2 **27/27** regression tests, and G6 core **26/26** tests passed, total **79/79 tests**. After explicit typed `IZINKAN GERAK KURSOR G6.3A`, owner executed `python -m satou.control.gesture_cursor_smoke_g6_3a --move-smoke`, returning:

```text
[C16-G6.3A] completed: short_pattern_observed; moves=4; clicks=0; camera=OFF; cloud=OFF.
```

**Acceptance:** Fixed bounded Win32 `SetCursorPos` movement smoke was completed on owner's Windows machine after specific consent, **four move commands delivered**, no click/camera/cloud use reported. The CLI result is evidence of successful calls/checks; an independent visual claim about each cursor location or F12/manual-takeover behavior was **not supplied**. F12/takeover are covered by mocks but not yet real-world manually exercised. This does not demonstrate live finger-driven cursor movement, physical clicking, full-screen accessibility, OS-global PC/Gesture mutual exclusion or integration with Capri Chat/Voice.

**Recovery checkpoint:** `checkpoint/c16-gesture-g6-3a-live-move-qa-20261126`. Earlier G6.2/G6.1/G6/G5.2 checkpoints retained. Next isolated G6.3B must connect MediaPipe and the G6/G6.2 classifiers to an *explicitly approved* local **movement-only** cursor adapter with startup arming, bounded movement and emergency stop. Real PC/Gesture cross-process arbiter still pending.

---

## C16-G6.3A — Fixed-pattern Windows cursor movement smoke (2026-11-26; owner Windows QA pending)

**G6.2 accepted parent:** owner log G6.2 mapper **27/27**, G6 core regression **26/26**, six-frame synthetic demo 2 pointers / 2 holds / 1 inert pinch candidate / 1 paused and **zero physical mouse operations**. Accepted checkpoint `checkpoint/c16-gesture-g6-2-pointer-mock-qa-20261126`; earlier G6.1 real camera read-only preview accepted separately.

**New branch** `feature/c16-gesture-g6-3a-pointer-movement-smoke` adds optional `satou/control/gesture_cursor_smoke_g6_3a.py`. Its single `--move-smoke` route requires exact typed approval `IZINKAN GERAK KURSOR G6.3A`, and attempts at most FOUR small fixed Windows cursor movements of max 24px horizontal/12px vertical displacement. Uses lazy Win32 `GetSystemMetrics`, `GetCursorPos`, `SetCursorPos`, `GetAsyncKeyState(F12)` for bounded manual takeover + emergency stop; maintains process-local exclusive GESTURE lease, no PC-mode use. **Never clicks, types, drags, opens webcam, accesses clipboard or cloud**. No background activation or Capri UI wiring. A process-local control lease does not arbitrate independent PC Control applications; owner must close those before a live smoke.

**26 new offline mocked tests** added; owner Windows G6.3A test and optional real movement **NOT YET RUN**. Do not report any physical pointer success. Next stage G6.3B would separately connect webcam tracking to bounded movement only after acceptance. [Owner QA and safety guide](C16_GESTURE_G6_3A_CURSOR_SMOKE.md). S16 synthetic-only, chat/voice/avatar and all owner untracked files untouched.

---
## C16-G6.2 — Owner Windows offline pointer mapping accepted (2026-11-26)

Owner Windows log confirmed **27/27 G6.2 mapper tests passed**, **26/26 G6 core regression tests passed**, and deterministic six-frame demo returned **pointer_previews=2; hold_previews=2; pinch_candidates=1; paused=1**. The demo reported webcam OFF, OS mouse moves 0, physical clicks 0, cloud OFF. No real camera was run for G6.2, and NO native cursor control was tested at this stage.

**Accepted rollback:** `checkpoint/c16-gesture-g6-2-pointer-mock-qa-20261126`. Earlier `checkpoint/c16-gesture-g6-1-live-camera-qa-20261126` and G6/G5.2 recoveries remain unchanged. Next isolated G6.3A is a separate consented *fixed-path minimal Windows cursor movement smoke*, **not yet a hand-to-OS-mouse bridge**: keep clicks OFF, no camera use, explicit F12 emergency stop, bounded movement, and manual mouse takeover cancellation. Unified cross-process PC/Gesture ownership still pending.

---
## C16 Gesture G6.2 — Offline screen-space pointer preview (2026-11-26; owner QA PENDING)

**G6.1 owner live camera accepted:** Python 3.12.4 in isolated venv; MediaPipe 1.2.3 and model probe successful; owner ran real local camera session after exact typed consent and got stopped: session_limit; frames=400; click_previews=1, no physical mouse action. Camera tests 29 PASS/1 symlink SKIP, G6 26 PASS, environment helper 17 PASS/1 symlink SKIP. Recovery: checkpoint/c16-gesture-g6-1-live-camera-qa-20261126. ESC and visible indicator were not separately owner-verified.

**New G6.2 branch:** feature/c16-gesture-g6-2-screen-pointer-preview adds pure gesture_pointer_mapping_g6_2.py to map 21-landmark G6 normalized previews into safe, bounded screen-space coordinates (including negative monitor origin). Handles fixed margins, X/Y invert, clipping, lost tracking and PC/GESTURE lease exclusivity; click_preview is inert pinch_candidate **not an OS click**. Added six-frame synthetic demo and 27 offline mocked tests, **owner Windows execution pending**. No hardware access, mouse movement, camera capture, MediaPipe import or cloud in the G6.2 modules. See docs/C16_GESTURE_G6_2_POINTER_PREVIEW.md.

**Next gate:** after G6.2 mock QA, design separate explicit opt-in, emergency-stop protected **movement-only** G6.3 physical cursor adapter, then consider live clicking after stricter acceptance. DO NOT wire pinch_candidate directly to OS input. Existing Capri UI, Chat, Mic, avatar and S16 synthetic-only cloud guard unchanged.

---
## C16-G6.1 owner Windows LIVE CAMERA acceptance (2026-11-26)

**Tests:** camera mock 30 run: 29 passed/1 skipped (Windows symlinks); G6 core 26/26; environment helper 18 run: 17 passed/1 skipped (Windows symlinks). Isolated Python 3.12.4 MediaPipe 1.2.3 and model preflight: dependencies_ready=true; model_present=true.

**Owner live trial:** First typed approval contained a leading space, correctly rejected before opening the webcam. Exact second approval opened the webcam; MediaPipe initialized XNNPACK CPU inference. Final output: stopped: session_limit; frames=400; click_previews=1. The 400-frame cap was reached, not a camera/inference failure. Physical clicks=0, mouse=OFF, cloud=OFF. Nonfatal LiteRT/XNNPACK warnings appeared. ESC and visible indicator were not individually confirmed by the owner. This proves a **live local camera/gesture preview**, not OS pointer/click control nor global cross-process PC/Gesture arbitration.

**Packaging caution:** Pip installed both opencv-python 4.14.0.94 and opencv-contrib-python 5.1.0.95 into the **isolated** gesture venv. OpenCV advises against multiple packages providing the cv2 namespace. MediaPipe depends on the contrib variant; future instructions should install only mediapipe==1.2.3 and let it install opencv-contrib-python. The working environment does not require an immediate destructive change. If optional cleaning is desired, first inspect the isolated environment, uninstall both OpenCV variants **only there**, reinstall opencv-contrib-python, run pip check and the offline --verify helper. Do not touch the primary Satou Python. Source: https://github.com/opencv/opencv-python

**Accepted recovery:** checkpoint/c16-gesture-g6-1-live-camera-qa-20261126. Earlier G6.1 mock and G6 offline checkpoints are preserved. All Capri Chat, voice, avatar, tools and S16 cloud privacy unchanged. Next G6.2 should start with pure screen-space pointer preview before any OS mouse action.

---
## C16-G6.1 owner mock QA and Python setup blocker (2026-11-26)

G6.1 mocked camera **29 PASS / 1 symlink SKIP** out of 30; G6 offline **26/26 PASS**; demo 9 synthetic frames/2 click previews/0 input. Exact tested code checkpoint `checkpoint/c16-gesture-g6-1-mock-qa-20261126` at `797edfc`. Native camera **not launched** because `py -3.11` absent and isolated venv wasn't created. Model download command appeared successful; size unverified. New script `scripts/gesture_env_g6_1.py` supports optional isolated venv using installed 64-bit Python 3.9–3.14, verifies imports/model before camera without network or camera; **18 new helper tests pending owner Windows**. Current dependencies recommendation: optional manual MediaPipe 1.2.3 in isolated venv. No permissions/gesture engine arbitration, OS input, user data/cloud, Capri Chat/Mic/Avatar changes. See [G6.1 repaired guide](C16_GESTURE_G6_1_CAMERA_PREVIEW.md).

---

## C16-G6.1 opt-in camera preview experiment (2026-11-26; QA pending)

Following accepted G6 26/26 synthetic tests, added `gesture_camera_g6_1.py` (only explicit `--camera-preview` plus exact approval), fixed local model, lazy MediaPipe/OpenCV dependency import, GESTURE-only lease, on-screen camera indicator, bounded 45s/400 frames, ESC/Q/X stop and `capture.release()` cleanup. Output is preview-only and local: **0 OS clicks, 0 system cursor movement, 0 file recording/cloud frames by design**. 30 mock camera tests added and awaiting native Windows QA. The test's process-local controller does not yet arbitrate unrelated PC Control processes; owner must close PC Control before opt-in preview. Privacy S16 guard and Capri existing features unchanged. G6 accepted checkpoint `checkpoint/c16-gesture-g6-offline-qa-20261126` preserved. [G6.1 QA](C16_GESTURE_G6_1_CAMERA_PREVIEW.md).

---

## C16-G6 owner Windows synthetic QA accepted (2026-11-26)

G6 **26/26 tests OK**; synthetic demo `frames=9; click_previews=2; move_previews=3; hold_previews=3; paused=1`, physical clicks 0, camera OFF, PC control OFF, cloud OFF. G1 log displays 11 per-test `ok` lines and `Ran 11 tests`, but excludes final summary. G6 checkpoint: `checkpoint/c16-gesture-g6-offline-qa-20261126`. Only simulated landmarks have been evaluated; no webcam, MediaPipe inference, pointer, keyboard, voice or external API action. Earlier G5.2 recovery preserved and user untracked files untouched.

---

## C16 Gesture G6 offline-only classifier (2026-11-26; QA pending)

New `gesture_intent_g6.py` computes **preview-only** pointer and debounced pinch from 21 synthetic landmarks under **GESTURE-only lease**. PC mode/OFF/invalid lease cannot use it; no OS cursor, click, keyboard, camera, cloud or MediaPipe/OpenCV import. `gesture_demo_g6.py --synthetic-demo` counts simulated events only. 26 offline unit tests are committed, **not yet executed by owner**. Parent G5.2 checkpoint accepted on 104/104 mock Windows regression tests; G5.2 live postwrite still not tested. Capri Chat/Mic/Avatar/Supertonic/memory/S16 cloud privacy unchanged; untracked files untouched. See [G6 guide](C16_GESTURE_G6_OFFLINE_INTENTS.md).

---

## G5.2 mock QA accepted on owner Windows — 2026-11-26

Owner ran G5 31/31, G5.1 27/27, G4 30/30, G3 16/16 = **104/104 passed** after strict postwrite-title fix. No real G5.2 write was executed or observed; only previous G5 actual delivery and G5.1 readback were live-tested. Rollback `checkpoint/c16-pc-g5-2-postwrite-mock-qa-20261126` (code/mock acceptance) and earlier G5.1/G4 checkpoints preserved. No change to Capri UI/voice/memory/permissions, no webcam access, no cloud payloads. Prior untracked owner files unchanged.

---

## G5.2 postwrite-only changed-title handling (2026-11-26; QA pending)

G5.1 owner proof: 24/24 readback mock tests, 29/29 G5 regression; existing Notepad consented UIA readback `observed: exact_synthetic_text; title_changed=yes`. G5.2 now preserves the original prewrite `Untitled - Notepad` empty-content gate and permits changed title only for postwrite READ-ONLY verification. Original window ID and fresh snapshot ID mandatory; wrong window or stale snapshot becomes `unverified`, **no retry**. New expected suites: G5 31/31, G5.1 27/27 (Windows execution pending). No actual further write. Preserve `checkpoint/c16-pc-g5-1-readback-qa-20261126` and privacy, Capri UI/voice and untracked owner files. [G5.2 doc](C16_PC_G5_2_POSTWRITE_TITLE_FIX.md).

---

## C16-PC-G5.1 owner Windows readback accepted (2026-11-26)

G5.1 **24/24 tests** and G5 **29/29 regressions** passed. One-time approved **read-only** verification of G5's existing Notepad note returned **`observed: exact_synthetic_text; title_changed=yes`**, no write attempted. Confirms earlier G5 manual text delivery and reveals title changed after writing, which the original G5 automatic postcheck incorrectly rejected. Do not backdate automated G5 acceptance. Recovery `checkpoint/c16-pc-g5-1-readback-qa-20261126`. Future postcheck changes may relax title **only after writing** and must pin the original window id; no widened prewrite permission. Preserve S16 synthetic-only, Capri voice/UI/avatar, and owner untracked files.

---

## C16-PC-G5.1 existing-note read-only diagnostic (2026-11-26)

G5 input observed by owner on Windows after 29/30 mock tests, G4 30/30 and G3 16/16; post-write CLI remained `unverified`. New G5.1 optional read-only Notepad checker compares one existing textfield to the fixed synthetic string after exact manual consent, logs no UIA text or title, reports title changed only as boolean. No writes/automatic retry, 24 mock tests QA PENDING. This is not a change to Capri Chat, Mic F9/F8, bubble, avatar, Supertonic, memory or any cloud policy. Recover from `checkpoint/c16-pc-g5-manual-write-20261126` (manual delivery accepted, automatic postcheck still open). See [G5.1 instructions](C16_PC_G5_1_READBACK_AUDIT.md).

---

## G5 first physical Notepad write — manual success, postcheck unresolved (2026-11-26)

Owner Windows G5 **29/29**, G4 **30/30**, G3 **16/16** tests passed; consented dry-run returned `candidate_only`. Single explicitly authorized `--write-once` returned `unverified: post_write_check_failed; action_attempted=yes`, **but owner visually confirmed the exact fixed text in Notepad**. Do not confuse successful delivery with a passing automated postcheck. Keep original document; do not repeat `--write-once`. The accepted recovery ref for this *partial* result is `checkpoint/c16-pc-g5-manual-write-20261126` and prior G4 checkpoint remains intact. UIA postcheck should be diagnosed read-only on a separate branch. Privacy, voice, avatar and Gesture unchanged.

---

## C16-PC-G5 experimental write boundary (2026-11-26; QA pending)

Optional CLI-only Notepad synthetic `set-value` spike on `feature/c16-pc-g5-notepad-one-shot-write`; **default OFF**, no Capri runtime activation, no microphone/camera, screenshots, cloud or arbitrary text. `--write-once` requires the exact action-specific consent `TULIS CAPRI G5`, uses a single blank allowlisted Notepad target and at most one SetValue call. Null/unproven value rejects; OS-level TOCTOU cannot be fully eliminated. If response uncertain or postcheck fails, user must inspect the Notepad **without automatic retry**. 29 new mock tests; owner native Windows QA pending. G4 checkpoint `checkpoint/c16-pc-g4-readonly-qa-20261126` is accepted read-only and unchanged. Protected Capri Chat, All Chat, avatar, Mic F9/F8, Supertonic, memory and S16 local-only tools remain unchanged. [G5 guide](C16_PC_G5_NOTEPAD_ONE_SHOT.md).

---

## C16-PC-G4 read-only owner acceptance checkpoint (2026-11-26)

Latest owner Windows log: G4 **30/30** tests OK; G3 regression **16/16** OK; consented blank Notepad inspection returned **`review_only_candidate; eligible=true; windows=1; candidates=1`**. This validates only the non-mutating candidate review flow. Agent Desktop `get --property value` may fall back to saved ref data, so neither current emptiness nor SetValue safety has been proven. No text entry, click, camera, cloud or Capri Chat/Voice runtime routes changed. Safe branch `checkpoint/c16-pc-g4-readonly-qa-20261126` (accepted G4 read-only) preserves G3/G2/G1 rollback. Untracked owner backups/files remain untouched.

---

## C16-PC-G4 second Windows evidence and guarded get-value fallback (2026-11-26)

Owner G4 **22/22 mocked tests passed** plus G3 **16/16**, but real read-only Notepad inspection reported `editor_value_unavailable` with 1 window/1 editor candidate; **not accepted as empty or safe to write**. Added scoped local `agent-desktop get <validated-ref> --property value` with ref/property equality, explicit empty-string result, sanitization and PC lease checks, plus 8 mock regression tests (**30 expected, owner QA pending**). `get` may fall back to snapshot data; positive eligibility remains review-only. G1/G2/G3 accepted checkpoints unchanged; no actual input or cloud/gesture integration permitted. See [G4 evidence](C16_PC_G4_NOTEPAD_WRITE_REVIEW.md).

---

## C16-PC-G4 field compatibility and guarded target isolation (2026-11-26)

Owner G4 first run **19/19 mocked tests passed** plus G3 **16/16**, while real read-only review correctly denied with `app_identity_mismatch`. Patched strict display/executable Notepad aliases and bound a validated window id to `snapshot`; spoofed labels and untrusted ids must fail closed. **22 updated G4 tests and Windows live review pending.** No PC mutation, UI, Chat, Mic, avatar, camera or provider activation. Keep G3 checkpoint `checkpoint/c16-pc-g3-capability-qa-20261126` as the accepted recovery point and existing privacy S16 synthetic-only. [G4 details](C16_PC_G4_NOTEPAD_WRITE_REVIEW.md).

---

## C16-PC-G4 read-only editor eligibility boundary (2026-11-26)

`satou/control/notepad_write_review_c16.py` is an **explicit CLI-only read-only inspector**: only exact one-window English Notepad and uniquely identified empty `Text editor` can be marked `review_only_candidate`. It never acts on refs or saves them, and never routes desktop text/cloud/camera. 19 new offline mocked tests await owner Windows run. Previously accepted G3 read-only 16/16 tests + real census 1 window / 86 refs / 95 nodes / 2 SetValue / 82 Click; **these numbers do not prove write safety**. Keep G3 checkpoint `checkpoint/c16-pc-g3-capability-qa-20261126` unchanged; no write executor before G4 QA and explicit action approval. See [G4 documentation](C16_PC_G4_NOTEPAD_WRITE_REVIEW.md).

---

## C16-PC-G3 accepted read-only capability inventory (2026-11-26)

Owner Windows: 16/16 G3 mock tests pass; G2 regression 16/16 pass. One-time consented Notepad inventory returned `read_only_ok`, 1 window, 86 refs, 95 nodes, 1 text role, 2 SetValue actions and 82 Click actions. These are **counts**, not verified edit-target identities or authorization for input. Earlier G1/C16-1/S16/.NET/smoke results are carry-forward, not retested in this G3 log. Production Capri UI, mic, cloud and gesture remain unchanged. Preserve earlier G2 checkpoint and new G3 checkpoint once recorded.

---

## C16-PC-G3 preservation boundary — local Notepad capability preflight (2026-11-26)

G3 adds optional manual `satou/control/agent_desktop_preflight_c16.py`, **read-only**, requiring active PC mode + PC lease + one open Notepad window and exact `SETUJU`; returns only count metadata of UIA roles/actions. Does not invoke `click`, `type`, `set-value`, screenshot, camera, model, Chat/All Chat, Mic, VoiceEngine, or avatar routines. Added 16 isolated mock tests; **owner Windows G3 QA pending**. G2 accepted recovery point: `checkpoint/c16-pc-g2-readonly-qa-20261126`; G1 accepted earlier. No user content may enter cloud due to S16 privacy. Preserve existing C6 UI, voice and Supertonic cache without modification. See [G3 guide](C16_PC_G3_NOTEPAD_CAPABILITIES.md).

---

## C16-PC-G2 accepted read-only observation checkpoint (2026-11-26)

Owner rerun after fixed PC-specific lease gate: **16/16 G2 tests OK**. Agent Desktop **1.3.1** available on Windows x86_64; probe `read_only_ok`. Negative test with Notepad absent: **0 windows, snapshot command_failed**, expected. With a blank Notepad open: **1 window, 75 accessibility refs**, no click or key input. G1 owner checkpoint remains valid (**11/11**, C16-1 8 passed/1 skipped, S16 92/92, .NET successful + old CS0649, desktop smoke 625/0). No evidence yet for active PC-control/keyboard behavior, camera gestures or live mic/avatar manual QA. Preserve S16 synthetic-only and all previous Capri UI. See [G2 acceptance](C16_PC_G2_AGENT_DESKTOP_OBSERVATION.md).

---

## C16-PC-G2 authorization regression, correction pending owner QA (2026-11-26)

Owner Windows G2 first-run **13/14**, with `test_gesture_lease_is_denied` failing: a valid Gesture lease reached the PC observer's executable lookup. It is a capability isolation bug. Fix now demands active `ControlMode.PC` **and** `lease.mode == PC` plus a valid generation, and tests deny wrong-mode or forged leases before binary lookup. **16 G2 tests await Windows rerun**; do not use this branch for actual PC operations yet. G1 11/11, C16-1 8 pass/1 symlink skipped, S16 92/92, desktop smoke 625/0 and .NET build succeeded. Agent Desktop is not installed on owner Windows as of this log; UIA Notepad behavior is therefore unverified. Maintain `checkpoint/c16-pc-g1-qa-20261126` unchanged.

---

## C16-PC-G2 read-only observation boundary (2026-11-26; QA pending)

New optional `satou/control/agent_desktop_observer_c16.py` must not be called by startup, Chat, Mic, VoiceEngine, memory or personality. Only a separately invoked PC-mode owner with Notepad-only fixed CLI arguments may run `list-windows` or `snapshot`. No UI names/window titles/ref objects enter returned summaries, logs, cloud, memory or GUI. No camera, screenshot, click, typed input, clipboard or MCP daemon is launched. Respect local S16 synthetic-only privacy; follow [C16-PC-G2 owner acceptance](C16_PC_G2_AGENT_DESKTOP_OBSERVATION.md). **G2 owner Windows tests pending**; accepted G1 rollback is `checkpoint/c16-pc-g1-qa-20261126`.

---

## C16-PC-G1 preservation checkpoint (2026-11-26)

New optional modules `satou/control/exclusive_modes_c16.py` and `satou/control/agent_desktop_probe_c16.py` must **not** alter Capri desktop startup, mic permissions, chat routing, bubble, avatar, Supertonic, memory, or S16 synthetic-only guard. Modes begin OFF; no process is started at import. Mode-switching prevents a new controller from starting until the previous engine has acknowledged physical stop/release (actual adapters pending). Cloud screenshot/window-title/tool-data access remains prohibited. Owner automated Windows QA on 2026-11-26: 11/11 P1a tests passed; C16-1 8 passed/1 symlink skipped; 92/92 S16 passed; .NET build succeeded with existing CS0649 warning; Desktop Smoke 625/0. Manual Capri voice/avatar and real Agent Desktop/mic/camera tests remain pending. Preserve local untracked backup/workspace data and this checkpoint for rollback. See [PC/Gesture roadmap](C16_PC_GESTURE_ROADMAP.md).

---

# Capri regression baseline — preserve features before every new branch

**Established:** 2026-11-26, C16-1 integration audit.  
**Purpose:** durable inventory and recovery guide so later AI/provider work does not silently remove existing Capri features. This is a source/documentation baseline, **not** a claim that every item has passed live Windows QA.

## Version lineage and recovery anchors

| Stable checkpoint | Branch / reference | Evidence & meaning |
| --- | --- | --- |
| Earlier accepted Capri confirmation UI | `feature/s15-c6-8-3-compact-actions-quick-correction` | Owner accepted compact four buttons / bubble and Quick Input path in C6.8.3 visual feedback; noisy STT not accepted as solved |
| Spoken review | `feature/s15-c6-10-capri-spoken-review-bubble` | Natural local Supertonic confirmation restored with cancellation; owner later reported functioning audio |
| Audio-template cache | `feature/s15-c6-12-capri-confirmation-audio-cache` | 29 default Capri confirmation variants; prior Windows 9/9 cache + 6/6 spoken review, MISS 14.75s vs HIT 3.42s reported in project history |
| Dock/avatar z-order | `feature/s15-c6-13-dock-seat-overlay-precedence` | Seated Capri should remain in front of own dock, confirmation panel may overlap dock; prior visual feedback favorable, .NET build/smoke/visual signoff for exact change not established |
| S16 model/provider experiments | `feature/s16-a9-local-qwen-persona-qa` | Owner **92/92** S16 A1–A9 Python tests; Satou manually tested local Qwen. **Not** proof that Capri cloud/desktop runtime is ready |
| Current safe audit branch | `feature/c16-1-capri-runtime-chat-audit` | Audit only: no production Chat/Mic/provider/GUI behavior change; owner native tests pending |

Git branches and these docs are checkpoints, **not a backup of untracked user data**. Keep local workspace, `.env`, voice packs/assets and backups separately.

## Protected features by surface

| Area | Contract to preserve | Source / existing checkpoint |
| --- | --- | --- |
| Capri avatar | Gravity and float/seat/window-follow behavior, Sprite animations, idle glitch, right/left facing, dock/hover topmost and visual occlusion policy; no spontaneous physics reset during chat | `AvatarForm.cs`, `CompanionScenePolicy`; S15 C6.13 |
| Capri appearance | Capri Night City dock and menu; Satou modern dark Settings styling remains distinct. Do not mix personality-exclusive settings or expose removed legacy settings | Existing Settings/dock implementation; owner's visual feedback |
| Chat | Compact chat composer, pending request IDs, response streaming, controlled display, user opened full Chat, scroll/draft/reposition preservation | `ChatPanel.cs` |
| All Chat | All Chat shares ChatPanel's **single** history/request state; no duplicate model calls; user-opened All Chat takes precedence over bubble | `ChatPanel.cs`; C5.7/C6 |
| Bubble | CapriAnswerBox is a passive answer presentation surface; don't create second response/approval authority or overwrite history; left/right/top positioning as available | `CapriAnswerBox.cs`, `AvatarForm.cs`; C5.7/C6.8.3 |
| Quick Input | Short right-click mini-composer works for ordinary typed Chat; its `Ketik Ulang` voice correction mode must **not** call `chat.submit`; preserve unsent drafts | `CapriQuickComposer.cs`; C6.8.3 |
| Voice recorder | F9 and GUI Mic share **one authoritative Python recorder**; phase-gated mic toggle, no duplicate rapid clicks; manual Mic default unless experimental toggle explicitly enabled | `VoiceEngine` `satou/voice/engine.py`, `CapriMicControlPolicy`; C6.7.4 |
| Voice confirmation | Natural prompt visible in same Capri bubble; four compact Night City buttons only (**Bicara Lagi / Ketik Ulang / Benar / Batal**); F7/F8/F9/ESC work; transcript edit requires owner validation and final Benar | `CapriVoiceConfirmationPopup.cs`, `AvatarForm.cs`, VoiceEngine; C6.8.3 / C6.10 |
| Confirmed voice answer | Accepted voice response streams into existing bubble, not forced Chat/All Chat open; private transcript not silently approved | `guiMicBubblePending`, `guiMicQuestionAccepted` and `CapriAnswerChanged` |
| Mic silent/noise handling | No fixed 8-second cutoff while speech is ongoing; speech-aware inactivity stop, cancellation, noisy input and manual stop must be audited | `satou/voice/mic_silence_policy.py`; previous owner reports showed regressions; **not declared resolved** |
| Supertonic | Keep separate voice presets Satou/Capri, TTS cancellation and progressive playback behavior; don't overlap review and answer speech | `satou/voice/tts.py`, `satou/voice/supertonic_backend.py` |
| Cached confirmation audio | 29 default Capri spoken templates; persistent cache **only** for fixed phrases; dynamic Whisper text is transient and never cached as reusable WAV; cache corruption fallback and cancel safety | `satou/voice/confirmation_cache.py`, `audio_cache_store.py`; C6.12 |
| Tool permissions | Tool previews require existing local authority and explicit user approval; no model output, bubble or voice transcript grants tool permissions | `satou/desktop_bridge/voice_feed.py` / `VoiceEngine`; S16 A2 guard |
| Provider privacy | Capri typed Chat, voice, screens, files, memories and tools remain local under S16 synthetic-only contract; no real private text to Groq; no implicit API-key activation | `satou/core/provider_privacy_contract_s16.py`, S16 A2–A4 |
| Memory/personality | Capri character identity/personality separate from Satou and from speculative/perception memories; preserve user confirmation and humanized interaction | `satou/core/characters.py` and existing memory implementation |
| User local files | Preserve `.env`, two `.env.backup*`, voice assets, manifests, benchmarks, scripts and workspaces; never mass-stage, reset or clean | Owner Windows Git status |

## Minimum regression matrix (repeat after changing runtime, provider, voice or GUI)

1. **Python policy/bridge:** `python -m unittest discover -s tests -p "test_s16_a*.py" -v` (owner's baseline: 92/92 on A9); `python -m unittest discover -s tests -p "test_c16_1_capri_integration_audit.py" -v` (target 9/9).
2. **Capri voice/audio:** `python -m unittest discover -s tests -p "test_s15_c6_12_confirmation_audio_cache.py" -v`; `python -m unittest discover -s tests -p "test_s15_c6_10_capri_spoken_review.py" -v`; `python -m unittest discover -s tests -p "test_s15_c6_8_voice_confirmation_popup.py" -v`.
3. **Native Windows UI:** `dotnet build apps/satou-desktop/Satou.Desktop.csproj` and `dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj`.
4. **Live Capri session:** `python main.py --voice --avatar --character capri`. Test manual/confirmed mic, noise/silence, repair correction, bubble, Chat/All Chat, hover/dock seating, voice overlap/cancel, and settings save. Never infer success from Python unit tests.
5. **Privacy/rollback:** Simulate a failure/rejected request: no cloud call, duplicate request, hidden memory write, shadow tool request, stuck mic, duplicate audio or destroyed local draft.

## Known acceptance gaps — do not silently mark fixed

- C6.13 real dock/avatar foreground and confirmation popup geometry across monitors still need explicit Windows .NET and screenshot acceptance.
- Speech-aware Mic noise/8-second cancellation had owner-reported regressions. Subsequent patches may exist, but **no acceptance log proving this issue is fully resolved is included in this C16-1 checkpoint**.
- S16 Groq Cloud is **synthetic-only**. Capri cloud natural chatting and automatic Qwen fallback are not active or approved.
- Owner's S16 A9 **92/92** refers to Python local tests/terminal chat, **not** Capri visual/device full regression.
- A new source marker audit passing means source structure is still present; behavior and privacy must be verified separately.

## Required documentation with every future Capri implementation

Update `docs/PROJECT_STATUS.md` and link a dedicated milestone document recording: (a) originating branch/commit; (b) **what changed vs unchanged**; (c) evidence for root cause and accepted behavior; (d) actual tests user ran vs still pending; (e) source privacy and tool permission impact; (f) safe rollback branch; (g) state of all protected features above. Do not delete older milestone documents merely because the implementation evolved. If a feature appears missing, compare this inventory and prior checkpoint before coding a replacement.

## Safe Git recovery

Stop the Python/desktop process before switching, then inspect:

```powershell
git status --short --branch
git branch --show-current
git log -1 --oneline
git fetch origin
```

Switch only if no tracked user modifications would be lost. To inspect old code without switching, use `git show origin/feature/s15-c6-13-dock-seat-overlay-precedence:apps/satou-desktop/AvatarForm.cs` or `git diff origin/feature/s15-c6-13-dock-seat-overlay-precedence -- apps/satou-desktop/AvatarForm.cs`. To return to a safe existing branch without destructive cleanup, use `git switch feature/s16-a9-local-qwen-persona-qa` if it exists locally, or `git switch --track origin/feature/s16-a9-local-qwen-persona-qa`. Do not overwrite untracked private files. Inspect any needed audio cache under `workspace/audio_cache/confirmation/capri/` before deleting anything.
