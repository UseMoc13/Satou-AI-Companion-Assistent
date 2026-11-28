# C16-G25 — Final QA & Stable Checkpoint (candidate; not released)

**Date:** 2026-11-28, Asia/Jakarta
**Branch:** `feature/c16-g25-final-qa-stable-checkpoint`
**Pinned previous baseline:** G24.6c commit `23dcfad8b9ad8956145abb324d3cf11ffc9ccf7f`
**Source branch:** `feature/c16-g24-6c-hold-first-cursor-motion`
**Current status (latest evidence):** **G25 WINDOWS AUTOMATED QA PASS AND OWNER MANUAL M01–M12 PASS; RELEASE DECISION PENDING.** No merge, tag or formal stable release is implied.

## Latest owner G25 Windows acceptance — 2026-11-28 WIB

**Evidence provenance:** Owner supplied native Windows PowerShell output after the original synthetic contract-mock repair. Git branch `feature/c16-g25-final-qa-stable-checkpoint`, tested commit `2a4986b653ae3f6cef9345154929cf5dbe5d7f7a`, pinned baseline `23dcfad8b9ad8956145abb324d3cf11ffc9ccf7f`. Local preserved evidence: `benchmarks/g25-checkpoints/20261128T093558Z-8a97a76884/`.

**Automated Windows results observed in owner logs:** all **15/15 stages PASS** with required markers and exit code 0, including Python syntax, G25 contract tests **15/15**, all 10 focused suites, G9 curated regression **1587/1587**, .NET build, and avatar desktop smoke **989 checks / 0 failures**. The first evidence folder `20261128T093110Z-821aa4d77d` remains the historical failed first attempt. No need to rerun merely to change the status label.

**Owner-reported native manual acceptance:** all **12/12 PASS** on 2026-11-28, reported explicitly after the offline run:

| ID | Scenario | Result |
|---|---|---|
| M01 | START consent / F12 emergency STOP | **PASS (owner reported)** |
| M02 | Neutral Rearm 150ms and Hold-first pointer movement | **PASS (owner reported)** |
| M03 | Left Hold + cursor move + release | **PASS (owner reported)** |
| M04 | MaxHold and Auto Rearm ON/OFF | **PASS (owner reported)** |
| M05 | Rate Limit, Cooldown and custom feedback | **PASS (owner reported)** |
| M06 | Physical handoff, tracking loss and pose change | **PASS (owner reported)** |
| M07 | Night City / Modern Black preview and HIDE/OFF | **PASS (owner reported)** |
| M08 | Mic Hold-to-Talk and keyboard slots 1–5 | **PASS (owner reported)** |
| M09 | F12 while Drag / Mic / Preview active | **PASS (owner reported)** |
| M10 | Settings persistence after restart | **PASS (owner reported)** |
| M11 | Cursor performance with Preview ON/HIDE | **PASS (owner reported)** |
| M12 | Recovery after minimize / close / app switch | **PASS (owner reported)** |

**Important evidence separation:** `summary.json` from the automated offline collector correctly says `native_camera_and_input_tested=false`, `owner_manual_acceptance=PENDING`, `stable_release_approved=false`, and `automated_status=PASS_PENDING_MANUAL`, because that offline script cannot operate real camera or OS input and ran before the owner provided manual results. **Do not edit, overwrite or reinterpret that immutable generated summary**. The subsequent owner's 12 real-device PASS assertions are documented here as separate acceptance evidence; they are not independent telemetry captured by the offline runner.

**Decision:** G25 **QA ACCEPTED** at the pinned tested commit. Formal stable release, tagging, and merge to the default branch require an explicit separate owner decision and final Git review; none are authorized merely by these test results. Preserve untracked files, private backups, settings and local evidence. No gesture runtime, camera, OS input, source tests or tool behavior was modified as part of this documentation update.

---



## Historical: G25 fixture repair — checkpoint contract failed on first owner run

**Reported Windows evidence:** owner successfully checked out G25, `python_syntax: PASS` and `g25_contract: FAIL` on the **first** automated run. Evidence folder was `benchmarks/g25-checkpoints/20261128T093110Z-821aa4d77d/`. No focused gesture, G9, .NET build, or smoke stages were reached in that run. The `-DryRun` plan printed previously was only a command preview, not a verified build.

**Reproduced root cause in isolated local synthetic tests:** the Git provenance fixture in `tests/test_c16_g25_checkpoint_contract.py` mocked `git merge-base --is-ancestor` as a three-argument call, but `read_provenance()` actually calls the correct four-argument `git merge-base --is-ancestor <G24.6c SHA> HEAD`. Four mock-backed tests failed with `AssertionError: Unexpected git call`, unrelated to gesture or Windows device input. The patch now matches the complete four-argument call, enforcing the exact pinned `BASE_COMMIT` and `HEAD`; the real ancestry check is **unchanged**. Reproduction after patch: **15/15 checkpoint contract tests PASS locally** (non-Windows synthetic environment). **Owner Windows retest still required** to confirm exactly the same outcome there.

