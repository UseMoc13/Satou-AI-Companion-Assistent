# S15-C6.1 — Overlay lifecycle, Quick Input draft preservation, and active-panel arbitration

**Based on accepted owner checkpoint:** `feature/s15-c5-7-bubble-consistent-bottom-spacing`. Implementation branch: `feature/s15-c6-1-overlay-lifecycle-draft-stability`.

## Aim and limits

The owner accepted the C5.7 Capri speech bubble on 26 November 2026 and authorized starting S15-C6.1. **Freeze C5.7's design and geometry**: 10px top/8px bottom text padding; 18px connected footer; 26×24px expand tab; latest justified paragraph; four-direction tail; local bubble-only expand/collapse. This iteration changes presentation lifecycle and tests, **not** visual shape, voice or tools.

Source baseline/recovery: [`S15_C5_7_ACCEPTED_BASELINE_RECOVERY.md`](S15_C5_7_ACCEPTED_BASELINE_RECOVERY.md).

## Problems detected by source review

1. **Competing windows:** Quick Input was allowed to remain open when All Chat, the main ChatPanel or Settings took focus; passive answer/hover overlays could still appear while settings or radial menus were open.
2. **Unsent draft loss:** `ApplyDockPreferences` disposed/recreated the Quick Input on a Night City dock-theme change; this silently discarded a previously typed (even hidden) unsent draft.
3. **Character boundary:** Capri-specific cached answer and the draft could survive a managed Satou/Capri identity transition. These presentation-only fields must not be reused as another character's context.
4. **Cross-monitor handoff:** Answer and hover geometry needed an explicit regression covering a monitor with negative desktop-origin coordinates, while preserving C5.7's geometry algorithm.

These are source-derived integration risks. **Do not assert they were reproduced live on the owner's machine** without actual Windows QA.

## Implemented changes

- New **pure, no-network `CapriUiOverlayPolicy`** arbitrates passive answer and Quick Input against invisible/non-Capri avatar, drag, teleport, dock transit, full ChatPanel, Settings, radial/category and emote menus. Active user windows win; no duplicate chat state or tool permission route.
- `AvatarForm` applies the policy consistently during answer delivery, avatar-follow ticks, remembered-answer restoration, and Quick Input open/tick. A suppressed incoming answer still updates the local **latest-answer presentation cache**, allowing an ordinary later hover to restore it without altering full ChatPanel history.
- Opening All Chat, ChatPanel (including dock chat), or Settings hides Quick Input immediately **without clearing its draft**. It also dismisses passive answer/hover overlays so they do not obscure controls. Quick Input remains closed while those active panels are visible, but can be opened again when it is appropriate.
- `CapriQuickComposer.DraftText` and `RestoreDraft` let the current in-memory unsent text survive theme recreation. `AvatarForm.capriComposerDraft` holds it **transiently in RAM only**, and restores it on the next Quick Input opening. No preference JSON, console output, cloud transmission, new request ID or permission is involved. Submitted text continues through the existing `ChatPanel.TrySubmitQuick` and its authoritative transport/tool gates.
- After a managed character switch, old Capri overlays, cached answer and staged Quick Input draft are cleared to avoid stale cross-character text.
- New focused smoke policy assertions verify priority of active windows and suppressed scenes. An additional geometry smoke check validates hover/answer placement on a **negative-X secondary monitor**. C5.7 bubble-policy/shape/geometry source code is unchanged.

## Files changed

- `apps/satou-desktop/CapriUiOverlayPolicy.cs` (new)
- `apps/satou-desktop/AvatarForm.cs`
- `apps/satou-desktop/CapriQuickComposer.cs`
- `apps/satou-desktop-smoke/Program.cs`
- `apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj`
- This documentation and roadmap/status references.

## Windows verification, acceptance not yet established

Before checking out, review `git status --short --branch` and **preserve all local untracked files**. The owner previously had untracked files including `.env.backup`, local benchmarks and scripts. Do not run `git clean` or a force-reset. Back up `workspace/avatar` visual JSON files using the C5.7 recovery runbook (never commit secrets).

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s15-c6-1-overlay-lifecycle-draft-stability
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

**Manual acceptance matrix**

1. **C5.7 regression:** normal compact reply, long truncated reply with attached expand, expanded/collapsed; confirm text/justification/8px bottom gap and all four tail orientations unchanged.
2. **Active panel:** while receiving text/voice, open Settings → Chat. Confirm bubble/toolbar dismiss without overlaying settings; change font/opacity, apply, close Settings and hover Capri to restore last reply. Also open All Chat and verify complete transcript survives.
3. **Quick Input + main Chat:** type a draft into Quick Input. Open All Chat, ChatPanel, or Settings: Quick Input should hide with the draft intact, without submitting it. Close active panel, reopen Quick Input; typed text should still be there.
4. **Theme flip:** with unsent Quick Input text, change Dock theme Capricorn ↔ Cyberchip via Settings. The next Quick Input should use the new theme **and recover its draft**. No duplicate sending. A successful Enter submit should clear that draft as before.
5. **Scene menus and motion:** drag, teleport, recall, radial, category/emote menu; overlays should not obscure active controls. Returning to a stable visible Capri allows normal interaction again.
6. **Desktop coordinates:** test taskbar and second monitor, including monitor to the **left** of primary (negative virtual X), and screen scaling 100% / 150% if available; ensure no offscreen bubble or unexpected hover window.
7. **Managed character switch:** when supported by the running visual session, Satou must not display a stale Capri reply or carry a Capri Quick Input draft. Confirm no tool/voice permissions changed.
8. **Failure handling:** if build/smoke or a manual case fails, keep C5.7 branch untouched; report exact failure and screenshot, then fix C6.1 rather than revisiting accepted visual padding.

**Validation recorded at commit time:** GitHub diff/source inspection only. This environment cannot execute Windows `net10.0-windows` WinForms or real GUI/voice. The most recent *owner-supplied numeric* smoke result remains **C5.5: 586 checks / 0 failures**; C5.7 was owner-accepted visually. **C6.1 is not owner-validated.**

## Next work

- Once C6.1 passes Windows acceptance, proceed to **S15-C6.2**: a real Mic hover action using an explicitly authenticated/authorized Python voice bridge, including F9-equivalent state changes and cancellation. The icon currently shows an F9 hint only. Do **not** synthesize keyboard presses, start a second recorder or weaken tool permission boundaries.
- S15-C6.3: typed slash/tool orchestration UI and full-history continuity, again through existing trusted ChatPanel/IPC.
- Cloud Companion routing changes are intentionally deferred by the owner. Do not modify Ollama/Groq/provider defaults in S15 UI work.
