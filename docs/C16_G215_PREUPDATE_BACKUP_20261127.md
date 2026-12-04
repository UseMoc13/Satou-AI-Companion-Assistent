# C16-G21.5 PRE-UPDATE BACKUP — 2026-11-27 WIB

**Immutable pre-edit baseline for user request**. Branch `feature/c16-g21-5-rate-hint-index-tip-cursor-consistency` was created from `feature/c16-g21-4-trigger-hold-20ms-pose-reliability` before any code changes.

## Latest owner Windows verification (log 20261127-110709)
- G21.4 focused **19/19 PASS**.
- G9 curated offline **897/897 PASS**, camera=OFF, cursor_moves=0, cloud=OFF.
- .NET desktop build **SUCCESS** (unchanged historical CS0649 warning).
- Desktop smoke **818/0 PASS**.
- Capri Full launched to F9 ready. This verifies startup but **not** independent real-camera mouse-action safety/release acceptance.
- Owner now reports 3 gesture types (Shaka + two three-finger patterns) displaying **"OPEN PALM then retry after limit"** in preview despite pose recognition, and unintended cursor drift when opening different fingers.

## Source-confirmed root causes
1. `satou/control/gesture_runtime_g14.py` paints the exact same `"OPEN PALM then retry after limit"` string for `mapped_requires_neutral`, `mapped_action_rate_limit`, `mapped_scroll_rate_limit`, `hold_safety_limit`, `scroll_hold_cap`. Therefore **a neutral-rearm requirement can be mislabeled as an actual quota**. Rate limits do remain real: 12 button actions / 30s, 4 drag starts / 30s, 100 scroll / 60s; refill only after elapsed window + deliberate rearm.
2. `satou/control/gesture_mapping_gate_g193.py`: mapped action `move_cursor` uses palm / landmark **9** while mapped moving mouse action uses index fingertip **8**. `satou/control/gesture_three_modes_g14.py` legacy MOVE uses landmark 9 but legacy click uses 8; coordinate-source changes can cause perceived drift if fingers change.
3. No evidence that the backend secretly triggers gestures while restricted; exact session status should distinguish `mapped_requires_neutral` from `mapped_action_rate_limit`, etc.

## Next work gate (not yet implemented at time of this backup)
- Add safe state-specific preview hints. Neutral rearm => tell user to hold OPEN PALM for 150ms; true click/drag/scroll quota => show **correct remaining seconds** and explicit OPEN PALM rearm; hold cap and scroll cap => clearly describe hold reset.
- Preserve genuine rate caps, never grant extra clicks, never auto-trigger after rate refill, no weakened action activation or F12/STOP/synthetic button UP behavior.
- Use fingertip landmark 8 for **all cursor-moving** pose modes in mapped and G14 fallback, leaving scroll palm landmark 9 and Open Palm/no hand stationary; retain smoothing and reset-on-mode-switch.
- Add pure fake-only tests for status semantics, consistent tip anchor, no cursor movement during scroll/release, quotas and F12; update curated G9 fixed count carefully.
- Update `PROJECT_STATUS.md`, `C16_GESTURE_PROGRESS_TRACKER.md` and new QA handoff, retain G21.4 backup.
- **Never** `git clean`, `git reset --hard`, force-push, or modify owner untracked backups/profile JSON, voice/chat/data files.

**Native Windows QA pending** until owner sends latest run; do not claim verified improvement.
