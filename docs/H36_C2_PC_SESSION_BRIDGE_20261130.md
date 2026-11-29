# H36-C2 — Capri PC Session ↔ Python Owner Bridge (2026-11-30)

## Scope

This milestone connects the trusted WinForms Capri **PC Control** screen to a **read-only lifecycle state mirror** owned by Python's VoiceEngine. It is not an Agent Desktop executor. No new file/screen/camera/clipboard access, mouse/keyboard injection, arbitrary app action, or cloud/Groq control has been enabled.

Parent: `feature/h36-c1-notepad-window-focus-consent` (owner-accepted terminal-only Notepad focus). Branch: `feature/h36-c2-pc-session-python-bridge`.

## Implemented

- Existing managed child stdio pipe only; no localhost socket, listening port, HTTP service, extra process or shared writable session files.
- Python creates a random **64-hex per-launch nonce** and sends it only to its managed WinForms child through `SATOU_PC_SESSION_PIPE_NONCE` in the child process environment. Nonce is not printed, recorded in checkpoints, included in chat, or forwarded to any model. This only authenticates *same-child* lifecycle messages within trusted local IPC; it is not a remote security boundary.
- WinForms emits bounded (`<=512` bytes) JSON `pc.session` events containing `start / pause / resume / stop / heartbeat`, exact Capri identity, a private session ID, monotonically increasing `generation` and `sequence`, a unique request ID, and a constrained boolean confirmation. Only local Settings click approval produces confirmed `start` or `resume`. `open_palm` NEVER authorizes PC.
- `CapriPcControlManager` keeps OFF as startup default. With Gesture running, PC start/resume is refused. With PC session active or paused, Gesture start is refused. When physical cursor displacement exceeds the existing threshold, WinForms emits PAUSE immediately. STOP on settings, closing, pack/character change revokes the GUI state.
- Read-only `pc.heartbeat` every 500ms while armed. Python `PcSessionOwner` rejects any wrong nonce/schema/replayed sequence/stale generation/incorrect session/out-of-order transition/Gesture collision; without heartbeat for **2.5s** or when the pipe closes, active state automatically becomes OFF. The owner loop checks expiry even during idle. A paused session never resumes automatically.
- Python sends a separate bounded `pc.session.result` ACK for each state **transition** (not each heartbeat). WinForms checks the exact pending request ID, generation and sequence. If Python rejects the event, the ACK is missing after **2.2s**, or the managed pipe fails, the local session stops and returns OFF. Old acknowledgements cannot resurrect a stopped session. A UI label shows `Menunggu konfirmasi Python` before ACK and `Python tersinkron` once acknowledged.
- The Python owner state is **not an action grant**. `PcSessionOwner.fresh()` must be checked by future H36-C3 actions in addition to C16/G7 locks, target validation and fresh one-shot action approval.
- The accepted H36-A status/Notepad-count tools keep their independent one-shot approval; this milestone does not retroactively make read-only tools unavailable when PC Control is OFF. H36-C1 `--notepad-focus` is still an explicitly consented **standalone terminal** experiment and NOT wired to this GUI bridge; do not claim STOP controls that separate CLI process.

## Privacy and fail-closed boundaries

No raw window listing or text enters the IPC lifecycle packet. No model/Groq/Ollama tool routing added. Heartbeats are state-only, ACKs contain only state, generation and accepted/rejected. The child nonce never appears in owner response. All active PC mutations remain forbidden at this milestone.

Limitations: the cursor detector is based on displacement, not OS-level HID source attribution; cooperative G7 locking is not an OS-wide access-control system. There is no active PC executor to preempt yet. Future H36-C3 must validate **immediate revoke while a task is in flight**, not just between queued owner events.

## User-suggested tool invocation roadmap (accepted for future milestones)

The owner wants three complementary ways to invoke tools, but all should route to the same permission gateway:

