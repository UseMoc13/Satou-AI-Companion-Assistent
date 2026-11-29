# H36-C3B — Capri GUI One-Shot Notepad Focus (2026-11-30)

## Scope and baseline

Parent: `feature/h36-c3a-pc-action-gateway`, user reported **19/19 focused H36-C3A Python tests PASS** on Windows. This feature branch adds **one manually requested, consent-gated focus action** to **Settings → ASSISTANT TOOLS → PC Control**. It does not enable autonomous PC control, mouse clicks, typing, screenshots, app launch, arbitrary window targeting or model-chosen tool execution.

The H36-C1 terminal-only focus proof and C2 owner-accepted start/pause/resume ACK flow are preserved. C3B is **code + synthetic QA only until owner tests real WinForms focus, STOP/restart, and Gesture coexistence on Windows**. Keep PR as Draft.

## User-visible flow

1. Launch managed Capri normally with Agent Desktop opt-in enabled; initial **PC OFF** remains unchanged.
2. Open **exactly one Notepad** yourself. In Capri PC Control, choose **MULAI READ-ONLY** and approve a PC session. Wait for **Python tersinkron**.
3. Select **PRATINJAU FOKUS NOTEPAD**. Python uses G7 protected C1 scoped Notepad preflight with an authoritative C2 session lease. Multiple/missing windows and busy Gesture fail closed. No focus command executes at preview time.
4. The managed GUI receives only the fixed action name, fixed Indonesian text and private one-shot challenge token. It displays a **Yes/No (No default)** confirmation without HWND, title, PID or document contents. Denial burns approval.
5. Approval is bound to the exact current PC session ID + generation, a monotonic 30s window and the one-use token. Python consumes it **before** launching the action worker. That worker rechecks the session, Gesture state and authorization right before the single focus-window mutation, then independently verifies focus via C1. No automatic retries.
6. Python returns a **bounded reason code** and success only after verification and if the PC session is still valid. GUI shows a local status hint, never raw Agent Desktop output.

**Important GUI pilot usability:** the C2 physical-pointer displacement detector conservatively PAUSES the PC session when a mouse moves ≥6 px after its 700ms settlement. That includes ordinary mouse movement across Settings and even toward the consent popup. For this pilot, navigate the Settings buttons and consent using **keyboard Tab/Enter/arrow keys** after READ-ONLY sync. Do not relax pointer takeover or automatically resume it merely to make the button easier to click. A future approved UX can redesign this without weakening the STOP policy.

## IPC and authorization boundaries

- Reuses the existing Python-launched WinForms child stdio pipe and its per-launch **64-character nonce**; no new localhost service.
- New exact, max-512-byte `pc.action.prepare` and `pc.action.decision` packet family with `pca-<32hex>` request ID, fixed `character=capri`, session ID, generation and strict schema. Only prepare `focus_notepad` with empty object; decision requires a 32-hex token and **actual boolean** accepted. Duplicate keys, invalid nonce, extra fields and unexpected operations are rejected in Python before preflight.
- Python owner loop receives actions via separate callback and typed events, never via `tools.prepare`, `SafeToolRegistry`, chat text, voice transcription, Qwen or Groq.
- C3A `PcActionGateway` remains the permission authority; `PcSessionOwner.lease()` now returns one synchronized atomic snapshot for the owner/worker boundary.
- **Both read-only Notepad preflight and the later approved focus call run in separate short-lived workers**, so a slow Agent Desktop command cannot starve C2's 2.5s heartbeats or STOP/PAUSE on the owner event loop. Each action carries a shared cancellation event; C1 focus optionally accepts a local `authorized` guard, checked before initial read and immediately before the only mutating `focus-window` OS command, while under G7 lock.
- Pending previews are abandoned on owner STOP, PAUSE, character switch, disconnect, Gesture, new chat/tool/voice activity or 30s expiry. The UI separately invalidates any in-flight request on local STOP/PAUSE, ignores stale preview/result IDs and uses a 35s display watchdog.
- If a foreground focus call **was already delivered** before STOP reaches the owner, STOP cannot undo that OS change. C3B never claims success when the session was revoked during or before the final check. This is bounded, best-effort preemption, **not OS-transaction rollback**.
- Personal titles, window IDs, PIDs, CLI stdout, screenshots, files and conversation content are never included in action IPC or success messages.

## Verification

Synthetic tests:
```powershell
python -m unittest discover -s tests -p "test_h36_c3b_pc_gui_consent.py" -v
python -m unittest discover -s tests -p "test_h36_c3a_pc_action_gateway.py" -v
python -m unittest discover -s tests -p "test_h36_c2_pc_session_bridge.py" -v
python -m unittest discover -s tests -p "test_h36_c1_notepad_focus.py" -v
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-pc-control-smoke/Satou.PcControl.Smoke.csproj --configuration Release
```

**Verified synthetic CI:** [H36 run 46290212553](https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46290212553) **3/3 PASS**: **18/18** new C3B focused Python tests; **239/239 Python tests on Windows and 239/239 on Ubuntu**, WinForms .NET 10 build PASS, PC Control smoke **59/59 PASS**, hold-menu smoke **7/7 PASS**. [H39 memory regression on the same SHA](https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46290212547) PASS. All tested against SHA `ce616e17745d68e1e23c374bb7cce8501c5a8452`; later documentation-only status updates do not modify executable code.

GitHub Actions `h36-agent-desktop.yml` executes focused and carried regression tests on Windows/Ubuntu and .NET build/smoke on Windows. **CI synthetic passes do not prove live OS focus or high-confidence device-origin mouse classification.**

### Windows owner acceptance checklist

- **DENY:** with exactly one Notepad, invoke preview, choose No/Cancel or wait >30s, and confirm no new focus action occurred. No second execution/replay should run from an old popup.
- **APPROVE:** repeat with a fresh read-only session and one blank Notepad. Approve within 30s; verify Notepad actually becomes foreground and Capri reports **fokus terverifikasi**. The authorization must not allow a second action without a new preview.
- **MISSING / MULTIPLE:** zero or two Notepad windows should produce bounded failure without changing foreground.
- **TAKEOVER:** physical mouse movement while preview is pending pauses PC; the action cannot run. Require manually approved **LANJUTKAN** and a new preview afterwards.
- **STOP:** STOP PC before approval, after approval and while action is in flight; stale confirmations must never show success after revocation. Note that an already-delivered OS focus cannot be retroactively reversed.
- **GESTURE / RESTART:** active Gesture prevents PC start/focus; stop and restart Capri, expect PC OFF and no remembered action token. H36-A read-only Tool Palette remains independently consented.
- **Privacy:** do not share real Notepad titles, document contents, window IDs, runtime nonce, or raw Agent Desktop CLI output in logs/screenshots. Share only bounded result codes, test counters, and redacted UI evidence.

## Remaining roadmap

- H36-C3B: pending real Windows user acceptance and any fixes revealed by STOP/PAUSE/keyboard navigation testing.
- H36-C4: searchable chat `/` tool catalog (discovery only, not action approval).
- H36-C5: optional distinct `Capri tool` voice selection state, local confirmation.
- H36-C6: natural-language typed proposal planner, never autonomous action permission.
