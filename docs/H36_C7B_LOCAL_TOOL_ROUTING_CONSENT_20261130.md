# H36-C7B — Local Natural Tool Routing, Standing Consent & Natural Results

**Owner Windows acceptance (2026-11-30):** Python C7B 14/14, C7A.1 10/10, C6D 20/20; smoke 181/181; build PASS with existing CS0649. Initial live route remained preview C7A; later owner confirmed saved and effective auto mode, all three local grants true, then fresh startup produced actual C7B results for system_status (Windows 11/Python 3.12.4/AMD64), agent_desktop_status (ready), and agent_desktop_notepad_summary (74 UI elements). Recommendation returned a suggestion only. Scoped native happy-path acceptance: three natural reads and one recommendation. No evidence of live revocation, repeated same-tool automatic calls, PC/Gesture collision or C6D cloud live consent; remain pending. Next D1/D2 capability inventory and bounded app/window discovery.

Stacked on scoped H36-C7A.1 owner acceptance c67194f56b3f37b420bbbd6140071c1aa3f2b8f7. Owner logs: C7A.1 10/10, C7A 7/7, C6D 20/20, managed smoke 161/161 and build PASS; capability answers and agent ID correct. C7A.1 CI H36/H39 passed. Native C6D cloud grant/revoke, C5 voice and C6C multi-popup remain pending.

## User requirement

Capri should recognize tools, recommend the appropriate tool, explain its real function, execute explicitly requested tools without repeated approval when already granted, and return natural results. Existing capability grounding remains. This stage implements a local typed Chat path for three bounded no-argument read tools, not unrestricted Agent Desktop access.

## Settings and behavior

Settings > Assistant Tools > PC Control > CAPRI // IZIN TOOL LOKAL. Select OFF (default), Saran (recommend without executing), or Otomatis (explicit recognized command plus saved per-tool permission). Check selected system_status, agent_desktop_status, agent_desktop_notepad_summary and terms; click SIMPAN MODE & IZIN TOOL LOKAL, confirm once, restart. Agent tools also require the prior independent read-only opt-in. PC session should be OFF, Gesture stopped. No Groq planner flags or API call required. Existing cloud consent remains separate, unchanged; no automatic migration of cloud grants to local grants.

The terms version h36-c7b-v1, mode and each grant are stored in safe .env keys. Both immutable startup settings and live file must permit execution; missing/duplicate/invalid receipt denies. New grants require restart. Live revoke prevents the next execution and discards in-flight results; a read already dispatched cannot be undone. The existing PC Control, Gesture, F9/ESC and owner event-loop interruption and audit remain required. Max 20 automatic reads per process, min 2s interval. Only exact known requests in validated managed typed Chat are eligible. Suggestion phrases (e.g. Tool apa yang cocok untuk mengecek status komputer?) never execute. Unmatched text follows prior routing. Recognized local tool intents do not invoke Groq/Qwen; results are formatted locally without LLM, not placed in model history. Speech output, voice natural routing, multi-step tasks, workspace content, window action and broader Agent Desktop adapters remain future work.

## Owner QA (pending)

```powershell
git fetch origin
git switch --track origin/feature/h36-c7b-local-tool-routing-consent
python -m unittest discover -s tests -p "test_h36_c7b_local_tool_routing.py" -v
python -m unittest discover -s tests -p "test_h36_c7a1_tool_capability_grounding.py" -v
python -m unittest discover -s tests -p "test_h36_c6d_cloud_tool_standing_consent.py" -v
dotnet run --project apps/satou-planner-gui-smoke/Satou.PlannerGui.Smoke.csproj --configuration Release
dotnet build apps/satou-desktop/Satou.Desktop.csproj
.\Start-Capri-Full.cmd
```

Expected 13 new Python methods, 181 headless smoke assertions (targets, not observed results). CI configured for Windows and Ubuntu.

- Saran mode: ask "Coba cek status komputerku." and "Tool apa yang cocok untuk mengecek status komputer?" — recommend only, no execution.
- Otomatis: approve system only, restart, type "Coba cek status komputerku." — actual OS/Python response in natural text without repeated popup. Agent status must still be blocked without its local grant.
- Add agent and Notepad grants, restart. Ensure Agent Desktop read-only enabled and exactly one Notepad open. "Tolong cek status agent desktop." and "Hitung jumlah elemen UI Notepad." — actual readiness/count in prose, not document contents. Close Notepad and check friendly failure; no fabricated count.
- Repeat approved command after 2s — no repeated popup. Explicit suggestion never runs even with grant. Negative/mixed/unsupported instructions never run from C7B.
- Revoke all while Capri remains open; recognized request must not execute. Restart and verify mode OFF. Test PC session/gesture conflicts and cancellation, prior slash flow separately.
- Check terminal [H36-C7B] local tool result=<fixed tool ID>. Not a packet capture or cloud attestation. Old C7A preview can still show when C7B starts OFF.

## Next

Dedicated Agent Desktop menu refinement, full installed CLI capability audit (D), expand multi-app observation and app/window management via validated local adapter; then C7E voice/Gesture, actions and orchestration using full roadmap. Do not merge or label native acceptance until tested. No blanket permission for arbitrary computer action.
