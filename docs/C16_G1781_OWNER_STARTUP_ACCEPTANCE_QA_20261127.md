# C16-G17.8.1 — Owner confirmed gesture startup works; Python QA mock repair

**Recorded:** 2026-11-27, Asia/Jakarta
**Branch (resume):** `feature/c16-g17-8-1-qa-stability-checkpoint`
**Base production runtime:** `feature/c16-g17-8-prelock-native-import`
**Implementation:** Test-only mock repair plus durable progress documentation; no modification to production gesture runtime, G15 consent/Stop/F12, Windows input lock, Night City UI, Voice/Mic, Chat or custom settings.

## Verified vs owner-reported observations

### Latest owner message (real-device observation)

Owner explicitly reports **"saya test sudah bisa berjalan gesturnya"** after switching to G17.8 and launching `.\\Start-Capri-Full.cmd`. **Record this as owner-reported real native gesture startup SUCCESS** and preserve G17.8 consent-first native library preloading as the working startup baseline.

The screenshot attached alongside this report still displays **`OFF · DIAG G15 timeout | last_stage=opencv_loading | env_flags=00000000 | camera=OFF`**. That label comes from the **old G17.7 doctor**, and is **not evidence the newly claimed G17.8 real gesture attempt failed**. The uploaded terminal log ends at Voice ready and contains no camera/ACTIVE/Stop/scroll/pointer event from the owner's new real test. These facts are consistent with an independently run successful physical gesture session reported by the owner but do not establish the separate detailed safety acceptance conditions.

**Important qualification:** Do **not** claim all of G17 is accepted until actual cursor slow movement, fist scroll (cursor stationary), F12/STOP release, no held buttons and camera shutdown are confirmed. The owner's startup success itself should not be downgraded to BLOCKED. Track **STARTUP OWNER-REPORTED WORKING; full G17 input/stop acceptance PENDING**.

### Exact Windows results from attached 205-line terminal log

- Git: checked out **`feature/c16-g17-8-prelock-native-import`** using `git fetch origin` and `git switch --track`; local untracked owner files still present and should **never** be deleted, swept into commits, overwritten or cleaned.
- G17.8 focused Python `test_c16_g178_prelock_native_import.py`: **10 tests, 6 OK + 4 ERROR**, NOT PASS.
- Full curated offline G17.8 suite: **fails** on the exact same 4 errors (earlier 682 tests all pass); do **not** record `692/692 PASS`.
- Desktop smoke: **691 checks/0 failures PASS** on Windows.
- `.NET build`: **SUCCESS**, one pre-existing `SettingsForm.receiveFacts` **CS0649** warning.
- `.\\Start-Capri-Full.cmd`: Capri Voice ready, Whisper and Supertonic loaded. Logs still use legacy `model=gemma3:4b` rather than planned Groq Companion provider; unrelated provider-routing discrepancy remains open.

### Root cause of four Python test ERRORs (not four runtime errors)

The four affected tests are:
1. `test_import_failure_before_lock_is_sanitized_and_denied`
2. `test_opencv_failure_cannot_start_stop_thread_or_camera`
3. `test_real_order_is_consent_then_preload_then_lock_and_run`
4. `test_stop_buffered_during_import_prevents_any_lock_or_camera`

They patched the process-global `importlib.import_module` via `patch("satou.control.gesture_runtime_g14.importlib.import_module", ...)`. Because Python's `importlib` module is shared, `unittest.mock.patch` itself calls the overwritten import function while trying to resolve subsequent dotted patch targets: `AttributeError` / `KeyError: 'satou'` / synthetic `OSError` then occur **during fixture setup, before the code under test runs**. This explains the error mode in the user's Windows trace; it does not imply native OpenCV remains broken.

**G17.8.1 fix:** patch only `satou.control.gesture_runtime_g14._capri_preload_dependencies`, with a delegating side effect `_capri_preload_dependencies(tuning, importer=fake_import)`. This preserves the actual native-preload logic for success and failure checks without monkeypatching the global import resolver. **Only this test file is changed** in runtime/test source. Existing 10-test count is unchanged and remains to be rerun on Windows.

## Owner Windows validation of saved G17.8.1 branch (PENDING)

Keep the working production gesture configuration and G15 manual approval. Close previous full Capri / gesture before switching branches; **do not** run `git clean`, `git reset --hard`, sweeping `git add .`, force-push, delete owner backups, or reinstall packages.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g17-8-1-qa-stability-checkpoint

python -m unittest discover -s tests -p "test_c16_g178_prelock_native_import.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
```

Expected targets, **NOT observed** after repair: G17.8 focused **10/10**, curated offline **692/692**, desktop smoke **691** (owner already observed 691 on previous branch), desktop build succeeds (known CS0649). If focused tests still ERROR, fix QA without changing the working production startup.

**A second native camera start is not required to prove a test-only patch**, because the G17.8.1 branch does not change production runtime. Once offline QA passes, if the owner wants to accept all of G17, conduct a deliberately safe short acceptance on Notepad empty, left/right holds OFF: verify hand motion, index-only cursor, open palm freeze and release, fist scroll without moving cursor, F12/Stop returns OFF, no held buttons, camera released. Save exact results in this file and the project tracker.

## Durable milestone / next work

- **G17.8 production startup:** OWNER-REPORTED WORKING (do not regress by reverting to G17.7).
- **G17.8.1 Python QA fix:** COMMITTED / WINDOWS PENDING.
- **G17 desktop smoke/build:** OWNER PASS (691/0, build CS0649).
- **G17 full native cursor/scroll/Stop acceptance:** PENDING confirmation; no blanket G17 COMPLETE claim.
- **G18–G25** pose recognizer, user-customizable mappings, Night City camera preview ON/OFF/position/size, typed `Mulai Gesture`, slash popup, mic PTT and shortcut actions: still ROADMAP, not implemented.
- **Separate model-routing discrepancy:** Capri Full log `model=gemma3:4b`, planned Companion Groq; audit separately, not required to save working gesture startup.

**Resume branch:** `feature/c16-g17-8-1-qa-stability-checkpoint`.
**Primary tracker:** [C16_GESTURE_PROGRESS_TRACKER.md](C16_GESTURE_PROGRESS_TRACKER.md).
**Status:** [PROJECT_STATUS.md](PROJECT_STATUS.md).