Additionally, `scripts/g25_windows_checkpoint.ps1 -DryRun` no longer claims `Automated evidence collected`; a successful dry-run correctly reports **no tests or evidence were produced**. This is a wording correction, not an input/camera behavior change. No user files, `.env` backups, untracked assets, live mapping, or prior checkpoint evidence were modified; only the current G25 Git branch received two small file commits.

**Safe retest on the existing G25 branch** (no new branch or `--track` needed):

```powershell
git status --short --branch
git pull --ff-only
python -m unittest discover -s tests -p "test_c16_g25_checkpoint_contract.py" -v
powershell -ExecutionPolicy Bypass -File .\scripts\g25_windows_checkpoint.ps1
```

If the focused contract fails again on Windows, review **only** `g25_contract.log` from the newest evidence directory, or send a sanitized traceback. Leave the prior failed evidence folder intact. The expected G9 1587/1587, avatar smoke 989/989, and 12 manual real-device cases remain **PENDING**, not silently promoted to PASS.

---

## Owner acceptance received for G24.6c

On this turn, the owner reported **"sudah baik"** for the preceding Hold-first Cursor Motion improvement and asked to continue and save documentation. This is qualitative owner confirmation of the feature behavior, **not** a new `1587/1587` / `989/989` automated Windows log. G24.6c's source and previous documents label those numerals as targets; do not silently upgrade them to actual PASS.

The G24.6c stable candidate preserves:
- Night City / Modern Black settings, Capri avatar, dock, camera preview hover controls and HIDE/ON/OFF behavior.
- Index Only (or configured neutral) 150ms rearm, Hold prepress pose jitter tolerance, and custom near-cursor Rearm/Hold/Cooldown/Rate/Handoff feedback.
- Trigger-only mouse actions, bounded Hold, drag and scroll, Mic Hold/Release, F12/STOP, 5 keyboard slots, and explicit consent for any gesture OS injection.
- G24.6b optional Left Hold+MoveCursor Auto Drag (OFF for legacy profiles), dual click/drag budgets, max repeats, and release-before-repeat.
- G24.6c optional `CursorMoveWhileHoldingOnly`: when ON, mouse DOWN must really succeed before pointer moves; legacy JSON defaults OFF.

**Do not rewrite live gate behavior** merely to force a release checklist PASS; report any physical regressions independently.

## G25 scope completed in this branch

1. **Deterministic checkpoint collector:** `scripts/g25_checkpoint_qa.py` (also available through `scripts/g25_windows_checkpoint.ps1`)
   - Accepts only the exact G25 branch descended from pinned G24.6c commit. Refuses tracked dirty files but NEVER resets/reverts them. Untracked local backups, assets, .env variants and existing `benchmarks/` files remain untouched.
   - Uses fixed offline commands (no shell injection, arbitrary document-supplied arguments or web calls) for Python compile, G25 self-tests, focused hold/drag/auto-rearm/feedback/preview/theme/keyboard/mic regressions, curated G9, .NET desktop build, and avatar smoke.
   - `dotnet build --no-restore` / `dotnet run --no-restore` prevent restore-time network requests; dependencies must already be available locally.
   - Stops on the first failed stage, never fabricates a PASS based solely on exit code when G9/smoke success markers are missing.
   - Writes a NEW timestamp-and-nonce folder in `benchmarks/g25-checkpoints/`, containing one local log per stage, `summary.json`, and `README.txt`. This generated folder is also explicitly listed in `.gitignore` to prevent accidental Git staging of local test evidence. It does not overwrite existing evidence, alter source, tag, release, merge, launch webcam, or use OS input.
   - `summary.json` records commit/branch/target counts and stage statuses only. Full test logs stay LOCAL and may contain file paths; review before choosing whether to share. It never auto-uploads logs or private data.
   - Even with all tests green, output is `PASS_PENDING_MANUAL`, explicitly `stable_release_approved=false` and `owner_manual_acceptance=PENDING`.
2. **Checkpoint self-test:** `tests/test_c16_g25_checkpoint_contract.py` (15 synthetic-only assertions) checks fixed scope, clean tracked provenance, branch/ancestor guards, dry-run, no user file overwrites, non-Windows refusal, pass-marker enforcement, and fail-closed result handling. This suite is run separately, **not added to the frozen G9 denominator**.
3. **QA freeze:** existing curated G9 remains **1587** and existing avatar smoke remains **989**. These are expected results only; expanding the frozen denominator merely to make this checkpoint look newer would invalidate the baseline.

## How to run on the owner's Windows machine

