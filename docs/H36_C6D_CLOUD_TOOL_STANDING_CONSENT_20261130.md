# H36-C6D — Capri Cloud Tool Standing Consent / Syarat & Persetujuan (2026-11-30)

## Owner baseline and test boundaries

The owner provided a Windows checkout/log for H36-C6C: Python focused **23/23 PASS**, .NET managed planner smoke **71/71 PASS**, WinForms build **PASS** (pre-existing CS0649 warning), and `Start-Capri-Full.cmd` successfully started voice + avatar + STT + TTS. The user also showed a local Chat transcript containing `system_status` and its Windows/Python JSON result. **That is not evidence that the full C6C `/plan` GUI YES/NO → model proposal → tool review → Jalankan/Batal sequence was accepted.** Native H36-C6C multi-popup safety acceptance remains **NOT TESTED**, and H36-C5 F9/F8 microphone/tool GUI remains **NOT TESTED**.

H36-C6A and H36-C6B independently had owner-verified real Groq Function Calling successes for the **system** synthetic/reviewed intent respectively; those milestones did not grant automatic desktop execution.

## User need

Repeated prompts for cloud transmission, suggestion review and tool execution are disruptive for narrowly scoped, harmless, explicitly approved reads. The owner requested a place in **Settings** to read terms, select the tools the cloud model may propose, and **approve them once**, so that future use does not always ask three separate questions.

This release implements **versioned, revocable, tool-by-tool standing authorization for TWO low-risk local read-only tools**. It is **not** blanket authorization for a model to inspect or operate the desktop.

## Permission policy (terms h36-c6d-v1)

| Intent in Capri Chat | Local tool | Standing authorization supported | Scope |
|---|---|---|---|
| `/plan system` or `/plan cek status komputer` | `system_status` | YES, independently selected | Local OS type/release, Python version, CPU architecture only |
| `/plan agent` or `/plan cek status agent desktop` | `agent_desktop_status` | YES, independently selected, additionally needs Agent Desktop read-only flag | Local readiness boolean and fixed reason code only |
| `/plan notepad` | `agent_desktop_notepad_summary` | NO | Still explicit cloud review, proposal review and local ToolPermissionGateway |
| `/plan pc_settings` | `pc_control` | NO | Settings navigation only, no focus action |
| Workspace/file reads, UI tree, clipboard, screenshot, web search, click/keyboard, file writes/deletes, Notepad focus | various | **NEVER** via this standing agreement | Remain unavailable or on their independently consented paths |

The complete terms appear inside **Settings → AI Models → CAPRI // SYARAT & PERSETUJUAN TOOL CLOUD**. On that page, checkboxes select `system_status` and `agent_desktop_status` individually; a separate **"Saya sudah membaca ... dan menyetujui"** checkbox is mandatory; **SETUJUI & SIMPAN IZIN** shows a final explicit confirmation. **CABUT SEMUA IZIN CLOUD TOOL** immediately saves `off/false` to the local `.env`.

The agreement is versioned: `SATOU_CAPRI_CLOUD_TOOL_TERMS=h36-c6d-v1`, with independently persisted `SATOU_CAPRI_CLOUD_TOOL_SYSTEM_STATUS` and `SATOU_CAPRI_CLOUD_TOOL_AGENT_STATUS`. All three values default to **OFF**. Terms must match the current exact version, or permission is refused. The three existing independent C6A, C6B, C6C shadow planner flags remain required. Ordinary Groq-chat toggles, model choices, voiced instructions and other saved preferences **do not grant this standing permission**.

The Python Settings snapshot is immutable during a session. Therefore **new permission grants need a Capri restart**. Every use and every execution also re-reads the narrowly selected consent fields from `ROOT/.env` before authorization; **revocation denies the next use/execution without waiting for a restart**. Missing, symlinked, duplicate-key, invalid or oversized consent files fail closed. Changing the text of the terms version would invalidate saved consent.

## New authorized path (no repeated popup)

1. The user **explicitly types** `/plan system` or `/plan agent` in the managed Capri Chat. This is still a per-task request; no passive, spontaneous, background, F9, or model-only invocation is introduced.
2. Python validates Capri identity, all three planner flags, consent terms, the selected specific tool, independent Agent Desktop flag where relevant, safe no-argument tool schema, idle VoiceEngine ownership, and a small session use budget. It checks **both the frozen Settings snapshot and current local .env**. It does not reuse previously issued network consent tokens.
3. For a standing-approved intent, Python sends the **fixed source-owned public English canonical sentence** and exactly one function name option to Groq. There is **no recurring cloud/GUI YES/NO** in this branch. This is already authorized by the explicit, revocable terms accepted in Settings. No private UI/chat text is collected.
4. Groq must return the exact single function enum matching the original intent. Malformed, incorrect, repeated or extra function calls are rejected by the C6A/C6B parser. No model-selected arguments or file/window names are supported.
5. Only the trusted **Python VoiceEngine** may approve execution of that *specific already-consented* local read. The registry contract is checked again to be local-read, side-effect-free and **zero arguments**. The owner writes a tool audit before a background local read. Gesture, F9/ESC/STOP, PC session changes, character switching, stale request IDs, consent revocation, audit error or competing work cancel / discard output.
6. A separate fixed-schema `planner.auto_result` packet displays the result in Capri Chat. It accepts only a few predefined `system_status` string fields or `agent_desktop_status` readiness/reason fields. **The result is never included in a follow-up Groq API call.**
7. Limits: **maximum 20 auto reads per Capri process** and **minimum 2 seconds between automatic reads**. When not eligible or a limit is reached, Capri falls back to the original one-shot manual consent route (never silently elevates permissions).

