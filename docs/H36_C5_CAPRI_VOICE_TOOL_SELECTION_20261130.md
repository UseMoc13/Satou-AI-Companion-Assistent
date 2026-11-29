# H36-C5 — Capri Voice Tool Selection (2026-11-30)

> **Owner status (2026-11-30): H36-C5 GUI/Voice Windows NOT TESTED.** The owner explicitly deferred native testing. Verified locally: Python focused tests **23/23 PASS**, .NET voice smoke **33/33 PASS**, WinForms build PASS (pre-existing CS0649 warning). Do not treat these as F9/F8, GUI popup or Agent Desktop acceptance. Draft PR #81 must remain Draft.

## Baseline and scope

Parent: `feature/h36-c4-inline-slash-catalog`; owner accepted the H36-C4 main Windows GUI path, with local Slash smoke **26/26 PASS** and WinForms build PASS. H36-C3B.1 manual Notepad focus was independently accepted for its happy path. This H36-C5 milestone adds an **optional voice entry point to the existing LOCAL tool picker**, not Agent Desktop autonomy or Groq Function Calling.

Enable setting in Capri Settings → Voice:
- `SATOU_CAPRI_VOICE_TOOL_SELECTION=true`, **default false** and requires restart.
- Existing `SATOU_VOICE_CONFIRMATION=true` must remain enabled.
- A separate existing `SATOU_CAPRI_AGENT_DESKTOP_TOOLS_ENABLED=true` must be explicitly opted into for Agent Desktop read-only choices or the PC Control Settings navigation choice. Neither flag is permission to run a PC action.

## Two-turn workflow (F9/F8 and independent GUI approval)

1. With Capri managed desktop, use **F9** to say exactly **"Capri tool"** (also accepts **"Capri tools"**). The audio is transcribed locally by Whisper. Regardless of STT confidence, **F8 is mandatory** to confirm this first phrase. The trigger itself never uses Groq/Qwen or executes desktop operations.
2. Python creates a one-time **30-second, RAM-only selection session** and Capri displays a bounded local hint. The mode is not a permission token.
3. Use **F9** again and say one of these exact Indonesian selections; **F8 is mandatory again**:
   - `status komputer` or `status sistem` → `system_status` (existing read-only GUI tool).
   - `daftar file workspace` or `daftar berkas workspace` → `workspace_files` (existing read-only GUI tool).
   - `status agent desktop` or `status agen desktop` → `agent_desktop_status`, only if separately enabled.
   - `ringkasan notepad` or `jumlah elemen notepad` → `agent_desktop_notepad_summary`, only if separately enabled.
   - `fokus notepad` or `pengaturan pc` → **PC Control Settings navigation only**; never directly calls `pc.action.prepare` or focuses a window.
4. Python checks the owner's session, expiration, exact alias and current `SafeToolRegistry` allowlist. Any unknown, malformed, expired, revoked or unavailable choice is discarded locally. No fallback to LLM/chat/tool execution; no guessed names, arguments or targets.
5. Once the F8-confirmed selection has been consumed, Python emits one bounded `voice.tool.choice` message with a fixed `stage` and known tool ID, **not any UI/screen/file text, raw transcript, prompt, API key or approval token**.
6. WinForms revalidates the message against its fixed enum. It opens the existing ChatPanel and calls the same **`RequestTool → submitTool → Python ToolPermissionGateway → local GUI preview + Jalankan/Batal`** route for read-only tools. The human must separately approve the actual tool; F8 is only transcript confirmation and is never action approval.
7. `pc_control` just opens the existing Settings → PC Control page. Its one-time Notepad focus flow remains guarded by PC START, distinct GUI preview, Yes/No consent, session lease, STOP/PAUSE, and G7 focus checks. No direct voice focus.

### Cancel and expiry behavior

- **Esc** interrupts voice processing/review; **Batal** as the second F8-reviewed phrase cancels the selection.
- Voice mode expires 30 seconds from first F8 confirmation; it does not auto-rearm.
- Character switch, quit, GUI Chat/tool conflict, Groq mode transition, Gesture process lifecycle and PC STOP/PAUSE revoke pending voice selection. PC heartbeats do **not** revoke it.
- A changed tool allowlist, stale token, unavailable UI/approval, or invalid stage fails closed. There are **no retries** or implicit permissions.
- Existing `/tools`, `/` inline search, F9/Whisper, voice correction, Groq typed chat and Satou local modes are unaffected when the new setting remains OFF.

