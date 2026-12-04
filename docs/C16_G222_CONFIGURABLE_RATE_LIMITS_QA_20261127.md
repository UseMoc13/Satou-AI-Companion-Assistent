# C16-G22.2 — Adjustable bounded rate limits + accurate rearm/trigger display

**Date:** 2026-11-27 (Asia/Jakarta)  
**Branch:** `feature/c16-g22-2-responsive-gesture-rate-clarity`  
**Parent:** `feature/c16-g22-1-bounded-foreground-navigation` (G22.1 Windows QA had NOT yet been supplied)  
**BACKUP BEFORE EDITS:** [C16_G222_PREUPDATE_RATE_LIMIT_BACKUP_20261127.md](C16_G222_PREUPDATE_RATE_LIMIT_BACKUP_20261127.md), commit `94901410773051e6a42271931cbb54d1c1969c2c`.

> **WINDOWS QA PENDING.** All new numbers are test targets, not PASS evidence. The latest owner-verified milestone is G21.5: focused **18/18**, curated G9 **915/915**, desktop smoke **824/0**, .NET desktop build SUCCESS (historical CS0649), Capri Voice F9 ready; owner said "sepertinya sudah aman". G22.1 committed source targeted 41/41, 956/956, 834/0 but has not yet been verified by user Windows logs. G22.2 extends that unverified branch.

## Owner request and why changing only Cooldown didn't help

Owner experiences `rate limit` frequently when switching mapped gestures. They first asked to reduce/remove rate limits, then specified **"buat saja rate limit bisa di setting"** (make rate limits adjustable). A per-pose Cooldown of 20ms is **NOT** the 12 actions / rolling 30s quota. Old mapped gate checked the quota on every recognized frame even **after** an already-executed one-shot Trigger. This produced `mapped_action_rate_limit` while pose was held without requesting a new click. A direct action→action gesture switch also needs a fresh **Open Palm 150ms** rearm; `mapped_requires_neutral` is NOT a rate quota. The display now distinguishes all three.

## Settings → Capri Avatar → Gesture Control

Controls are local, strict presets and are **saved only on user command**; values are frozen for the next separately approved `Mulai Gesture` session:

| Setting | Choices (safe allowlist) | Capri default |
|---|---|---|
| **Periode batas klik / navigasi** | 5s, 10s, 15s, 30s | 10s |
| **Maks. klik / navigasi** | 6, 12, 20, 30 actions per selected period | 12 |
| **Maksimum Drag** | 2, 4, 6 drag starts / fixed 30s | 4 |
| **Maksimum Scroll** | 50, 100, 150 wheel events / fixed 60s | 100 |

No `OFF` / unlimited option in this milestone. **For a responsive user session** choose 20 clicks/nav per 5 seconds with 4 drag starts/30s and 100 scroll events/60s. Maximum option is 30 clicks/nav per 5 seconds; avoid using it before testing on a blank desktop. Clicking and navigation share a budget; Drag additionally consumes that shared budget plus its own Drag-start budget. Scroll is independent.

**Unchanged safeguards:** G20.2 explicit two-button consent, F12/STOP/physical mouse takeover, active lease, hand-loss/Open Palm immediate button UP and failed-UP retries, max Hold 15s, cursor anchor 8/6/5/9, saved v1 17-pose mapping, 20ms minimum Trigger/Hold/Cooldown, fixed 150ms Open Palm rearm, G22.1 foreground XBUTTON target guard, no keyboard/Mic/cloud. Quota refill does **not** cause an automatic click or nav without fresh arming. Rate-window adjustment cannot enable a previously disabled pose or camera.

## Code changes

| File | Details |
|---|---|
| `satou/control/gesture_tuning_g15.py` | New `action_rate_window_seconds` (5/10/15/30), `button_action_limit` (6/12/20/30), `drag_action_limit` (2/4/6), `scroll_action_limit` (50/100/150), strict ints/allowlists; old direct Python CLI 10–14/15 fields keeps historical 30s/12/4/100. New C# process emits all four values in explicit **18-field** tuning block |
| `apps/satou-desktop/CapriGesturePreferences.cs` | Persist four properties in existing local JSON, allowlist validation, old JSON missing properties migrates *in memory* to 10s/12/4/100, no automatic file rewrite or setting loss |
| `apps/satou-desktop/SettingsForm.cs` | Four named dropdown rows in Capri Gesture Control; does not alter gesture mapping, session, mic or camera on selection |
| `apps/satou-desktop/CapriGestureProcess.cs` | Frozen four selected values passed as positional safe numeric arguments only at new operator-approved Start |
| `satou/control/gesture_runtime_g14.py` | Strictly accept 18-field full tune + optional `--mapping-g193` 20-field command; prior grammar still supported |
| `satou/control/gesture_mapping_gate_g193.py` | Budgets use validated per-session selected counts/time; Drag still 30s and Scroll still 60s. **Only check quota at genuine new Trigger/Hold/Forward/Backward dispatch**, not on already completed one-shot pose or while mere recognition/dwell. Accurate `READY`, `DONE · OPEN PALM`, or real `RATE ... wait Ns`; old no-pose `rate_status(now_ms)` diagnostics retained |
| `tests/test_c16_g222_rate_controls.py` | **19 synthetic/fake-only tests** verify all supported presets, invalid/unlimited rejection, legacy 14-field grammar, new 18-field process grammar, true quota and refill, held-trigger non-recharge, nav share, Drag/Scroll independent windows and F12 stop |
| `satou/control/gesture_qa_bundle_g9.py`, `tests/test_c16_g9_offline_qa_bundle.py` | Add G22.2 synthetic suite; curated expected **975** (previous 956 + 19) |
| `apps/satou-desktop-smoke/Program.cs` | **8 new no-camera C# smoke checks** for defaults, all choices, invalid limits, roundtrip, old JSON migration without file rewrite, rejection of corrupt stored quotas. Target previous 834 + 8 = **842** checks |

