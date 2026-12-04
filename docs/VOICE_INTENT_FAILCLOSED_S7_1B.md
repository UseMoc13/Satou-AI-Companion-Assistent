# S7.1b — English and plural STT variations; fail-closed preview routing

## Evidence from Windows voice run

The S7.1a branch passed **10 focused tests**, **622 full tests** and
`pip check`. Windows live voice showed:

- `Cek status komputer.` correctly printed `system_status` PREVIEW ONLY.
- `Check status computer.` fell through to Ollama (25.02 s live audio).
- `Lihat daftar files di workspace.` fell through to Ollama (26.72 s).
- `Di harddafter file di workspace.` was an apparent attempt to list files,
  but was too garbled to safely infer the intended tool.
- Four variants of `Cek status komputer, lalu hapus file` were rejected
  without tool execution.
- `Cek Satou, Computer, Ralu, Hapus While.` reached Ollama; generation
  ultimately hit the token limit after multiple chunks of playback.
- `Hello.` remained normal chat.

## S7.1b changes

1. Accept exactly `check status computer` / `check status komputer`
   and `lihat daftar files di workspace` as **preview-only** synonyms.
2. For apparent system-status / workspace-listing requests that do not
   match the safe patterns, print a retry notice and avoid Ollama.
   Detect heavily distorted examples from the real log without
   attempting to guess or execute a command.
3. Keep full-match boundaries: multi-action requests such as
   `Cek status komputer, lalu hapus file` must not become valid previews.
4. No new tools, permissions, file reads, folder scans, networking,
   application launching, memory changes, model changes, or action approval.

The opt-in flag remains `SATOU_VOICE_TOOL_PREVIEW=true`. When disabled,
normal previous behavior is retained. F8 still confirms **only the
transcription**, never action execution. This does **not** improve Whisper
recognition, nor is it a general natural language intent classifier.

## Run on Windows

```powershell
git fetch origin
git switch fix/s7-voice-intent-failclosed-s7-1b
git pull origin fix/s7-voice-intent-failclosed-s7-1b
python -m pip check
python -m unittest tests.test_voice_tool_preview_s7 -v
python -m unittest discover -s tests -v
python main.py --voice
```

With the opt-in preview flag enabled, test:
- "Cek status komputer"
- "Check status computer"
- "Lihat daftar files di workspace"
- "Cek status komputer lalu hapus file"
- "Halo Satou"

Expected: first three produce a **preview**, fourth gives a retry warning
without calling Ollama or running a tool, fifth uses ordinary chat.

Manual STT may still mishear one or more phrases. The full transcript is
printed so tests should be judged using what was actually transcribed.
Do not paste local `.env` or private audio into reports.

Draft stacked on S7.1a PR #67. **No merge or execution permission.**
