# C16-G22.3 — Selectable finger Neutral / Rearm; protected Open Palm

**Date:** 2026-11-27 WIB  
**Branch:** `feature/c16-g22-3-selectable-cursor-neutral-rearm`  
**Baseline:** owner-verified G22.2 automated tests; [PRE-CODE BACKUP](C16_G223_PREUPDATE_NEUTRAL_REARM_BACKUP_20261127.md), commit `21e9446181416b18cee480305157f9810b91c711`.

> **G22.3 WINDOWS QA NOT YET EXECUTED / NATIVE ACCEPTANCE PENDING.** Owner log `Pasted text(20261127-122708).txt` independently verified G22.1 focused **41/41 PASS** and G9 curated **975/975 PASS** (camera OFF, cursor moves 0, cloud OFF). Previous log `Pasted text(20261127-121600).txt` verified G22.2 focused **19/19 PASS**, main .NET build **SUCCESS**, C# smoke **842 checks / 0 failures PASS**, Capri Full F9 Voice ready. These old results do NOT verify G22.3, or actual live F12/drag/side-button reactions.

## Owner request and root cause

User wants to use **index finger as neutral**, since cursor movement follows index fingertip. Code audit found:
- G21.5 `CursorLandmark=8` is MediaPipe coordinate *index fingertip*. It says **where cursor moves**, not what handshape is neutral.
- G19.3 `index_only` is an *exact pose*: only index finger extended, other four folded. Default Capri mapping already maps `index_only`, `thumb_only` and fallback `cursor_only` to enabled `cursor_move`, and continuous `cursor_move` already produces rearm after 150ms.
- Existing preview kept saying `OPEN PALM` even when `cursor_move` was a valid alternative. Direct action→action transitions without a neutral dwell are blocked **by rearm, not rate quota**.
- Configurable quotas G22.2 remain independent: click/forward/back 6/12/20/30 per 5/10/15/30s, Drag 2/4/6 per 30s, Scroll 50/100/150 per 60s. Switching to index neutral **does not reset quotas**, shorten rate wait or bypass per-pose cooldown.

## New Capri Settings UI

**Capri → Settings → Capri Avatar → Gesture Control → Gesture Neutral / Rearm** (new dropdown below `Landmark penggerak cursor`).

| New selection | Behavior |
|---|---|
| Semua pose Cursor Move · default | Historical behavior: any enabled mapping `cursor_move` may rearm after 150ms |
| Hanya Open Palm | Only the protected Open Palm can rearm; cursor-moving poses still move cursor, but do not authorize clicks |
| Telunjuk · Cursor Move | Open Palm **OR** exact `index_only` when that pose's mapping is enabled `cursor_move` |
| Jempol · Cursor Move | Open Palm OR enabled `thumb_only` Cursor Move |
| Jari tengah · Cursor Move | Open Palm OR enabled `middle_only` Cursor Move |
| Jari manis · Cursor Move | Open Palm OR enabled `ring_only` Cursor Move |
| Jari kelingking · Cursor Move | Open Palm OR enabled `pinky_only` Cursor Move |

**Important:** The selected single-finger pose must independently be set in **Capri → Gesture Mapping** to **Enabled ON** + **Action Cursor saja (cursor_move)**. Selecting a neutral in Gesture Control **never changes a saved action mapping or enables a disabled pose**. If the selected finger is disabled, mapped to click/drag/scroll, or not recognized, **only Open Palm can rearm**. No-hand, gesture tracking gaps and unknown input never rearm. `cursor_only` fallback is not offered as a named neutral option because it represents many unknown patterns; the historical all-Cursor-Move default still works for compatibility.

### Applying the setting
1. Choose `☝ Telunjuk · Cursor Move` in **Gesture Control**, click **Simpan preferensi**.
2. In **Gesture Mapping**, select pose **☝ Telunjuk**, ensure **Enabled ON** and **Cursor saja** action, then Save mapping only if you changed it. Avoid mapping the same pose to a button action.
3. STOP old Gesture session (or F12), START next Gesture with explicit `Mulai` consent. Raise **only index finger** for >=150ms to rearm; the cursor may still move with the selected index-tip landmark 8.
4. Switch to Shaka / three-finger mapped action and allow its configured Trigger dwell; return to index-only >=150ms to rearm another action. Open Palm is still always a safe alternative.
5. The true rate limit remains visible and effective: after your configured max action count in the rolling window, wait for refill and perform a fresh neutral; no automatic post-refill action.