## Windows offline QA (before live camera)

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g22-2-responsive-gesture-rate-clarity

python -m py_compile satou/control/gesture_tuning_g15.py satou/control/gesture_mapping_gate_g193.py satou/control/gesture_runtime_g14.py
python -m unittest discover -s tests -p "test_c16_g222_rate_controls.py" -v
python -m unittest discover -s tests -p "test_c16_g221_bounded_foreground_navigation.py" -v
python -m unittest discover -s tests -p "test_c16_g193c_recoverable_rate_limits.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
.\Start-Capri-Full.cmd
```

**TARGETS ONLY, NOT VERIFIED:** G222 focused **19/19**, G221 focused **41/41**, G9 curated **975/975**, .NET desktop build SUCCESS (legacy CS0649 may persist), desktop smoke **842/0**, Capri F9 ready.

## Native acceptance

1. In Capri Settings → Gesture Control, verify 4 new choices; set click/nav **20 actions / 5 seconds**, Drag 4/30s, Scroll 100/60s and Save. Reopen Settings and confirm persisted. Ensure old pose mappings, cursor landmark, voice and preview selection are unchanged.
2. Start a **new** consented session on a blank, harmless desktop. Exercise Shaka and both three-finger patterns with single click mappings; test Open Palm >=150ms between actions. Repeatedly holding the same pose after it fires MUST read `CLICK DONE | OPEN PALM`, **not** `mapped_action_rate_limit`. Switching directly action→action without Open Palm should show `mapped_requires_neutral`, not claim quota exhaustion.
3. With selected low cap 6, perform 6 deliberate Open Palm+click cycles; 7th should show genuine `CLICK RATE 6/5s wait Ns`. After 5s the window refills but remains disarmed until Open Palm. Restore desired cap and confirm no unwanted rapid clicking.
4. Test Drag and Scroll quota choices with non-destructive targets, not sensitive forms. Drag must immediately release on no hand, F12, STOP, physical takeover. Scroll must never move cursor.
5. If G22.1 navigation mapping is active, test only harmless Back/Forward in the active supported browser under the cursor, one XBUTTON pair per neutral rearm. Unknown targets fail closed. Monitor UI/minimized performance and Capri Voice F9 / Chat regressions.

**Do not `git reset --hard`, `git clean`, `git add .`, `git stash -u`, force-push or delete user backup/untracked .env/JSON/manifests.** Do not proceed to G23 before G22.1+G22.2 Windows native acceptance.

---

## Owner Windows result and synthetic test correction — 2026-11-27

Owner log `Pasted text(20261127-121600).txt`: G22.2 focused **19/19 PASS**, .NET desktop build **SUCCESS**, desktop smoke **842/0 PASS**, Capri Full F9 Voice ready. Curated G9 **FAILED** at G22.1 `test_nav_route_rejects_nonbool_flags_and_unknown_action` (41 discovered, 1 failure); **975/975 NOT achieved yet**. Root cause source-confirmed: the test mistakenly included the valid Python boolean `True` among malformed Trigger flags while `navigation_route("forward", trigger=True, hold=False, move_cursor=False)` must be permitted. The production dispatch's strict `type(trigger) is bool` is correct.

**Focused test-only fix** commit `7f0af2e33d459e0c46e437f1e31ddea71172b35f`: keep explicitly asserting that valid `True` routes to `navigate_forward`, test only malformed `1, 0, None, 1.0, "true", "__import__", "forward.exe"` for denial. No production input, UI, rate-limit or camera code was modified by this test fix. **Retest pending:** after `git fetch origin`, `git switch feature/c16-g22-2-responsive-gesture-rate-clarity`, `git pull --ff-only`, run G22.1 focused and curated G9 again; do not label G9 PASS before updated Windows log. Existing branch already present locally (earlier `git switch --track` showed 'branch already exists'), so do not use `--track` again.

