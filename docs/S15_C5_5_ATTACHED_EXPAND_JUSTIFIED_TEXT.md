# S15-C5.5 — Connected Expand Tab and Justified Capri Reply Text

Base: `feature/s15-c5-4-bubble-tail-expand-latest-paragraph`.

## Owner Windows feedback — 25 Nov 2026

- C5.4 passed `dotnet build apps/satou-desktop/Satou.Desktop.csproj` on Windows 11 with one pre-existing CS0649 warning (`SettingsForm.receiveFacts`).
- Desktop smoke passed **583 checks, 0 failures**.
- Capri voice/avatar launched, STT/Whisper and Supertonic were ready, and reply audio/chunks worked. Logs still showed legacy local `gemma3:4b` chat; H39 Groq routing remains a **separate incomplete production-integration milestone** and is intentionally not enabled by UI work.
- Screenshot feedback: the expand icon appears as a detached square below the bubble, and reply lines are left-aligned rather than justified. The expanded box can become too tall/narrow.
- Local `git status --short --branch` included many **untracked owner files**, including `.env.backup`. Never stage, delete, rename, or overwrite them.

## Changes in C5.5

1. **Connected corner tab:** `CapriAnswerBubblePolicy.ConnectedExpandTab` returns a 36px-wide tab that overlaps the bubble body by 7px and stays inside the form's region. `CapriAnswerBox` paints and hit-tests this attached shape; its button sits centered on the tab. Unlike C5.4, there is no disconnected transparent gap. It still expands/collapses the **bubble itself**, not the legacy ChatPanel. Hover **All Chat** continues to open the full canonical answer.
2. **Justified replies:** new `CapriJustifiedTextLayout` provides deterministic width-based word wrapping and draws nonfinal lines with distributed interword spacing, with the final line of each paragraph left-aligned. It respects explicit breaks, clips text to the bubble content bounds, and splits exceptionally long unspaced tokens at Unicode text-element boundaries. Both measuring and painting use the same layout rather than mixing GDI WordBreak measurement with a separate renderer.
3. **Wide expanded reading:** expanded `CapriAnswerBubblePolicy.Measure` now accepts a wider minimum and prefers at least 320px (or compact max +80px) when working-area width allows. Compact preferences retain their existing 140–220px min-width guard. The upper bounds, monitor-aware placement, four directional tails, footer reservation and latest-paragraph projection from C5.4 are preserved.
4. **Settings/help:** Capri Settings → Chat copy explains attached expand and justified latest-paragraph bubble. Existing settings for opacity, font, min/max sizes, gap, primary side, auto-hide and answer timing remain wired through C5.4 without modifying preference file schema or Satou's separate theme.
5. **Regressions:** new smoke assertions verify the tab/body overlap and side-tail inset, multiword justification vs left-aligned last lines, explicit line breaks, long tokens, height calculation, and expanded-width cap. `Satou.Desktop.Smoke.csproj` includes the new pure layout helper.

## Acceptance — Windows owner required

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s15-c5-5-attached-expand-justified-replies
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

Visual matrix: short/long Indonesian responses, mixed line breaks and punctuation, partial streams; expanded bubble becomes clearly wider, not a skinny vertical column; expand tab visibly touches bottom-right edge and is clickable; tail points toward Capri from above, below, left and right; no overlap with hover, Quick Input, taskbar, and monitor edges; return to compact keeps the newest paragraph; settings update existing bubble without deleting canonical full history.

**Status:** GitHub commits and source review only. Windows native build, smoke and actual visual results for C5.5 have **not** been verified. Do not claim acceptance until owner supplies results.
