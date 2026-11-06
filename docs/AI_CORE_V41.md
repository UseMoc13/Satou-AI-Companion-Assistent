# Satou AI Core v4.1 — Local Tool Planning & Explicit Permission

**Status:** code pushed to `develop`, pending Windows runtime tests. Voice
v3.4.1 (Whisper, Ollama streaming, Piper) is unchanged.

## What v4.1 adds

A user can type a natural request into the text CLI using `/ask`.
Qwen3.5:2b generates a **JSON proposal** for exactly one of three read-only
tools: `system_status`, `workspace_files` or `read_workspace_file`.

The proposal is *not an instruction to execute*. The registry independently
checks the tool allowlist and argument structure; Satou displays the proposed
name, parameters and reasoning, then requires explicit **uppercase `YA`**
input before any tool is invoked.

If the model returns invalid JSON, a tool outside the allowlist, invalid file
path, extra parameters, or `none`, nothing runs. Approved calls are checked
again just before execution. The current tool registry cannot launch arbitrary
apps or execute shell commands.

## Windows setup

```powershell
cd C:\Users\William\Desktop\Satou-AI-Companion-Assistent
git switch develop
git pull origin develop
python -m unittest discover -s tests -v
python main.py
```

Try these interactive commands:

```text
Kamu > /ask Sistem operasi dan versi Python saya apa?
[Satou] Rencana tool: system_status
Parameter: {}
Alasan: ...
Setujui menjalankan tool ini? ketik YA: YA
{
  "os": "Windows",
  "release": "11",
  "python": "3.12.4",
  "architecture": "AMD64"
}
```

To list files:

```text
/ask Tolong tampilkan daftar file di workspace
```

To test file reading, ensure you have a harmless
`workspace/notes.txt`:

```text
/ask Tolong baca isi notes.txt di workspace
```

Type `tidak` or press Enter instead of `YA` to deny. Try
`/tool-audit` to see locally stored tool names, decisions and timestamps.

For direct/manual commands, the original `/tools` and `/tool NAME`
remain unchanged and work without the AI planner.

## v4.1.1 — Structured JSON planner fix

Windows validation confirmed **98/98 tests** for v4.1. One request,
`/ask Sistem operasi dan versi Python saya apa?`, returned JSON with
unexpected keys and was safely rejected. Reading `notes.txt` worked
with explicit `YA` approval and produced the correct local audit.

The planner now provides Ollama a JSON Schema with:
- Required keys: `tool`, `arguments`, `reason`
- Exact allowlisted tool values (`none` or one of three read-only tools)
- No additional top-level keys

A malformed reply causes at most **one corrective retry**; second failure
stops with a clear message, and no tool is run. The registry still validates
all arguments independently, and the user must still approve execution.

Run `python -m unittest discover -s tests -v` (expected **100 tests**),
then retry both `/ask Sistem operasi dan versi Python saya apa?` and
`/ask Tolong baca isi notes.txt di workspace`. Test rejection by typing
anything other than uppercase `YA`.

## Security and limitations

- **Text-only.** Voice transcription cannot request or approve tool
  execution via this path. Voice confirmation for uncertain STT inputs
  is tracked for a later milestone.
- **Not fully autonomous.** Only explicit `/ask` requests trigger planning.
  Normal chat remains normal local conversation.
- **Model decisions can be wrong.** The planner is asked to choose `none`
  when no tool fits. If it proposes an inappropriate tool, choose anything
  except `YA`.
- **No cloud transfer for planning.** The prompt is sent only to locally
  configured Ollama. No existing memories, credentials, workspace file
  contents, or conversation history are sent to the tool planner.
- **No automatic file disclosure to the LLM.** Tool results are printed
  locally after approval and are not fed into the model at this phase.
- **No dangerous tool permissions.** The registry offers read-only operations.
  Existing slash commands `/app` and `/open` are separate and remain
  explicit, with their previous allowlists.
- **Audit metadata only.** SQLite `tool_audit` stores tool name,
  decision (proposed, approved, denied, completed, failed), timestamp.
  It does not store user requests, filenames, or file contents.
- **Exact approval phrase.** Uppercase `YA` required. Voice can't
  supply approvals.
- All paths must remain within the workspace; read_text enforces its
  existing 256 KB and text-extension restrictions. Before a tool actually
  runs, arguments are validated again.
- The model may return invalid JSON. Satou will display a validation error
  and will not execute anything.

## Roadmap / voice misrecognition note

At a later milestone Satou will ask for confirmation or a new recording
when the transcript is ambiguous, for example:

```text
Satou > Aku mendengar "Kelaskan 3.4R menggunakan Python".
        Apakah itu benar? Tekan F9 untuk mengulang.
```

No unconfirmed transcript will ever authorize PC control. This is
**not implemented in v4.1**, and all existing voice behavior remains.

## Expected tests

Baseline v4: 85 tests passed on the user's Windows laptop. The new
`tests/test_tool_planner.py` adds 13 tests, so **98 are expected**,
pending user Windows validation.
