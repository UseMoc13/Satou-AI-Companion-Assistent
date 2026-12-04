# CTR-01 — Command & Tool Reliability candidate (2026-12-04)

Baseline: `25522305fef7bded194178c2eccf9c40343db776` on `feature/capri-final-chat-settings`, owner accepted Groq default. This candidate continues existing ACE-04H backlog and does not change Groq/local routing or permissions. Separate feature branch: `feature/capri-ctr-01-tool-reliability`.

## Delivered source changes

- Exact addressed Indonesian mass-window aliases are recognized in both C# chat/guide and Python reviewed voice, using `window:{close|minimize|maximize|restore}:all`. Unaddressed text remains detect-only, questions/negation/extra steps are rejected, and raw arbitrary wires do not expand authority.
- Direct mode: snapshot ordinary windows (including minimized), then issue and verify one OS request at a time without possession travel. Bounded existing inventory (64), no action when inventory is incomplete; 8-second per-target and 120-second total deadline. Each target is revalidated by HWND/PID/thread/process, with existing system/own-window and additional runtime exclusions. No screenshots or cloud payloads. Report verified, already, failed, unprocessed and per-target state.
- All bulk commands in this candidate require a single explicit local confirmation of the frozen snapshot, default No, because previous standing consent was scoped to a possessed HWND. Existing Avatar Control and Possessed Window Control permissions also remain required. Close uses normal WM_CLOSE, excludes terminal/runtime hosts, never force terminates or selects save/discard; stop on unverified close. Cancel via `Capri, stop avatar` or permission/session/activity changes, without claiming rollback of issued requests.
- "Buka semua jendela" restores existing minimized windows, including to prior maximized state when applicable; it never launches or reopens closed apps/documents. Maximize/minimize cover eligible minimized/visible windows.
- "Capri, jadi body" from Possessed previously stopped the face immediately. Now queue the existing possession-release choreography and wait for release/recovery FX/travel to settle, then start existing Face-to-Body transformation. It can use two legs; it is not a new single direct possessed-to-body effect. Stop/surface teardown clear the queued return. Existing style/static/fullscreen/surface protections still apply.
- Bulk commands appear in existing autocomplete and Command Guide. Bulk completion uses existing cached info cue with the same chat opening; detailed results remain local in chat.

## Remaining work

CTR-02: full inventory-based acceptance of ACE, AIE, CIAE, gesture, screen/OCR, audio/media, registered shortcuts, memory/local cloud separation, tool palette/dock, chat and reviewed mic. This is not completed by CTR-01. Add animated sequential possession (transfer/attach, verified action, recovery, next target, cancellation) as separate selectable mode after direct mode acceptance; avoid simultaneous control of multiple HWNDs. Add dedicated bulk standing consent for reversible actions if approved, always confirm close snapshot. Add broader manual-takeover detection and dedicated natural cached batch voice cues. Existing physical multi-monitor QA remains pending.

## QA

Candidate source only: GitHub connector used to edit and inspect actual branch. Local Git clone/Windows execution unavailable in this session. No managed or Python suite PASS, build PASS, or owner acceptance claimed.

```powershell
git fetch origin
git switch -c feature/capri-ctr-01-tool-reliability --track origin/feature/capri-ctr-01-tool-reliability
git log -1 --oneline
python -m unittest discover -s tests -p "test_capri_avatar_command_*.py" -v
dotnet run --project apps/satou-aie-policy-smoke/Satou.AiePolicy.Smoke.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
powershell -NoProfile -File .\Build-CapriExe.ps1
```

Manual (use expendable Notepad/Calculator and saved test files first):
- M01: Build/startup, Groq retained and normal conversation still routes correctly.
- M02: "Capri, kecilkan semua jendela", then "Capri, buka semua jendela"; verify actual states and detailed receipt. Confirm No produces no changes; permissions off blocks.
- M03: "Capri, perbesar semua jendela"; verify already-correct and minimized targets; verify Capri/OS exclusions.
- M04: "Capri, tutup semua jendela" only after reviewing list; test Cancel and Yes with unsaved test document. Never auto-discard; check partial reporting. Terminal and runtime excluded.
- M05: Chat, dock autocomplete/guide and F8-reviewed mic route equivalent commands; natural chat and negated/question text never trigger mutation. Stop/permission revocation and changed target do not issue remaining operations.
- M06: Enter Notepad possession, request "Capri, jadi body"; observe exit travel and return to Body with teleport enabled. Repeat from chat and reviewed voice, partially covered/minimized target, disabled effect and stop; inspect cleanup of border/subtitle/face and no stuck transition.
- M07: Existing individual window control, body/face commands, gesture, OCR, PC tools, dock/music and Groq/Qwen regression. Full tool catalog acceptance remains CTR-02.

## Owner acceptance — 2026-12-04

At 460be21e: Python 64/64, AIE/ACE 3095/3095, desktop smoke 1088/1088, Windows build succeeded (first retry warnings MSB3026 from running host; second clean build), M01–M07 PASS. Accepted direct mass control and teleport. Owner follow-up: missing task-result audio, sequential possession mode and persistent settings, Head Pat cooldown bubble priority, global Settings search. Continue CTR-02 on same feature branch. Full inventory audit remains pending.
