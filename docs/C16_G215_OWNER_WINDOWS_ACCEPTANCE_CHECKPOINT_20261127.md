# C16-G21.5 Owner Windows Acceptance Checkpoint — 2026-11-27 WIB

**Permanent checkpoint before new G22 implementation.** G21.5 branch: `feature/c16-g21-5-rate-hint-index-tip-cursor-consistency`. Owner shared `Pasted text(20261127-112725).txt` and says **"sepertinya sudah aman"**, asking to save documentation and continue project.

## Exact owner evidence
- `git fetch origin` and `git switch --track origin/feature/c16-g21-5-rate-hint-index-tip-cursor-consistency` succeeded.
- Focused `test_c16_g215_cursor_anchor_rate_hints.py` **18/18 PASS**.
- Curated G9 synthetic offline **915/915 PASS**; `camera=OFF; cursor_moves=0; cloud=OFF`.
- Main `dotnet build apps/satou-desktop/Satou.Desktop.csproj` **SUCCESS**, only pre-existing `CS0649 SettingsForm.receiveFacts`.
- `dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj`: **824 checks / 0 failures PASS**.
- `.\Start-Capri-Full.cmd` started Capri Voice+Chat+Avatar in one session; Voice F9 ready, Supertonic loaded. Existing Python requests urllib3/chardet compatibility warning appeared (not an automatic build failure).
- Owner subjective native feedback: **appears safe**. This is sufficient owner approval to start *separately gated* G22 implementation, but log does **not** give a detailed native matrix for F12 during held buttons, all four landmark anchors, full live back/forward, or all 17 pose mapping outcomes. Do NOT turn those into claims.

## Saved baseline and invariants
- G21.4 default/low configurable min Trigger, Hold, Cooldown 20ms; G21.5 cursor landmark 8/6/5/9 (8 default); accurate neutral vs quota hints.
- 17 pose IDs, G21.3 exact 13→17 migration, single-popup mapping editor, consent modal G20.2, camera OFF unless Mulai, F12/STOP/takeover, UP-only release and active lease guard.
- Rolling rate budgets: clicks 12/30s, drags 4/30s, scroll 100/60s; action rearm independent from rate refill.
- Backup from before G21.5 edits at [C16_G215_PREUPDATE_BACKUP_20261127.md](C16_G215_PREUPDATE_BACKUP_20261127.md), full QA at [C16_G215_RATE_HINT_CURSOR_LANDMARK_QA_20261127.md](C16_G215_RATE_HINT_CURSOR_LANDMARK_QA_20261127.md).
- Do not mutate owner untracked files, .env backups, local mapping JSON and manifests, or force-clean/reset.

## Next milestone
**G22 Forward/Backward** as a new branch from this saved checkpoint. Strictly local mouse XBUTTON navigation, one-shot Trigger-only, only when trusted foreground-window context can be validated, unknown context fails closed. No keyboard, Mic, URLs, browser control, privileged tools, or cloud. Keep navigation mapping OFF by default. New G22 owner Windows QA required before declaring G22 accepted.

G23 Capri Mic hold, G24 restricted keyboard slots and G25 integration remain separately gated/unimplemented at this checkpoint.
