# S15-C5.4 — Capri speech-tail direction, local expand and latest-paragraph bubble

Base: `feature/s15-c5-3-bubble-build-smoke-fix`. Source changes only; **Windows QA is pending**.

## Owner correction (25 November 2026)

The bubble tail must **follow Capri's position**. A left/right fallback must not retain a downward tail:
- Above Capri → tail down (toward Capri)
- Below Capri → tail up
- Left of Capri → tail right
- Right of Capri → tail left

The old interpretation that both lateral bubbles should have a bottom tail was explicitly rejected.

## Implementation

- `CapriChatPlacement.AnswerWithTail` returns a placement-selected `AnswerLayout(Point, CapriBubbleTail)`. Existing Point-only `Answer` methods remain compatible. The side cases explicitly return **Right** for a left bubble and **Left** for a right bubble. The active bubble follows this selected direction, not a secondary bounding-box guess.
- `CapriAnswerBox` paints all four directional tails, including lateral tails. Tail tip on lateral placements is computed against the visible body area and never enters the separate footer.
- The compact expand control is now **outside, below the bubble body**, in a small footer area beside the tail. Clicking expands/collapses **the bubble itself**; it no longer opens the legacy full ChatPanel. The separate hover **All Chat** button still opens history.
- `CapriAnswerBubblePolicy.LatestParagraph` projects only the last nonempty paragraph of streamed/final output, normalizing CRLF. The canonical full response remains in the existing ChatPanel history. Compact streaming still emphasizes the newest text in the active paragraph.
- Expanded mode measures within capped bounds (up to 660×480 for the bubble body, additionally constrained by the current monitor work area). It automatically repositions on expand/collapse and continues to follow Capri without altering avatar physics. UI remains non-activating; no new permissions, memory, model, voice or network access.
- `ChatPanel.PublishCapriAnswer` now mirrors `VisibleAnswer` presentation rules so Settings → Chat → `Tampilan jawaban` affects the bubble. Presentation completion for voice waits until playback is finished; the final-only timeout is not started in the middle of speech. Settings changes can republish the latest turn. Text/timing rules remain in canonical ChatPanel.
- `CapriAnswerBox.ApplyAppearance` continues to consume font, opacity, compact dimensions and gap/side changes. Existing preferences JSON schema is unchanged.

## Windows acceptance checks

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s15-c5-4-bubble-tail-expand-latest-paragraph
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

Check side bubble orientation near top and both monitor corners, tail alignment on idle/perch/laydown, toolbar/composer collision, large paragraph stream, button outside the filled body, toggle to expanded and back, active newest paragraph and full history retained in All Chat. Confirm live changes to font/opacity/position/dimensions, and all reveal modes (immediate, instant, sync, after, typewriter), with and without voice playback, before treating C5.4 as accepted.

Smoke source assertions cover four directional placements, new paragraph extraction, expanded bounds and footer sizing. No Windows .NET compiler or live WinForms renderer was available in this execution environment; passing static source inspection is **not** equivalent to build/smoke/UI acceptance.
