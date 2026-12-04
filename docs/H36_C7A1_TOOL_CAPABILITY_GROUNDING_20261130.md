# H36-C7A.1 — Tool Capability Grounding & Identifier Formatting (2026-11-30)

**Owner update (2026-11-30):** Python C7A.1 10/10, C7A 7/7, C6D 20/20, managed smoke 161/161 and WinForms build PASS (existing CS0649). Native capability answers matched registry, unknown tool rejected, agent ID underscores preserved, unrelated read_csv used ordinary Groq chat. H36 CI 46388238721 and H39 CI 46388238724 succeeded on dc9d78deac3553227d712045f3fa1bae012c79c7. Acceptance is limited to the reported cases; Notepad preview formatting, OFF-mode and live C6D consent/revoke were not independently exercised. Next C7B–D: local typed routing with separate per-tool standing permissions and natural result formatting.

## Parent and scope

Stacked on owner-reported C7A 4/4 positive and 4/4 negative typed preview cases, checkpoint 4cffcbefb50fe1b6d8c73a58ca47c3ae002336ce. C7A CI H36 #46384364547 and H39 #46384364527 passed on 3a323bfadadfb6827fbabf6fa3d2913dc858361b. Owner observed missing underscores and an invented system_status capability (internet, disk, processes).

## Implementation

- Metadata-only registry catalog uses the same handler allowlist as SafeToolRegistry, deep copies contracts, does not resolve workspace or run handlers.
- Exact, bounded capability questions in validated Capri managed typed Chat are answered locally before model routing, independently of the C7A preview flag. Results describe configured availability, not runtime health, permission or successful execution. Disabled tools are explicitly marked. System fields derive from registered result schema. PC Control Settings navigation is separately described, not a registry tool or authorization to focus.
- Unknown explicit tool questions receive a local not-registered answer; unrelated programming identifiers and unmatched prompts retain existing routing. No general privacy filter or arbitrary-language guarantee.
- Tool identifiers use inline code in preview and capability output. Desktop Markdown regex prevents intra-word underscore emphasis while retaining standalone italic/bold.
- No new permission, provider call, desktop read, TTS, voice routing, or execution is added. Existing C6D and PC/Gesture safeguards unchanged.

## QA pending

```powershell
git fetch origin
git switch --track origin/feature/h36-c7a1-tool-capability-grounding
python -m unittest discover -s tests -p "test_h36_c7a1_tool_capability_grounding.py" -v
python -m unittest discover -s tests -p "test_h36_c7a_natural_intent_shadow.py" -v
python -m unittest discover -s tests -p "test_h36_c6d_cloud_tool_standing_consent.py" -v
dotnet run --project apps/satou-planner-gui-smoke/Satou.PlannerGui.Smoke.csproj --configuration Release
dotnet build apps/satou-desktop/Satou.Desktop.csproj
.\Start-Capri-Full.cmd
```

Expected counts (not yet run by author): 10 C7A.1 methods, 7 C7A, 20 C6D, 161 headless smoke assertions. H36 CI includes C7A.1 on Windows and Ubuntu. Native renderer verification remains owner QA.

Manual: ask "Apa fungsi system_status?", "Apa saja yang bisa kamu lakukan di komputerku?", "Apa fungsi agent_desktop_status?", "Apa fungsi agent_desktop_notepad_summary?", "Apa fungsi pc_control?", "Apa fungsi tool unknown_tool?". Check configured availability, no invented scope, no Groq call for matched capability questions, correct underscores. Turn C7A preview ON and restart; repeat agent/notepad intent preview and check full IDs. Ordinary programming questions such as "Apa fungsi read_csv?" remain normal chat. Disable preview and verify capability questions still answer locally. Native C6D standing consent/revocation and C5/C6C acceptance remain pending.

Next: C7B/C7C trusted natural intent routing and live standing consent acceptance. No new execution authority in C7A.1. Keep stacked Draft PR.
