# CTR-02 — Execution mode, result audio, Head Pat bubble and global Settings search

Baseline: owner accepted CTR-01 at 460be21e (64 Python, 3095 AIE/ACE, 1088 desktop, M01–M07 PASS; second Windows build PASS). Owner checkpoint: `checkpoint/capri-ctr01-3095-owner-pass-20261204`. Continue `feature/capri-ctr-01-tool-reliability`; do not delete or stage unrelated untracked owner files.

## Source candidate

- Settings > Avatar Control > Mass Window Control: Direct Control (default, retains accepted path) and Sequential Possession. Save local `workspace/avatar/capri-bulk-mode-v1.txt`; absent/invalid/unavailable falls back to direct. Mode is captured at confirmation. No new cloud access or permission bypass.
- Sequential uses the existing exact HWND possession selection, activation, attach and transfer engine. Verify target identity, visible settled attachment and focus before issuing close/minimize/maximize. Restore a minimized target before entering it (necessary to display the face); for restore-all, that verified restoration is the requested operation. Already-correct targets are skipped without unnecessary attachment. Wait for prior transition/recovery, then proceed. For closed targets the existing target-loss fallback may return to the face anchor before the next entry; do not promise direct travel through a destroyed surface. Return to Body on successful completion if started in Body; otherwise release the last attached target to Face. Stop/failure may leave a safe settled pose, not automatically undo OS changes.
- Existing frozen inventory and confirmation (default No), runtime/system exclusions and normal close only retained. Sequential confirmation explicitly mentions restore/focus. Stop on selection failure or changed focus between verified visible targets, bounded activation/attachment, 30s selection limit, 8s action limit, total 30s per target + 30s capped at 15min; Direct retains 120s total. Existing activity and permission guards remain. Windows may deny focus, and covered/unsafe destinations are not forced. A temporarily restored target can remain restored when interrupted; no rollback is claimed.
- Add finite `bulk-complete` and `bulk-partial` voice cues, paired with the first chat line. Queue completion audio until idle and transition ends; track matching ACK; retry once only on explicit rejection (no playback started), not failed/cancelled/unknown. Discard stale pending audio when new chat/reviewed voice or response mode changes. Silent remains silent, Minimal/Natural/Always Speak allow completion. Dialogue Bank JSON and existing audio cache use the same cues. Static cross-source parity checked for all 85 cues; native audio playback pending.
- Head Pat cooldown owns passive bubble until its existing deadline. Repeat short click is consumed rather than generic click; repeat escape remains allowed by previous policy. Passive chat updates do not replace an active Pat notice; audio cancellation does not immediately dismiss it. Real drag, modal/interactive chat, mic and session guards retain priority. Full chat history remains intact.
- Settings sidebar global search indexes loaded page titles, setting row names/descriptions, buttons, checkboxes/radio captions and headings across groups, not input values. Multi-word case-insensitive matching, results show setting and page, Enter/double-click/Open selects page/tab and scrolls to control without activating it. Index reflects controls present when Settings is constructed; dynamically created entries or unlabeled custom editors may require later indexing work. No external data transfer.

## Tests and next step

Added source regression tests and 4 managed audio policy/parity checks. Updated fixed cue count 83 -> 85. Connector-side static comparison confirmed 85 unique C# / 85 Python / 85 JSON ACE cues, no differences. Windows compile, runtime, Python suite and actual audio have not run in this session. Full inventory audit remains pending.

```cmd
git fetch origin
git switch feature/capri-ctr-01-tool-reliability
git pull --ff-only
git log -1 --oneline
python -m unittest discover -s tests -p "test_capri_avatar_command_*.py" -v
python -m unittest discover -s tests -p "test_capri_dialogue_bank.py" -v
dotnet run --project apps/satou-aie-policy-smoke/Satou.AiePolicy.Smoke.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
.\Start-Capri-Full.cmd
```

Manual:
- M01 Build, startup, Direct control regression and Groq normal chat.
- M02 Save Sequential, restart, check persistence; open two disposable app windows, minimize-all: visible attachment, action verification, recovery then next attachment. Test maximize-all from normal sizes, restore-all from minimized; inspect report. Already-correct targets may be skipped.
- M03 Sequential close-all with saved disposable documents, Cancel and unsaved prompt, stop/permission revocation/focus interruption. Never choose Save/Discard automatically. Check final Body/Face and no leftover face/travel/border/subtitles.
- M04 Result voice in Direct and Sequential: check both complete/partial text and audio, first line identical, cue log/cache, silent mode respected; test chat and reviewed F8 voice. Report `[ACE-AUDIO]` log and any cancellation.
- M05 Head Pat reach warning/reject; repeat left click during cooldown; no old chat bubble replacing notice, drag and normal chat still work. Check audio cancellation and repeat escape.
- M06 Global search "mode eksekusi", "teleport", "supertonic", "opacity", "keybind", "gesture", "head pat"; result opens correct page/scroll, no setting changes. Clear search restores sidebar; check narrow window and reopening Settings.
- M07 Regression of individual window control, Body/Face/Possessed transitions, chat/dock, tool permissions, music, gesture and screen tools. No full tool inventory acceptance claimed.


## Owner acceptance / refinement — 2026-12-04

34da8cc2 accepted by owner: Python 69/69, dialogue 6/6, AIE/ACE 3099/3099, desktop smoke 1088/1088, Windows build PASS (existing CS0649 warning), bulk-complete audio completed. Checkpoint `checkpoint/capri-ctr02-3099-owner-pass-20261204`. Owner requested no intermediate Face return, final Face rather than Body, plus active-window exclusion. See [CTR-02E](CAPRI_CTR_02E_CONTINUOUS_POSSESSION_20261204.md) for superseding Sequential behavior and QA.
