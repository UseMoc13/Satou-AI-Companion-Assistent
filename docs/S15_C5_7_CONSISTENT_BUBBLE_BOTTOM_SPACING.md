# S15-C5.7 — Consistent lower text spacing for Capri speech bubbles

Base: `feature/s15-c5-6-bubble-compact-spacing-expand-tab`.

## Owner visual findings — 25 Nov 2026

Three Windows screenshots of the C5.6 layout show inconsistent empty space:
- Compact bubble without expand control: the last visible text line sits **too close** to the bottom of the speech body.
- Truncated compact bubble with expand tab: the last visible text line sits **much too far** above the bottom of the speech body.
- Expanded bubble: the last text line is again **too close** to the bottom edge.

These are **layout measurement** regressions, not model or voice problems. The owner explicitly requested deferring any model/provider work.

## Root cause

`CapriAnswerBubblePolicy.Measure` previously used a combined 12px vertical padding, while `CapriAnswerBox.OnPaint` always placed the first line 10px below the text area top. Only about 2px remained below the measured last line.

The truncated path additionally subtracted `ExpandRowHeight` (18px) from available text height and returned a bubble body with **maxHeight regardless of the actual fragment height**. But the expand tab already occupies its own external footer, so this reserved an unused internal row. This mismatch explains why bubbles with a truncated answer had a conspicuous blank bottom area.

## C5.7 changes

1. Introduce one shared inset contract in `CapriAnswerBubblePolicy`: `TextTopPadding=10`, `TextBottomPadding=8`, `VerticalPadding=18`. `CapriAnswerBox.OnPaint` uses the same top inset; bottom space now matches how text is measured. Applies to compact and expanded.
2. For truncated answers, the internal `ExpandRowHeight` is no longer subtracted. The tab stays attached in the external 18px footer. The visible paragraph fragment is chosen using the same content height limit as normal answers, and its exact measured height determines the final bubble body height (clamped to configured minimum/maximum), rather than always using maxHeight.
3. Preserve four directional tails, existing connected expand-tab geometry/click action, last-paragraph text, justified renderer, Chat Preferences, canonical full chat history, no-tool overlay, voice flow, avatar physics and screen collision policy. **Do not modify Groq, Ollama or model settings.**
4. Update C5.1/C5.6 smoke expectations that had hardcoded the former overly tall cropped bubble. New synthetic C5.7 assertions check that truncation sizes to rendered text and the 10/8px insets match compact/expanded modes.

## Windows verification required

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s15-c5-7-bubble-consistent-bottom-spacing
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

Visual cases: (1) reply that fits with **no** expand tab, (2) overflowing/truncated reply **with** expand tab, (3) clicked **expanded** state and collapse back, (4) bubble above, left, right, below Capri, (5) custom min/max height and font from Settings, (6) work-area corners/taskbar and hover or Quick Input present. Confirm no overlap/clipping, text does not touch borders, the 8px lower inset appears comparable in every mode, and the expand tab is attached and clickable.

Only GitHub source changes and deterministic source/test-contract review have been performed for this branch. **Windows .NET build/smoke and visual acceptance for C5.7 are pending; never mark them passed without owner results.** Untracked local files must remain untouched.
