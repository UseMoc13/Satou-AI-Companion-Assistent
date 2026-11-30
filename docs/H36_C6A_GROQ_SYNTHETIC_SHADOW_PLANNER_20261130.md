# H36-C6A — Groq Function Calling: Synthetic-Only Shadow Planner (2026-11-30)

## Owner and milestone gates

**Owner live Groq Function Calling result (2026-11-30):** In native Windows terminal, with the independent shadow opt-in enabled, the owner ran `/capri-plan live-synthetic system`, explicitly typed `KIRIM SINTETIS`, and received:

```text
[H36-C6A] fixture=system; outcome=suggested; tool=system_status; reason=shadow_only; executed=false; desktop_read=false; ui_uploaded=false
```

This is the **real-network synthetic `system` fixture's first confirmed owner-reported success**, unlike the offline `/capri-plan qa` mock. It confirms the tool proposal was accepted by the parser; the code path remains non-executing. No other fixture has owner-reported live success. This does NOT verify Groq ZDR configuration, any accessibility-tree upload, real user request planning, actual desktop manipulation, or H36-C5 voice and GUI. The latter remains **NOT TESTED**.


H36-C5 **HAS NOT BEEN TESTED NATIVELY** on Windows F9/F8 or in the GUI. Owner explicitly deferred voice and GUI tests; 23/23 Python unit tests, 33/33 .NET smoke tests and successful WinForms build do NOT amount to owner acceptance. Keep Draft PR #81 pending. H36-C4 slash catalog main path and H36-C3B.1 Notepad focus happy path had separate owner acceptance, but native STOP/restart/Gesture safety cases remain pending.

This C6A milestone is stacked on C5 but adds no dependency on unverified voice behavior.

## What this stage implements

Groq may be called manually to **propose one structured tool name**, using its Local Function Calling protocol with the source-controlled model openai/gpt-oss-20b. Only a finite allowlist of tool identifiers and four source-owned **synthetic public scenarios** ever enter the request: system (OS/Python status), agent (Agent Desktop readiness), notepad (UI element count), pc_settings (navigation to the manual PC Control permission page).

The output is a fixed diagnostic receipt containing only fixture, outcome, selected ID and standardized reason, plus executed=false; desktop_read=false; ui_uploaded=false. No tool call returned by Groq is executable. There is no bridge to Python SafeToolRegistry.execute, Notepad focus, WinForms GUI permission, screen, camera, clipboard, local files or memory. No raw model response goes to logs or chat.

**Not implemented yet:** live natural-language planner for real chat/F9, live UIA tree or screenshot sharing, Groq-generated GUI approval, function-result feedback, arbitrary tool execution, multi-step planning or desktop agent autonomy. This is H36-C6A *synthetic-only shadow*, not full H36-C6.

## Enable/consent/privacy

The separate environment setting SATOU_CAPRI_GROQ_PLANNER_SHADOW is **false by default**, and is available in Capri Settings → AI Models → Capri · Groq Tool Planner SHADOW. Turn it on and restart before requesting any live synthetic Groq inference. Groq chat being active is NOT equivalent to planner consent.

Each live request additionally requires manually entering **KIRIM SINTETIS** in the terminal after a clear explanatory prompt. Any other response cancels without network access.

Only trusted terminal mode in a Capri session with Assistant enabled can run this test. A separate Agent Desktop tools opt-in is needed to include agent, notepad or pc_settings tool proposals; system status works without that opt-in. The pc_settings proposal refers only to navigating to Settings, not focusing Notepad.

The API key remains in the trusted Python environment; no API key value is printed or placed in any model message. No raw user text, app/window title, accessibility tree, screenshots, documents or file contents are sent. ZDR reduces certain provider-retention risks but does not eliminate inference-time processing or independently authorize sharing. The feature cannot verify your Groq organization's active ZDR configuration.

## Manual CLI checks on Windows

After saving the setting and restarting, open a **separate text-only CLI session**:

    python -m satou.cli --character capri

Inside that CLI, type these commands (they are not PowerShell commands):

    /capri-plan status
    /capri-plan fixtures
    /capri-plan qa

These three operations use NO network and do not require a Groq API key.

Optionally, to send exactly **one source-owned synthetic prompt** after a new per-request confirmation, type:

    /capri-plan live-synthetic system

Read the prompt, then type KIRIM SINTETIS to permit this one request. Real network access additionally requires a correctly configured GROQ_API_KEY. The model might propose system_status, decline, or return a malformed function call; none execute tools. Errors are reported as fixed categories. No automatic retry or fallback.

The other synthetic fixtures are agent, notepad and pc_settings, available only when the existing Agent Desktop read-only tools are separately opted into.

## Security invariants

- Source-controlled fixed HTTPS destination: https://api.groq.com/openai/v1/chat/completions (no other endpoint).
- Fixed Local Function Calling function: suggest_capri_local_tool; single string parameter tool_id; enum derived from local read-only registry and an independently gated pc_control Settings-navigation choice.
- No built-in Groq browser/code tools, remote MCP or external tool servers.
- Strict maximum request size 3.5 KB, response size 24 KB, 128 completion tokens, 15-second timeout, no retries.
- Reject duplicate JSON keys, additional arguments, unknown functions, unknown tool IDs, multiple tool calls, wrong finish reason and invalid response envelopes.
- Never interpret response content as an instruction. No Groq request unless a trusted manually initiated live-synthetic fixture passes both opt-in and a new terminal confirmation.
- CI clears GROQ_API_KEY and explicitly disables the shadow setting. It substitutes mocked HTTP responses and performs zero real Groq requests.

Official references: Groq Local Tool Calling (https://console.groq.com/docs/tool-use/local-tool-calling); GPT-OSS-20B model (https://console.groq.com/docs/model/openai/gpt-oss-20b); Groq Your Data / ZDR (https://console.groq.com/docs/your-data).

## Verification

Focused tests:

    python -m unittest discover -s tests -p "test_h36_c6a_groq_shadow_planner.py" -v
    python -m unittest discover -s tests -p "test_h36_c5_capri_voice_tool_selection.py" -v
    dotnet build apps/satou-desktop/Satou.Desktop.csproj
    dotnet run --project apps/satou-voice-tool-smoke/Satou.VoiceTool.Smoke.csproj --configuration Release
    dotnet run --project apps/satou-pc-control-smoke/Satou.PcControl.Smoke.csproj --configuration Release

Synthetic CI is NOT native user acceptance of C5 or real live Groq Function Calling. Keep the stacked C6A PR Draft while owner testing remains pending.

## Next stage

H36-C6B should evaluate explicit live user request provenance, privacy filtering, selective local-only processing, separate planner consent, and adversarial model/target changes in shadow mode first. A model-selected action must still go through the existing Capri permission gateway with an independent human review. H36-D expands Agent Desktop operation types under separate safety gates, not a blanket permission to read or control the desktop.