Before checkout, stop the active gesture via F12/STOP and close Capri to avoid native input/device locks. Do not delete untracked files.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g25-final-qa-stable-checkpoint

# Preview the command plan without running any tests:
powershell -ExecutionPolicy Bypass -File .\scripts\g25_windows_checkpoint.ps1 -DryRun

# Collect safe offline QA evidence and actual result markers:
powershell -ExecutionPolicy Bypass -File .\scripts\g25_windows_checkpoint.ps1
```

If local branch already exists, switch to it normally and `git pull --ff-only`. The checkpoint aborts if tracked working tree modifications are present. In that case preserve those modifications and commit them intentionally or stash using your own review process. **Never execute `git clean` or `git reset --hard` automatically.**

Check the printed evidence folder in `benchmarks/g25-checkpoints/<UTC>-<nonce>/`:
- `summary.json`: each stage must be `PASS` and final `automated_status=PASS_PENDING_MANUAL`.
- `g9_offline.log`: actual marker must read `[C16-G9] PASS: total=1587/1587; camera=OFF; cursor_moves=0; cloud=OFF.`
- `desktop_smoke.log`: actual marker must read `PASS: [AVATAR SMOKE] checks=989 | failures=0`.
- Build exit code 0, ideally no newly introduced warnings beyond known historical CS0649; zero exit is necessary but warning review is separate.
- `focused_01.log` through `focused_10.log` and `g25_contract.log` must contain real test passes. This runner does **not** claim physical camera or Windows injection acceptance.

On Windows if `--no-restore` fails from missing local .NET restore assets, treat the checkpoint as **blocked**, not passing; restore dependencies intentionally through your standard offline/approved build process, then run a new evidence collection. Do not silently enable network access in this script.

## Manual native acceptance matrix — REQUIRED before stable label

Do these deliberately with a benign empty Notepad/document and private local camera. Test the configurations the owner actually uses; do not simulate a PASS from synthetic assertions.

| ID | Real-world check | Acceptance |
|---|---|---|
| M01 | Explicit START consent and F12 emergency STOP | No OS injection before consent; STOP releases any synthetic LEFT/RIGHT key/button |
| M02 | Rearm / Horns Hold before pointer motion | Index-only 150ms then Horns; Hold-first ON starts DOWN before movement |
| M03 | Left Hold + Move cursor after DOWN | Moves while held; no pre-DOWN jump, instant UP after pose loss |
| M04 | MaxHold + Auto Rearm (ON/OFF) | UP at cap, cursor frozen during delay, no excess repeats; OFF behaves normally |
| M05 | Rate & cooldown with custom state text | Only actual denied action says Rate Limit; Rearm/Hold do not claim quota exceeded |
| M06 | Physical pointer handoff, tracking gap and changed pose | No auto-repeat, stuck button or unauthorized focus change |
| M07 | Camera preview Night City / Modern Black hover & HIDE/OFF | Buttons close cooperatively; HIDE and OFF do not steal pointer/focus |
| M08 | Mic Hold-to-Talk and keyboard slots 1–5 | Normal capture/release/shortcuts, no inadvertent key hold |
| M09 | F12 while drag/mic/preview active | Release/cleanup without zombie camera or synthetic inputs |
| M10 | Settings persistence and restart | Profile/labels/font/theme/Hold-first/Auto-Rearm retained; old JSON defaults remain OFF |
| M11 | Performance soak with camera preview ON/HIDE | Cursor does not progressively jitter; frame rate and microphone remain usable |
| M12 | Emergency recovery after minimize/close/app switch | Real device locks and overlay released; explicit new START required |

Record **PASS / FAIL / NOT TESTED** for each, date, device environment and notes **locally**. The owner should confirm manual results explicitly. No script writes a fake manual PASS.

## Conditions before final stable checkpoint

- All G25 automated stages actually PASS on a Windows checkout of the pinned baseline.
- All M01–M12 native checks either PASS or are explained and accepted as scoped limitations by owner, with no safety-critical FAIL.
- No stuck Windows mouse button, lost F12, unauthorized camera/mic activation, bypassed rate limit, or silent rearm after lost hand.
- Clean tracked worktree and a reviewable commit history; preserve private untracked files.
- Only after owner confirmation, a separate explicit merge/release decision can be made. This milestone does **not** create a Git tag, merge to main, or promise stable release in advance.

## Troubleshooting / handoff

If a stage fails, share the sanitized `summary.json` first. For a targeted failure, review and share ONLY the relevant local stage log if it contains no private paths/tokens; otherwise share a sanitized excerpt with the test method and error. Do not treat old G24 PASS figures as evidence of a fresh G25 run.

Next after owner G25 acceptance: decide whether to freeze/merge/tag a stable release; further feature work remains outside this checkpoint and should use a separate branch.
