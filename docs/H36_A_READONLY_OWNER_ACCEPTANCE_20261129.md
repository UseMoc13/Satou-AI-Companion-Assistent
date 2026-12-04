# H36-A Read-Only Agent Desktop — Owner Windows Acceptance (2026-11-29)

## Evidence supplied by the owner

Branch `feature/h36-agent-desktop-capri-readonly-tools`; owner pulled through commit `d2beeaa2`, ran `python -m unittest discover -s tests -p test_h36_agent_desktop_capri_tools.py -v` and obtained **16/16 PASS**. `Start-Capri-Full.cmd` initialized Capri, Whisper, and Supertonic, and reached normal F9-ready startup without the previous fatal UI/IPC failure.

In Capri's live chat after invoking the consent-gated Avatar Tool Palette:

- `agent_desktop_status` returned `ready: true` and a success reason displayed as `readonlyok` in the chat. The backend's allowlisted constant is `read_only_ok`; do not treat chat typography/formatting as a change to the backend protocol.
- `agent_desktop_notepad_summary` returned `ok: true`, `element_count: 75`, with the same visible success reason.
- The owner explicitly confirmed that the earlier `command_failed` was because they had **forgotten to open Notepad**. This matches the C16-PC-G2 historical negative case when no Notepad window was present.
- In the supplied console log, Capri remained running following successful initialization. The two tool results were shown in Capri chat; no new fatal tool exception was reported.

## Accepted scope and nonclaims

**ACCEPTED:** Local Windows read-only Agent Desktop status plus one Notepad-scoped UIA element-count observation through Capri's tool flow, supported by 16 local focused tests and the previous H36 synthetic multi-OS CI (144 Python tests per OS, WinForms build). No raw UI text/window title/file path, screenshots, cloud data, clicks, typing, clipboard, or file changes are exposed by these tools.

**Not yet verified in this owner message:** Repeated native rectangular-menu hover/close stability; explicit DENY and token expiry on the real Windows UI; Notepad absent/multiple-window behavior after the H36-A.3 patch; long-running responsiveness; safety of mutating agent-desktop actions. These are separate gates. Do not merge full H36 as production-ready.

## Next scope

Proceed with **H36-B PC mode / consent / user-facing settings and state** as its own milestone. Retain stable Gesture and Supertonic 6-step settings; before any PC action, create and test owner-session lifecycle, abort/recovery, foreground target checks, explicit one-shot confirmation, and clear distinction between local UIA observations and actual Windows control. Never grant Groq raw screen contents by default.

Checkpoint is an immutable-by-convention branch marking this documented acceptance, not evidence that the entire Assistant Tools roadmap is complete.
