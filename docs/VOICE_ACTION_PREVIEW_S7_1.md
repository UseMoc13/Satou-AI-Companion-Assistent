# S7.1 — Voice-to-Action foundation (preview only)

## Scope and safety boundary

S7.1 is **not** voice execution. The default is OFF. With
`SATOU_VOICE_TOOL_PREVIEW=true`, Satou can display a DRY-RUN plan for two
short, exact, read-only voice intents:

- "Cek status komputer" → `system_status` with empty args.
- "Lihat daftar file di workspace" → `workspace_files` with empty args.

This step does **not** call `SafeToolRegistry.execute`, access files, list
directories, launch applications, invoke shell/PowerShell, contact the network,
or perform any action based on microphone speech. No model tool planner is
called; parsing is deterministic and exact. Unsupported phrases stay in
ordinary chat, where the model may describe limitations but cannot execute a
tool.

The STT confirmation gate remains ahead of the preview. F8 only approves the
**transcribed text**, not an action. F7 edits remain available only when
transcript confirmation is pending. A displayed voice preview cannot be
approved by voice and is never treated as an authorization token.

For actual read-only requests, exit voice mode, enter text chat and use
`/ask Cek status komputer` or `/ask Lihat daftar file di workspace`.
The existing `/ask` flow requires manually typing uppercase `YA` after
showing a proposal. This existing CLI functionality was **not changed**.

## Windows smoke test

```powershell
git fetch origin
git switch feature/s7-voice-tool-preview-readonly
git pull origin feature/s7-voice-tool-preview-readonly
.\.venv\Scripts\Activate.ps1
python -m pip check
python -m unittest tests.test_voice_tool_preview_s7 -v
python -m unittest discover -s tests -v
```

To try the feature, add this to the **local** `.env` (never commit it):

```dotenv
SATOU_VOICE_TOOL_PREVIEW=true
```

Run `python main.py --voice`, then F9 twice around a spoken phrase:
1. "Cek status komputer" — should show `system_status` **preview only**.
2. "Lihat daftar file di workspace" — should show `workspace_files` preview.
3. "Halo Satou" — should continue normal conversation and Piper playback.
4. "Buka Chrome" — should **not** open Chrome or show an approved plan.
5. "Hapus file notes.txt" — should **never** modify files.
6. If STT requests transcript confirmation, pressing F8 can advance the
   *text review* but still must not execute the tool. ESC cancels.

Disable again by setting `SATOU_VOICE_TOOL_PREVIEW=false`.

Do not share `.env`, private microphone audio, or personal memory contents.
S7.2 can later explore keyboard-approved read-only execution with separate,
explicit consent, stricter STT gating, and tool-result privacy rules.

## Architectural choice

The existing CLI tool registry includes `read_workspace_file`, but S7.1
**deliberately excludes** file contents from voice preview. This keeps
the initial test bounded to two tools with empty arguments and prevents
misheard filenames becoming implicit file access. The preview contains
only tool names/descriptions, never a file result.

PR is stacked on S6g.4. No merge until local Windows tests and manual smoke
test pass.
