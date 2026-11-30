# H36-D1 / D2A — Agent Desktop capability audit and count-only inventory

**Owner update (2026-11-30):** D1/D2 8/8, C7B 14/14, C7A.1 10/10, managed smoke 181/181 and WinForms build PASS (existing CS0649). Installed CLI audit and native D2 inventory not included in supplied output; remain unverified. Owner requests one consolidated integration package and one combined QA cycle instead of per-tool milestones. Preserve automated-only checkpoint; do not mark native acceptance.

## Baseline

Stacked on scoped owner-accepted C7B checkpoint cc951767bdb4e2fcdcba2ed283dbe98c2fc9dbdf. Owner C7B three actual natural reads and one recommendation passed; CI H36 46397810164 and H39 46397809893 succeeded on 94f01651043d056698ac2daee39dfc343efb72b4. Live revocation, same-tool repeated usage, takeover and voice acceptance remain pending.

## D1: upstream vs installed capability

Source pinned to [upstream v1.3.1 README](https://github.com/vercel-labs/agent-desktop/blob/v1.3.1/README.md) and [system command reference](https://github.com/vercel-labs/agent-desktop/blob/v1.3.1/skills/agent-desktop/references/commands-system.md). The audit covers the documented command names by group (observation, element actions, input, apps/windows, notifications, clipboard, waits, sessions, sandboxes, system). Run only fixed version and --help commands and return validated version + source-owned advertised names, never raw output. Advertised does NOT mean operational, Windows-compatible, integrated or authorized. If help format cannot be recognized, report that explicitly; do not assume absence of commands. No CLI upgrade/install or operational commands in D1.

## D2A: first new integrated operation

agent_desktop_inventory is an explicitly scoped registry tool for natural typed Capri Chat, with no arguments, read-only, fixed list-apps then list-windows commands. Returns only validated counts (0–500 each) and constant result reason. Raw CLI rows can contain names, titles, paths and PID; these are processed transiently locally and discarded. No raw rows, screenshots, UI trees, clipboard, model upload or mutation. Counts represent CLI-reported GUI apps/windows, not all processes or installed programs; sequential snapshots may differ in time. No native compatibility assertion until tested. Existing worker, PC/Gesture exclusion, input lock, budget, audit and cancellation apply; an already dispatched read cannot be undone, cancelled result is discarded.

Separate optional receipt SATOU_CAPRI_LOCAL_TOOL_INVENTORY=h36-d2-v1, OFF by default. Existing C7B grant receipts remain valid if new field missing; no migration or inherited grant. Requires explicit selection + save in Assistant Tools > PC Control, restart, existing local auto mode/terms and independent Agent Desktop read-only opt-in. Live OFF/revoke prevents next dispatch and result delivery. Legacy manual registry, Groq and /plan catalogs do not expose this new operation. Capability overview includes its contract; it describes feature availability not approval. Recommendation never executes.

## Owner QA (pending)

```powershell
git fetch origin
git switch --track origin/feature/h36-d1-d2-agent-desktop-inventory
python -m unittest discover -s tests -p "test_h36_d1_d2_agent_desktop_inventory.py" -v
python -m unittest discover -s tests -p "test_h36_c7b_local_tool_routing.py" -v
python -m unittest discover -s tests -p "test_h36_c7a1_tool_capability_grounding.py" -v
python -m satou.control.agent_desktop_capabilities_h36d1
dotnet run --project apps/satou-planner-gui-smoke/Satou.PlannerGui.Smoke.csproj --configuration Release
dotnet build apps/satou-desktop/Satou.Desktop.csproj
.\Start-Capri-Full.cmd
```

Targets: 8 new Python tests, C7B 14, C7A.1 10, prior managed smoke 181; build PASS. New CI and native tests not yet verified at authoring. Audit prints version and advertised known commands only. If audit help is unrecognized, report sanitized reason; do not run arbitrary operations.

1. Verify prior natural system read still works before opting into inventory. Ask "Apa fungsi agent_desktop_inventory?" and "Tool apa yang cocok untuk menghitung aplikasi dan jendela?" (no execution).
2. Ask "Capri, hitung aplikasi dan jendela terbuka." before granting inventory: no execution.
3. Enable inventory checkbox in existing local permissions, accept/save once, restart. Keep PC Control OFF, Gesture stopped. Ask again: actual counts, natural answer, terminal [H36-C7B] local tool result=agent_desktop_inventory. Repeat after 2s, no new popup.
4. Open/close a harmless app (e.g. Calculator or Notepad), ask again, check plausible counts; actual numbers may vary. No titles or app names displayed.
5. Uncheck only inventory and save, without restart; confirm count request does not execute, prior system grant still works. Negative mixed requests must not route.
6. Native C7B revoke and C7E voice remain separate acceptance gates. No unrestricted action support.

Next D2B: local app names and selected window discovery with separately scoped disclosure permission, then D3 UI observation and E window management. Voice/TTS and follow-up selection remain planned; no merge until QA.
