# H39-D1 — Optional local companion initiative preflight (SHADOW ONLY)

**Date:** 2026-11-28 (Asia/Jakarta)
**Branch:** `feature/h39-d1-companion-initiative-shadow-gate`
**Base:** G25 owner QA accepted at documented commit `175f4ba56f324d837d29a02cbe997b8ae4103406`.
**Scope:** Pure, opt-in, local-only eligibility policy for future Capri proactive interactions. No runtime scheduling, outbound messages, audio, notification, camera, screenshot, memory read, SQLite write or OS input.

## Why this follows G25

Gesture roadmap G17–G25 has been owner QA accepted (Windows evidence: 15/15 automated stages; gesture regression 1587/1587; avatar smoke 989 checks, 0 failures; owner-reported native manual M01–M12 all PASS). These observations belong to the **previous pinned commit**. No release, merge or tag is implied. H35-F/UI-R5 and earlier H39-C groundwork already exist in this Git lineage. H39-D and H39-E followed by H40 are the remaining roadmap priorities; H36–H38 and external integrations are deferred.

The existing `satou/memory/natural_initiative.py` affects **replies to submitted user turns**, not permission to interrupt the desktop. H39-D concerns a different proactive-action risk and must not treat reactive hint eligibility as user authorization.

## Implemented scope

- New pure module `satou/core/proactive_gate_h39d1.py`: immutable `ProactiveSnapshot` with owner-supplied state, and `evaluate_proactive_candidate()` returning a fixed-code immutable `ProactiveDecision`. It performs no IO.
- Default OFF. Exact prerequisites: explicit owner opt-in, `capri` in `companion` mode, `local` route, session ready, and voice idle. Reject cloud, fallback, missing/unknown states.
- Fullscreen, modal, pending tool approval, active gesture control, or user idle under **10 minutes** veto. One candidate/day and at least **8 hours** since the previous candidate. Passing only indicates a possible **shadow** candidate, not delivery permission.
- Timezone-aware local time is mandatory. Quiet hours default `22:00-07:00` (compatible with UI-R5 format); a malformed value fails closed. Equal endpoints (e.g. `00:00-00:00`) disable the quiet window.
- No unprompted conversation is sent and no personal message, screen text, memory, or tool argument enters the policy. There is no model or GUI/runtime import of this module yet.
- **18/18 isolated offline Python unit tests PASS** in a synthetic standalone environment. **The new branch's G9 suite, Windows .NET build, desktop smoke and physical acceptance have NOT been rerun**; G25 result totals are past evidence, not new H39-D1 test evidence.

## Windows owner verification (no camera/OS input)

~~~powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/h39-d1-companion-initiative-shadow-gate
python -m unittest discover -s tests -p "test_h39d1_proactive_gate.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet build --no-restore apps/satou-desktop/Satou.Desktop.csproj
dotnet run --no-restore --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
~~~

If the branch already exists locally, use normal `git switch` and `git pull --ff-only`. Do not auto-merge, auto-tag, reset, `git clean`, or remove untracked files or local G25 evidence.

## Next scope after verification

**H39-D2:** distinct owner-authoritative lifecycle and disabled-by-default UI configuration; must have fresh owner acceptance before any genuine proactive suggestion is shown. Add last-second checks, STOP, clear opt-out, no cloud, and no delivery during any gesture/mic/tool/modal/fullscreen/quiet-hours flow. Shadow candidate eligibility is **not** delivery consent.

**H39-E:** TTS first-audio latency and avatar voice reaction sync.

**H40-A–E:** GUI lifecycle recovery, CPU/VRAM/performance budgets, privacy/data integrity and migration, Windows QA, explicit release decision.
