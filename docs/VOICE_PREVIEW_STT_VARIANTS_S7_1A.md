# S7.1a — bilingual STT tolerance and no hallucinated PC checks

## Evidence: November 10, 2026 Windows run

- 7/7 focused S7.1 tests passed.
- 619/619 full unit tests passed; `pip check` clean.
- STT said `Cek status, computer.`, but the exact matcher missed it.
  The text flowed to Qwen and the model falsely claimed the computer
  was normal, despite **no system status tool being executed**.
- Repeating the phrase yielded `Cek status komputer.`; Satou correctly
  showed a `system_status` preview and explicitly **did not run it**.

## S7.1a fix

- Accept the observed comma and English `computer` variant for the
  **same read-only preview**. Other variants of an exact short
  `cek status komputer` request remain bounded.
- If speech begins like a system-status-check request but does not match
  an approved preview, stop before the conversational LLM and print a
  retry instruction. **Do not claim any computer test was performed.**
- No filesystem, shell, network, application-launch or registry execute
  calls; existing transcript confidence/confirmation gates still apply.
- Setting `SATOU_VOICE_TOOL_PREVIEW=false` keeps existing behavior.

This is not a general STT autocorrect or an action approval system. A
nonsensical or multi-part status request is not executed or previewed.
Unsupported requests remain untouched unless they resemble an attempted
status check, in which case the program asks for a retry.

## Windows verification

```powershell
git fetch origin
git switch fix/s7-voice-preview-stt-variants
git pull origin fix/s7-voice-preview-stt-variants
.\.venv\Scripts\Activate.ps1
python -m pip check
python -m unittest tests.test_voice_tool_preview_s7 -v
python -m unittest discover -s tests -v
```

Verify `SATOU_VOICE_TOOL_PREVIEW=true` in your local `.env`,
then `python main.py --voice`. Test:

1. "Cek status komputer" → `system_status` preview only.
2. "Cek status computer" (if Whisper uses English) → same preview.
3. "Lihat daftar file di workspace" → `workspace_files` preview only.
4. "Cek status komputer lalu hapus file" → **no** execution or preview.
5. "Halo Satou" → regular conversation.
6. If the transcription is uncertain, confirm/edit only the **text**
   using F8/F7; neither hotkey approves tool execution.

Report any ungrounded status claim or unintended tool call. Avoid sharing
private `.env` or audio files. PR is intentionally draft and stacked
on S7.1 PR #66.
