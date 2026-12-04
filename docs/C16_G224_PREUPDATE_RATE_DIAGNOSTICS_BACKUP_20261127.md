# C16-G22.4 PRE-SOURCE BACKUP — 2026-11-27 WIB

**Commit before any G22.4 source edit.** New branch `feature/c16-g22-4-live-rate-reason-and-window-controls` from `feature/c16-g22-3-selectable-cursor-neutral-rearm`, preserving G22.3 unchanged.

## Owner evidence / scope
Owner: "walau sudah di ubah ke telunjuk masih terkena rate limit, coba cek perbaikannya, karena walau saya mengubah gesture dengan lambat juga masih terkena rate limit, sekalian ditambahkan settingan mengatur rate limitnya".
Owner Windows log `Pasted text(20261127-124443).txt`: G22.3 synthetic focused **25/25 PASS**, curated G9 **1000/1000 PASS** (camera OFF, cursor_moves=0, cloud OFF), .NET build SUCCESS with old CS0649 only, desktop smoke **850/0 PASS**, Capri F9 Voice ready. This is **automated/startup evidence ONLY**. No real-gesture action/reason trace; cannot claim actual reason (CLICK, NAV, DRAG, SCROLL, rearm, cooldown, expired settings).

## Code audit confirmed facts
- `neutral_rearm_pose=index_only` affects *only* 150ms rearm on enabled `index_only` mapped `cursor_move`. Index fingertip landmark 8 affects pointer position, not quota. Selecting index neutral DOES NOT change recorded quotas or cooldown.
- G22.2 Capri already offers click/nav **6,12,20,30 / 5,10,15,30s**, drag **2,4,6 starts / FIXED 30s**, scroll **50,100,150 commands / FIXED 60s**. Owner observed rate wait despite moving slowly; true reason cannot be inferred from automated tests.
- `MappedGestureGate.rate_status(ts, pose)` shows a *rate* string any time corresponding budget is exhausted, **even when last pose has not been authorized or is not attempting an action**. `action_hint` distinguishes rearm, but UI displays it on another line; may be misinterpreted as active denial.
- G22.3 preview does not display the **effective session-selected 3 quota values/periods** together, so a forgotten Save/new approved Start cannot be diagnosed. Local parent process already freezes preferences per approved Start.
- Scroll/drag quota have longer rolling windows independent of selected click/nav window.
- Legacy G14 and G15 standalone safety policies must remain intact.

## G22.4 design targets
1. Add **bounded selectable Drag and Scroll window periods** in Capri Gesture Control, with defaults 30s and 60s, respectively; retain existing action maxima and allowlist, never unlimited/off.
2. Add **effective approved session rate summary** (counts + windows + selected neutral pose, without hand positions/files/URLs) printed locally only *after* G20.2 approved camera/input gate, plus concise preview effective counters and current state.
3. Separate **actual blocked action** vs **budget exhausted but not requesting input** vs **cooldown** vs **needs neutral rearm** in preview. Preserve old 2-argument `rate_status` for regressions, add explicit live presentation path.
4. Keep F12/STOP, consent, physical takeover, lease, 150ms cursor/Open Palm rearm, one-shot click/nav, immediate UP-only release and hold cap; no new automatically triggered actions.
5. Strict typed CLI backward compatibility + saved JSON in-memory migration; new UI values apply only after Save and new explicitly approved Start. Keep all new actions local, no cloud/mic/keyboard.
6. Extensive synthetic regression and C# offline smoke, but no claim of Windows PASS until owner runs. Do not clean/reset or overwrite untracked user local files.

G22.3 parent remains recoverable; G23 unstarted until new QA and real native acceptance.