## Implementation details and invariants

- `satou/control/gesture_tuning_g15.py`: exact strict local-only enum `NEUTRAL_REARM_POSES`, default `"cursor_move"`, supported typed values `"cursor_move","open_palm","index_only","thumb_only","middle_only","ring_only","pinky_only"`. Unknown, malformed, number, boolean and unsupported action names fail before camera. Old CLI lengths (10..15,18) preserve default; new **19-field** positional tuning accepted; optional mapped suffix now **21 fields**.
- `apps/satou-desktop/CapriGesturePreferences.cs`: corresponding validated `NeutralRearmPose` property, old JSON lacking it migrates in memory to `cursor_move` and does NOT overwrite the file, existing fields preserved.
- `apps/satou-desktop/SettingsForm.cs`: new Night City dropdown labels with emoji, strict index-to-ID mapping, one Settings Save button; does not start camera or inject input. Existing gesture rate period/count editors unchanged.
- `apps/satou-desktop/CapriGestureProcess.cs`: sends enum from current validated snapshot **only on an explicitly approved new session**, before optional mapping suffix.
- `satou/control/gesture_mapping_gate_g193.py`: frozen selected mode; cursor movement still uses previously selected fixed landmark. A cursor pose may *arm* only if selected and its current immutable MappingSnapshot rule has `enabled=True` and `action=="cursor_move"`. Protected Open Palm always releases mouse buttons immediately and arms after fixed 150ms independent of setting. Different cursor poses may still move without rearming; no new action paths. Rate/Drag/Scroll quotas unchanged. Preview makes distinction: `CLICK DONE | OPEN PALM / INDEX` vs `REARM READY | INDEX`, `OPEN PALM or INDEX 150ms to rearm (NOT a rate limit)`, true `RATE wait Ns`.
- No schema-v1 gesture mapping migration changes, no keyboard/Mic/cloud/touch, no arbitrary Windows input, no extra tool permissions.
- Existing F12/STOP, physical input takeover, active lease, no-hand pause, one-shot Trigger, cooldown, 15s Hold fail-safe, cursor movement smoothing, G22.1 foreground navigation process/class guard and G22.2 quotas remain enforced.

## QA targets (NOT yet Windows-verified)

- **25** new synthetic-only tests in `tests/test_c16_g223_selectable_neutral_rearm.py`; strict CLI/preset, chosen vs other cursor poses, actual click mapping cannot become rearm, lost hand, Open Palm regardless setting, real quota still blocks, F12, predictable 150ms dwell and accurate hints.
- Python curated G9 **1000/1000 target** (previous owner PASS 975 + new 25); existing G22.2 focused **19/19 target**, G22.1 **41/41 target**.
- .NET desktop smoke **850/0 target** (owner PASS previous 842 + new 8), .NET desktop main build SUCCESS target. Capri Voice F9 and mapped native session acceptance required.
- Do not record PASS until native Windows logs show it.

### Commands on owner's Windows machine

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g22-3-selectable-cursor-neutral-rearm

python -m py_compile satou/control/gesture_tuning_g15.py satou/control/gesture_mapping_gate_g193.py satou/control/gesture_runtime_g14.py
python -m unittest discover -s tests -p "test_c16_g223_selectable_neutral_rearm.py" -v
python -m unittest discover -s tests -p "test_c16_g222_rate_controls.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
.\Start-Capri-Full.cmd
```

Native acceptance: test alternative index neutral vs Open Palm, extra cursor pose cannot rearm when Index-only selected, cursor moves without clicking, no-hand and F12 while dragging, live rate max/timeout still respected, next Start required for changed choice, dropdown close and Capri Voice F9/Chat unaffected. Use a blank non-sensitive app/tab; do not test accidental clicks in payment, private, or unsaved-work contexts.

**Local preservation:** no `git reset --hard`, `git clean`, forced checkout, `git add .`, overwrite .env backups/JSON/untracked files, or force-push. Branch G22.2 and G21.5 owner checkpoint remain recoverable.
