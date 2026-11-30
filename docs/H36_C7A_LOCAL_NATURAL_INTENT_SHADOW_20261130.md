# H36-C7A — Local Natural Language Tool Intent Preview (2026-11-30)

## Scope and baseline

Stacked on H36-C6D.1 owner-reported Settings recovery checkpoint b52a269566d1b138b29ffca55f19c8e951b93a80. Native C6D standing consent and revocation, C6C multi-popup, and C5 voice acceptance remain pending. This stage is preview-only; no additional desktop authority.

## Behavior

Capri Settings > AI Models > Capri · Natural Tool Intent Preview (C7A) defaults OFF. Set true, save local settings, restart. Only current managed, validated GUI typed Chat with Assistant enabled and idle owner loop qualifies. Workspace, voice and research request types are excluded. Exact whole-phrase local aliases in Indonesian/English produce only a fixed preview for system_status, agent_desktop_status, agent_desktop_notepad_summary (UI count, not text), or pc_control (Settings navigation candidate, not focus). No Groq, Qwen, registry, desktop read, tool execution, new consent, or TTS is started by the recognized preview branch. No raw phrase appears in the new diagnostic/receipt; normal Chat storage policy still applies. Unknown, negated, mixed, ambiguous, unsupported or informational text does not match and follows existing ordinary routing. This is not a universal NLP classifier or privacy filter, and no additional tool access is enabled by it.

Examples:
- Capri, coba cek status komputerku.
- Tolong cek status agent desktop.
- Hitung jumlah elemen UI Notepad.
- Buka pengaturan PC Control.

Negative: jangan cek status komputerku; apa fungsi system_status?; cek status komputer lalu hapus file; baca isi notepad; fokus notepad. No C7A preview for these. Existing manual slash/tool and cloud policy unchanged.

## QA

Local owner commands:
```powershell
git fetch origin
git switch --track origin/feature/h36-c7a-local-natural-intent-shadow
python -m unittest discover -s tests -p "test_h36_c7a_natural_intent_shadow.py" -v
python -m unittest discover -s tests -p "test_h36_c6d_cloud_tool_standing_consent.py" -v
dotnet run --project apps/satou-planner-gui-smoke/Satou.PlannerGui.Smoke.csproj --configuration Release
dotnet build apps/satou-desktop/Satou.Desktop.csproj
.\Start-Capri-Full.cmd
```

Expected: 7 new Python test methods (including positive/negative subcases and mocked owner-loop early return), prior C6D 20, smoke 154 assertions; actual CI and native results pending. H36 workflow configured for Ubuntu/Windows and WinForms smoke.

Manual: verify default OFF (ordinary Chat unchanged); enable and restart; type positive examples in Capri Chat, expect local fixed preview, not a system status result or popup. Negative examples must not produce C7A preview. Disable and restart; verify preview disappears. Test existing slash independently; do not infer C6D consent acceptance from preview. F9/Gesture/voice integration is not in scope. No merge or owner-accepted checkpoint before evidence.

Next: C7B/C7C only after preview acceptance and native C6D consent validation; connect closed intent to trusted existing router, without letting classifier confer consent. C7D local natural response, C7E voice, C7F QA remain planned.