## Privacy and security contract

- Full audio transcriptions are processed by **local Whisper**, not Groq. The trigger and tool names are matched by exact deterministic parsing in Python; the route is intercepted **before** web/Groq/model/legacy voice tool routing.
- ZDR does not authorize uploading private UI, accessibility trees, screenshots, window titles, file paths, clipboard or tool results. **H36-C5 does not send any desktop-derived data to Groq**.
- The generic `read_workspace_file` operation, which needs a path, cannot be selected through this closed voice set. No arbitrary app opening, typing, clicking, sending messages, running shell commands or reading contents.
- The Stage protocol is local display/selection only. It cannot be treated as an action permission, even when a model could generate a similar string. Python owner and WinForms each validate.
- Stop/PAUSE while an OS focus action is already in flight cannot roll back a focus delivered to Windows; H36-C3B.1 permission behavior remains unchanged.

## Synthetic verification

```powershell
python -m unittest discover -s tests -p "test_h36_c5_capri_voice_tool_selection.py" -v
python -m unittest discover -s tests -p "test_h36_c3b_pc_gui_consent.py" -v
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-voice-tool-smoke/Satou.VoiceTool.Smoke.csproj --configuration Release
dotnet run --project apps/satou-slash-catalog-smoke/Satou.SlashCatalog.Smoke.csproj --configuration Release
dotnet run --project apps/satou-pc-control-smoke/Satou.PcControl.Smoke.csproj --configuration Release
```

**Verified CI:** [H36 workflow #46296309440](https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46296309440) **3/3 PASS** on executable SHA `22af0fc242f8b72b30ad976f09028aec4c820385`: Python **262/262 Windows**, **262/262 Ubuntu** (new focused **23/23**), .NET WinForms desktop build PASS, voice tool smoke **33/33 PASS**, slash smoke **26/26 PASS**, PC Control **66/66 PASS**, hold-menu **7/7 PASS**. The build retains only the existing nonfatal SettingsForm.receiveFacts CS0649 warning.

GitHub Actions H36 tests Windows and Ubuntu Python, Windows .NET build and all smoke suites. These are synthetic checks and **do not prove live microphone transcription or GUI tool confirmation**. Keep PR Draft until the owner verifies real F9/F8 selection on Windows.

## Owner native Windows acceptance checklist

1. Default OFF: say "Capri tool" via F9. Confirm that it does not activate a tool, open a PC permission popup, or route a desktop tool to Groq.
2. In Settings → Voice, change Capri tool selection to TRUE, save, **restart Capri**. Keep existing voice confirmation ON and Gesture OFF.
3. F9 say "Capri tool", review transcript, F8. Observe Capri's fixed 30-second hint. Then F9 say "status komputer", F8. The existing Chat tool preview must appear; **deny**, verify no execution. Repeat and approve once, verify read-only result.
4. Repeat for "status agent desktop" only after enabling the separate Agent Desktop opt-in. Voice selection must not leak any screen content. 
5. Say "fokus notepad": it should navigate to Settings → PC Control, **not focus Notepad**. Starting/approving a PC session and confirming the separate Notepad preview is still required.
6. Test ambiguous/unsupported phrase, absent agent opt-in, wrong tool name, second phrase after 30s, ESC/Batal, character switch, PC STOP/PAUSE, Gesture active, and trying to send another Chat request mid-selection. None may execute a tool.
7. Verify ordinary F9/typed Groq conversation still works with no voice mode active. Test restart resets mode (default session OFF) without preserving any voice selection token.

## Next roadmap

- H36-C5: synthetic CI + user Windows acceptance, checkpoint; Draft PR only.
- H36-C6: tightly typed Groq/local **suggestion-only** tool planner in shadow mode first; explicit opt-in, no raw UI tree or screenshot upload, no model-controlled execution, per-action user permission.
- H36-D: extend Agent Desktop capability by independently audited operation class (windows, accessibility, controls, keyboard, file/clipboard), never blanket permission.
