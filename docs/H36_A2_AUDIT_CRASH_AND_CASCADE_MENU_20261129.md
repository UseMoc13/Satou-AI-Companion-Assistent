# H36-A.2 / H36-B0 — Agent Desktop audit crash fix and rectangular right-hold menu

Date: 2026-11-29. Working branch: `feature/h36-agent-desktop-capri-readonly-tools`.

## Owner bug reproduction

Owner Windows: `Settings().capri_agent_desktop_tools_enabled=True`, Agent Desktop 1.3.1 UIA granted, local H36 11/11. The Palette displayed Agent Desktop actions after H36-A.1, but selecting an action caused Python to exit:

```
ValueError: Tool tidak dikenal
  VoiceEngine._prepare_gui_tool
  MemoryStore.audit_tool(preview.tool, "proposed")
```

**Root cause:** the opt-in `SafeToolRegistry` knows five read-only tools but `MemoryStore.audit_tool` still allowlisted the original three tool IDs. This is **not** an ONNX, TTS, gesture, Groq or Agent Desktop installation failure.

## Fix and safety

1. Add exactly `agent_desktop_status` and `agent_desktop_notepad_summary` to the local audit allowlist. Unknown arbitrary names remain forbidden. Store only `tool/decision/timestamp`, not arguments, window titles, snapshots or private text.
2. Move GUI proposal audit **before** installing a pending preview, and fail closed with a bounded error if the audit cannot run; no unrecorded tool action and no fatal exception in the owner event loop.
3. On the GUI decision path, handle audit failure before execution and provide a distinct message if a post-execution audit fails. Never retry an uncertain Agent Desktop action.
4. Extend H36 tests using a real local SQLite `MemoryStore` to cover proposed/approved/completed for both new tools, and test rejection of an unknown tool plus graceful fail closed on an outdated audit allowlist.
5. No change to S16 privacy guard or cloud routing, and no new ability to click, type, save, screenshot, open arbitrary apps or invoke tools without approval.

## Rectangular category/submenu design

The owner's reference was a compact angular dark-red rectangular menu with hover submenus. We implemented `AvatarCascadeMenu` as a WinForms `ContextMenuStrip` with the existing six categories (Pose, Assistant Tools, Productivity, Chat & Voice, Character, Settings). Each submenu derives **its actions from `BuildRadialCategoryItems`** to preserve existing state/permission checks. Hover or click a category to reveal actions, click an action to invoke its existing UI callback; merely releasing the right mouse button executes nothing.

Interaction:

- Right-click **short** on Capri: existing Quick Input (unchanged).
- Right-click **hold** ~480 ms: rectangular category menu (new default); move cursor to a category, hover for submenu, then left-click the desired item. ESC, click away or `Tutup` closes.
- **Settings → Appearance → Menu Klik Kanan Tahan → Tipe menu**: `Menu Kotak / Kategori & Submenu` or `Menu Radial / Lingkaran`. Radial themes remain.
- For old `workspace/avatar/radial-menu-preferences.json` without the new `HoldMenuLayout`, migration defaults to `cascade` while preserving prior color theme, opacity and dimensions. Users can explicitly switch back to `radial`.
- Persona themes use a charcoal/red palette, Cyberpunk uses charcoal/cyan, Normal a slate/blue palette. No third-party copyrighted sprites or assets are used.
- Root popup positions to the side of the press point and flips/clamps near screen edges; the native submenu also handles keyboard/ESC and click-away.

**Tool boundary:** Assistant Tools submenu navigates to the existing Chat Tool Palette and its explicit one-shot Python approval; the rectangular menu is **never** PC command authorization.

## QA plan and limitations

- `python -m unittest discover -s tests -p "test_h36_agent_desktop_capri_tools.py" -v`
- Offline C16 G2–G5.1, H34B gate and desktop tool catalog regressions through GitHub Actions.
- `dotnet build apps/satou-desktop/Satou.Desktop.csproj`
- `dotnet run --project apps/satou-hold-menu-smoke/Satou.HoldMenu.Smoke.csproj --configuration Release` tests preference default, radial rollback, legacy JSON migration and invalid fallback without opening GUI.
- **Owner Windows real GUI acceptance remains pending.** Confirm right-hold menu positioning, submenu hover/click, short-click Quick Input, ESC, dynamic disabled items, Tool Palette preview/deny/approve and no crash. Do not merge/release until observed.
- Existing synthetic QA checkpoint branches remain immutable by convention. Do not clean or reset owner untracked workspace or `.env`.

## Automated QA evidence (2026-11-29)

- [H36 GitHub Actions #46281978726](https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46281978726): **3/3 jobs PASS**.
- Windows Python: H36-focused **13/13**, C16 G2 16/16, G3 16/16, G4 30/30, G5 31/31, G5.1 27/27, H34B approval 5/5, GUI catalog 3/3: **141/141**.
- Ubuntu Python: same **141/141**; all mock/local only.
- Windows .NET 10 desktop build **PASS**, non-GUI preference smoke **7/7 PASS**.
- This verifies compiled UI and offline logic, not visual layout, hover interaction or actual Agent Desktop CLI permission popup; keep user acceptance pending.