| Milestone | Interface | Detailed behavior |
|---|---|---|
| H36-C3 | **Typed action gateway** | Controlled local PC action proposals, session/target validation, per-action approval, emergency STOP, no auto-retry |
| H36-C4 | **Chat `/` tool palette** | Allow slash in the text box as a UI trigger, render an inline searchable list and filter while typing `/agent...`; keyboard up/down, Esc, click or Enter to select a tool; **never** send unfinished slash search as ordinary model chat; preserve a literal slash in normal non-command text |
| H36-C5 | **Voice “Capri tool”** | Optional explicit phrase to enter a voice-tool selection state; show text/target/arguments for review, require local confirmation, configurable/off by default; prevent accidental activation from natural conversation |
| H36-C6 | **Natural-language tool understanding** | A local, typed, allowlisted tool-intent planner converts requests such as “Capri, fokus ke Notepad” into a **proposal**, not arbitrary commands. Local policy validates target, required inputs, privacy and risk. Dangerous/irreversible actions always require fresh explicit confirmation; run shadow/evaluation mode before opt-in automation. Never grant PC authority merely because the model recognized intent |

Existing code finding: `satou/desktop_bridge/voice_feed.py::_validate_gui_question` currently rejects a leading `/` or `!` for general chat, while `ChatPanel.SendCurrent` special-cases exactly `/` and `OpenToolMenu()` shows an unfiltered menu. Fix in H36-C4 should implement **client-side slash discovery** without removing Python's unsafe-command rejection from ordinary chat.

Automatic mode must mean **automatic tool suggestion/selection**, not silent execution of impactful PC actions. Groq receives no raw window titles or UI trees by default.

## Automated QA

- `python -m unittest discover -s tests -p "test_h36_c2_pc_session_bridge.py" -v`
- `dotnet run --project apps/satou-pc-control-smoke/Satou.PcControl.Smoke.csproj --configuration Release` now includes local wire serialization, invalid nonce, no command injection, fresh sequence, pause and STOP packets.
- H36 Windows/Ubuntu CI covers all existing H36/C16/H34B Python regression and WinForms .NET build.
- All tests are synthetic; **native Windows GUI session/ACK/pointer takeover acceptance pending**.

## Windows owner acceptance plan

1. From the new branch, leave Gesture OFF and start Capri as normal. Confirm `Settings → ASSISTANT TOOLS → PC Control` begins OFF even with saved `Enabled=true`.
2. Select `MULAI READ-ONLY` and approve. After the ACK, expect **PC READ-ONLY · Python tersinkron**. If Python is absent/rejects or the IPC is broken, expect a bounded timeout and OFF.
3. Move the physical mouse after the previous 700ms settling period. Expect **PC PAUSED · Python tersinkron**; no auto re-arm via `open_palm`.
4. Press `LANJUTKAN`: reject → remains PAUSED; accept → READ-ONLY + new Python ACK. Use `STOP PC` → OFF.
5. Repeat with Gesture running: PC must refuse to start. STOP PC before starting Gesture; Gesture's own open-palm re-arm remains unchanged.
6. Restart Capri and confirm PC session OFF. Verify H36-A read-only Tool Palette still works with explicit one-shot approval.
7. Do not run active Agent Desktop focus or mouse/keyboard experiments at the same time as Gesture for this milestone.

Only mark native acceptance after actual owner evidence; keep PR Draft before release.

## CI result — synthetic only

**Automated QA:** [H36 CI run 46288010171](https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46288010171) **3/3 PASS**: Python **202/202 tests each on Windows and Ubuntu** (32 H36-C2 + 26 C1 + 16 A + 128 prior C16/H34B/catalog), Windows .NET 10 desktop build **PASS**, PC manager + wire smoke **48/48 PASS**, hold-menu prefs **7/7 PASS**. **Native Windows PC session ACK, pause, resume, STOP and restart owner acceptance PENDING.**

The 32 focused session tests run with fake events/VoiceEngine; no real window focus, click, type, or agent-desktop command executes in CI. The 48 PC-manager smoke checks include 14 new bounded wire-format assertions. GUI IPC ACK handling and real cursor takeover still require the owner's Windows acceptance.

## Owner Windows partial-to-live acceptance — 2026-11-30

Local user testing showed H36-C2 unit tests **32/32 PASS**, .NET PC manager and wire smoke **48/48 PASS**, and managed Capri startup to ready. Three screenshots show live **Python tersinkron** in PC READ-ONLY, PAUSED after mouse takeover, and READ-ONLY again after an approved resume. User explicitly confirmed behavior “sudah sesuai.” **Accept the live start, pause and resume + ACK path.** Evidence does not independently demonstrate STOP/restart or cross-process cancellation of an in-flight action (which does not exist yet). Those remain dedicated checks in H36-C3. No change to Agent Desktop action authority.