## Privacy promises and limits

- The cloud model may **propose a tool ID**; it does not directly access Python tools or the desktop. The only provider request content remains the locally known canonical sentence, fixed system instruction and closed tool-ID enum.
- This limited standing grant allows Python to execute exactly the two preselected **local-only** read tools without repetitive clicks. It is not the same as granting Groq raw tool outputs, window titles, UI text, screenshots, clipboard, file data, memory or process information.
- The provider still processes the fixed public canonical text online; even actual Zero Data Retention (ZDR) is not equal to offline execution, and this feature cannot attest the account's ZDR policy.
- This release does NOT enable automatic contextual tool calling from ordinary conversations. It only handles explicit `/plan` requests using the existing closed grammar. A future natural-language/autonomous planner needs its own provenance, consent and safety review.
- The existing **ToolPermissionGateway** is unchanged for tools outside the two standing-approved IDs. PC focus/action consent, Gesture takeover, cloud chat settings and voice F9/F8 remain independent.
- The `agent_desktop_status` runner is asynchronous so it does not block STOP while its local probe is running. A probe already started may finish but its result is discarded after cancellation.
- Consent is a local file-backed user preference, not a signed cloud credential. Repeated runs still depend on the trusted local machine and current .env state.

## Automated QA

CI: [H36 #46375001122](https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46375001122) — **3/3 PASS** on executable SHA `38a1145398e32a319cab79705e1c0dd8e2706ee4`, Python **370/370 Windows** and **370/370 Ubuntu**, including **20/20 H36-C6D standing-grant/revocation tests**, WinForms build PASS, managed planner GUI smoke **76/76** (now includes fixed result validation), C5 voice **33/33**, C4 slash **26/26**, PC Control **66/66**, hold-menu **7/7**. All Groq responses are mocked in CI; no real cloud request is made by these tests.

```powershell
python -m unittest discover -s tests -p "test_h36_c6d_cloud_tool_standing_consent.py" -v
dotnet run --project apps/satou-planner-gui-smoke/Satou.PlannerGui.Smoke.csproj --configuration Release
dotnet build apps/satou-desktop/Satou.Desktop.csproj
```

## Native Windows acceptance — **NOT TESTED for H36-C6D**

1. Fetch and switch to `feature/h36-c6d-cloud-tool-standing-consent`, run focused tests/build and launch `Start-Capri-Full.cmd`.
2. Verify default permission OFF. A manual `/plan system` must still show the C6C **Izin Kirim Groq** modal; no tool runs without its separate local approval.
3. In Settings → AI Models, read terms; select ONLY `system_status`, check the explicit terms box, and click **SETUJUI & SIMPAN IZIN**. Accept the separate save confirmation; inspect the local `.env` consent values (never paste API keys in test logs).
4. **Restart Capri** so Python loads the new grant. Keep three C6A/B/C flags ON; keep Gesture OFF. In Capri Chat type **`/plan system`**: it should make one fixed canonical Groq Function Calling request, then show local system JSON in Chat **without three modal confirmations**. This is not a universal chat message; use the slash command.
5. Confirm the result has ONLY the four fields `os`, `release`, `python`, `architecture`. No tool result may appear in a Groq follow-up request.
6. Try `/plan notepad` or `/plan pc_settings`: they should **still require the original prompts** and separate safety checks. No new PC action permissions should be issued.
7. Optional: enable Agent Desktop read-only separately, grant `agent_desktop_status` in Settings, restart and verify `/plan agent` with fixed readiness result. Agent Desktop statuses are not UI screenshots.
8. Click **CABUT SEMUA IZIN CLOUD TOOL** *while Capri is still open*, then issue a fresh `/plan system`. It should return to normal C6C manual cloud/tool preview flow; do not get auto execution on a revoked receipt.
9. Negative: malformed/unknown slash, altered/missing consent flags, symlink/duplicate .env, stale/replayed result packet, STOP/F9/ESC while network/read running, active Gesture, PC session takeover, changed character, model suggesting another tool, audit failure and 20-per-session/2-second use limits must all deny auto execution.
10. Explicitly keep H36-C5 F9/F8 and previous C6C negative native acceptance **NOT TESTED** unless tested separately.

## Checkpoint and follow-up

Keep a stacked **Draft** PR and synthetic checkpoint separate from the user acceptance. Do not merge this milestone based only on CI. A later stage can explore an optional natural-language tool planner, more granular and time-limited owner permissions, visible access/audit history, or automatic calls from ordinary cloud conversation **only after** safety and privacy review.
