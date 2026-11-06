# Satou AI Core v4 — Phase 1: Safe Read-Only Tool Foundation

**Status:** implemented in `develop` for Windows validation. This is the
tool infrastructure and an explicit CLI interface, **not autonomous AI tool
calling**.

## Why this stage comes next

Whisper base CPU, cached Qwen3.5 2B, Piper TTS and live token streaming have
passed 76 offline unit tests on the user's Windows laptop. There are still
occasional transcription errors, but they do not block developing the
permission model for future desktop actions.

## Available read-only tools

| Tool | Argument | Allowed behavior |
| --- | --- | --- |
| `system_status` | none | OS, OS release, Python version, architecture |
| `workspace_files` | none | Up to 100 allowed top-level filenames |
| `read_workspace_file` | `{"path":"notes.txt"}` | Read allowed text file inside `SATOU_WORKSPACE` |

Workspace file reading enforces the existing constraints in
`satou/tools/pc.py`: resolved paths must stay inside the workspace,
allowed text suffixes only, maximum **256 KB**, UTF-8.

No shell execution, file writing/deleting, internet browsing, or arbitrary
app launching exists in the registry. Existing explicit CLI commands
`/app` and `/open` are separate and keep their previous allowlists.

## Running

```powershell
git switch develop
git pull origin develop
python -m unittest discover -s tests -v
python main.py
```

At the text prompt, enter these commands:

```text
/tools
/tool system_status
/tool workspace_files
/tool read_workspace_file {"path":"notes.txt"}
```

To try reading a file, create a harmless `workspace/notes.txt` yourself
with sample text (the registry does not write files). The `/tool` command
requires explicitly typed text in the main CLI. Spoken utterances from
`python main.py --voice` **do not execute tools**.

## Next stage — AI tool planning and permissions

Once the registry is validated, next steps are:

1. Strictly typed **tool-call proposals** from Ollama (not regex detection
   of commands inside ordinary chat text).
2. Separate proposal and permission checks from actual execution.
3. Require user consent for state-changing actions, and never rely on
   the LLM's own claim that permission was granted.
4. Revalidate tool name/arguments on execution.
5. Show an audit trail of requested, approved/denied and executed actions.
6. Keep screen, mic, camera and write operations gated behind separate
   opt-ins when those abilities are built.

## Noted backlog: Voice transcript confirmation

**Requested behavior:** When a transcript is ambiguous, Satou should
ask, e.g. "Aku menangkap 'Kelaskan 3.4R menggunakan Python'. Apa itu
yang kamu maksud? Coba ulangi jika belum tepat." The follow-up should
allow re-recording with F9 or explicit confirmation, **without sending
the unconfirmed text to the AI**.

Important design requirements:
- Use several signals (confidence, absurd tokens, transcription repeats)
  rather than treating a single avg_logprob as a probability of correctness.
- Avoid constantly interrupting clear, natural sentences.
- Never execute a PC action based on an unconfirmed ambiguous voice
  transcript, even if the LLM thinks it understood.
- Do not save unconfirmed messages as user intent or long-term memory.
- An ESC while awaiting confirmation cancels the pending utterance.
- This is tracked for the next **Voice Reliability & Confirmation**
  milestone, after the safe tool permissions backbone is implemented.

## Current known limitations

- The tool registry cannot yet be invoked by the AI model; no
  autonomous tool calling is claimed.
- The operating system details are drawn from the local Python process.
- No new packages are needed for phase 1.
- The `requests` dependency warning seen during Whisper initialization is
  a separate environment issue; it has not prevented functional tests.
