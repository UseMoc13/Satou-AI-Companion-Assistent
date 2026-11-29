# H36-C3A — One-shot PC Action Gateway (2026-11-30)

## Position in the roadmap

Parent: `feature/h36-c2-pc-session-python-bridge`, with Windows owner evidence for READ-ONLY/Python ACK, PAUSED/Python ACK and manually confirmed RESUME/Python ACK.

**This milestone is a Python library-only, local shadow action gateway.** It does **not** register an executable tool for the Capri Chat, Agent Desktop Tool Palette, Voice, Groq, or any background AI runner. It does not add a CLI flag or make Windows changes. It is a necessary narrow security gate before the C3B live GUI action pilot.

## Exact allowed action

Only `focus_notepad` with an **empty arguments object** (`{}`). Any other action, app name, title, arbitrary window ref, file path, process command, URL or extra JSON field is rejected before any Notepad observation. The existing owner-accepted C1 `preview_notepad` and `focus_notepad_once` functions remain the only eventual focus implementation; their G7 lock, strict single-window scope, version-aware v1.3.1/2.7 response checks, identity revalidation and independent post-action readback are reused.

## Authorization stages

1. **Prepare** — require a live Python `PcSessionOwner` READ-ONLY lease (fresh heartbeat <=2.5s), connected managed UI, no Gesture, and idle owner. Perform read-only scoped Notepad preflight; reject zero/multiple windows and abnormal results. Bind an immutable private `Outcome` (window identity), session ID + generation, monotonic timestamp, and a random one-shot token to an `PcActionProposal`.
2. **Preview** — `proposal.public()` returns ONLY the fixed user-facing action name and fixed Indonesian description. No title, HWND, PID, document text, nonce or private token is exposed to user/model preview.
3. **Decide** — trusted local human explicitly approves the **same object + exact token** within a 30s age cap. Wrong object/token, cancellation, expired preview, lost connectivity, live Gesture, or changed/paused/stopped PC lease closes the request (no replay).
4. **Execute** — atomic consume-before-execute, check the SAME fresh PC session ID+generation, then invoke C1 `focus_notepad_once` with `confirmed=True`. It revalidates the selected window and observes focus after the operation. No retries after uncertain delivery. If PC session is revoked during an already-delivered focus call, no success is reported, although an OS foreground change cannot be undone retroactively.

## Safety boundary / limitations

- **Not registered in `SafeToolRegistry` or the Avatar's existing read-only tool gateway.** Those policies are unchanged.
- The gateway is synchronous and is **not yet connected to the VoiceEngine owner loop**. C3B must build a cancellable, owner-coordinated worker and run STOP/PAUSE checks immediately before the first mutating OS call. A synchronous focus command can have uncertain partial delivery: STOP cannot guarantee rollback of an already-delivered foreground focus.
- Previewing a window is a local read; raw agent-desktop output is not sent to Groq or printed. Each public result uses bounded reason codes.
- This is **not** a general model/NL tool executor; local assistant model may eventually **suggest** typed actions, but it cannot grant approval.
- WinForms H36-C2 session ACK alone is **not** permission to focus. Both a fresh PC session and a new explicit one-action consent are required.
- Harder operations (click, type, launch, file writes, close, screenshots) are intentionally absent.

## Follow-on milestones

- **H36-C3B**: protected UI `Focus Notepad` action preview/confirmation wired through authenticated managed IPC; interruptible worker; STOP/PAUSE and target ownership tests; Windows native user acceptance.
- **H36-C4**: chat `/` and incremental filtering of trusted tool catalog while typing. UI discovery must not bypass Python's rejection of slash as ordinary chat.
- **H36-C5**: optional voice phrase `Capri tool`, local review and explicit confirmation.
- **H36-C6**: natural-language intent router that proposes only typed allowlisted actions; autonomous consequential execution not enabled by model inference.

## QA

```powershell
python -m unittest discover -s tests -p "test_h36_c3a_pc_action_gateway.py" -v
python -m unittest discover -s tests -p "test_h36_c2_pc_session_bridge.py" -v
```

CI workflow `.github/workflows/h36-agent-desktop.yml` runs H36-C3A and all previous H36/C16/H34B Python regressions on Windows and Ubuntu; Windows .NET GUI build and PC/hold-menu smoke are unchanged.

**User acceptance not required for this synthetic-only foundation; user/native acceptance is required before enabling an actual GUI action.**
