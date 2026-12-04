# C16-G18.1 — Extended hand pose catalog + contact guard + temporal stability (offline-only)

**Date:** 2026-11-27 (Asia/Jakarta)  
**Branch:** `feature/c16-g18-1-extended-pose-classifier-offline`  
**Parent:** `feature/c16-g19-1-3-extended-deadzone-10-200-qa`  
**Status:** source/test/docs committed; owner Windows QA PENDING; NO live OS-action wiring.

## Source and behavior

A **pure, read-only** helper `satou/control/gesture_pose_catalog_g18.py` consumes already-available 21-point MediaPipe-compatible hand landmarks and a 5-finger `FingerPattern` from existing geometry. It does **not** import OpenCV, start camera, read screen, connect to cloud, send keyboard/mouse actions, or decide any real desktop permission. The existing G14/G15/G17.8 physical input path and consent startup remain unchanged. No new pose currently triggers any action.

- Immutable fixed pose IDs: `neutral_none`, `cursor_only`, `fist`, `thumb_index`, `peace`, `open_palm`, `index_only`, `thumb_only`, `ring_only`, `shaka`, `ok`, `horns`, `ily`.
- Finger-state combinations cover the old IDs and new ring-only, shaka (thumb+pinky), horns (index+pinky), ILY (thumb+index+pinky).
- Pose `ok` additionally requires thumb tip to **touch/be within 0.18 palm spans of index tip** and middle, ring, pinky extended while thumb/index are folded in the supplied pattern. Mere finger counts cannot substitute for the physical contact. A thumb+index pattern with the two tips touching returns `neutral_none` (ambiguous) **in this new candidate-only classifier** rather than being mistaken for a future click mapping.
- Invalid hand, malformed fingers or ambiguous confidence return protected `neutral_none`; any unlisted but valid combination yields harmless `cursor_only` candidate. These are LABELS ONLY, not OS actions.
- `StablePoseRecognizer` needs **2+ consecutive frames and at least 150 ms** to promote new candidate. A lost/ambiguous hand immediately resets; protected `open_palm` is immediate; backward time and >250 ms frame gaps reset hysteresis. No action is taken by promotion, and no camera frames/coordinates are persisted.
- G19.1.3 parent introduces **independent 10–200% thumb-on-palm deadzone** horizontal and vertical, preserving defaults 100/100 and fixing G9 suite 702→713. G18.1 adds 16 more synthetic tests, bringing curated total to **729**. Full G19 mapping and live pose display remain future work.

## Actual prior owner Windows evidence

- **G19.1.2** owner focused Python **11/11 + 10/10 PASS**; desktop smoke **706 checks/0 failures PASS**; .NET desktop build **SUCCESS** with pre-existing `CS0649`. User reports customized deadzone working; `Start-Capri-Full.cmd` reached F9-ready. 
- G19.1.2 **G9 curated offline FAILED** at fixed-count self-check (expected 702 vs allowlist 713). Other suites after that point were never executed in that run. This is the reason G19.1.3 patched the self-check; **713 full PASS has not been observed yet.**
- **G19.1.3 and G18.1** new code has **no owner Windows validation yet**. Current expected 729 is a target, not PASS.

## Exact owner Windows QA command (no camera or OS input)

Stop Capri/gesture processes cleanly, preserve all untracked backups and personal files:

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g18-1-extended-pose-classifier-offline

python -m unittest discover -s tests -p "test_c16_g181_extended_pose_catalog.py" -v
python -m unittest discover -s tests -p "test_c16_g191_deadzone_visual_contract.py" -v
python -m unittest discover -s tests -p "test_c16_g192_vertical_deadzone_contract.py" -v
python -m unittest discover -s tests -p "test_c16_g9_offline_qa_bundle.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
```

**Targets (UNVERIFIED):** new G18.1 **16/16**, existing G19.1 10/10 + G19.1.2 11/11, meta G9 4/4; curated **729/729**, camera OFF, cursor_moves 0, cloud OFF; desktop smoke **708 checks / 0 failures**, .NET build PASS (old CS0649 may remain).

If these pass, open **Settings → CAPRI AVATAR → Gesture Control** with gesture OFF; visually confirm horizontal and vertical independently accept 10/100/200, change cyan polygon accordingly, and persist after Save and reopening. **Do not start real new pose actions yet**: G18.1 is not connected to the existing gesture runtime, and planned G19 custom pose mapping / Night City live pose preview are not implemented.

## Acceptance / next work

1. **G19.1.3:** owner 10/200 Settings and regression acceptance required, and G9 aggregate fixed.
2. **G18.1:** static pure classifier and read-only test contracts accepted only after focused + curated offline PASS. Neither confidence thresholds nor live pose recognition has been calibrated with real camera; future G18.2 read-only pose preview/rotation safety audit must come first.
3. **G19.2+ (next):** versioned per-pose action mapping + Night City editor with safe default migration; no new click/hold/keyboard/mic until G20 permission and G21 dispatcher pass their own safety gates.
4. **Safety:** preserve exact typed G15 consent, F12/Stop/release, no auto-camera, 150 ms readiness, current cursor/scroll default behaviors. Existing Capri Cloud provider log `gemma3:4b` vs desired Groq is a separate S16 routing issue. Keep local untracked files intact.

[Tracker](C16_GESTURE_PROGRESS_TRACKER.md) · [Status](PROJECT_STATUS.md) · [Roadmap](C16_G17_GESTURE_CUSTOM_ACTIONS_ROADMAP_20261127.md).
