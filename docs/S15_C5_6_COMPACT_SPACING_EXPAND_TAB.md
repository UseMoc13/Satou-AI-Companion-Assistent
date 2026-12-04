# S15-C5.6 — Tighter Reply Spacing and Compact Attached Expand Tab

Base: `feature/s15-c5-5-attached-expand-justified-replies`.

## Owner Windows acceptance and reported issue (25 November 2026)

- The owner confirmed `dotnet build apps/satou-desktop/Satou.Desktop.csproj` **succeeded** on C5.5 (one pre-existing `CS0649 SettingsForm.receiveFacts` warning).
- `dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj`: **586 checks passed, 0 failures**.
- `python main.py --voice --avatar --character capri` reached F9 readiness, produced responses and successfully played Supertonic voice chunks.
- Screenshot feedback: compact bubble leaves excessive empty space between the last visible text line and the bottom edge; the attached expand tab is still too large.
- User explicitly deferred all LLM/model/provider changes. Do not modify H39, Ollama, Groq, .env or any model settings in C5.6.

## Changes

1. In `CapriAnswerBubblePolicy`, compact vertical content padding is reduced from **24px to 12px**. This makes the measured bubble height fit short two-/three-line replies without changing the owner-configured minimum/maximum size range, text truncation, or the 14px speech-tail length.
2. Footer reservation decreases from **28px to 18px**; connected tab from **36px wide / 35px high** to **26px wide / 24px high** (including a 6px overlap with the speech body). `CapriAnswerBox` reduces the real arrow button from 24×21px to **16×15px**, with an 8pt font. Click action stays bubble-only expand/collapse.
3. Fix a visual edge case: with a **downward-pointing speech tail**, the side of the painted bubble ends 14px above the tail tip. C5.5 had attached the tab to the tail-tip rectangle, causing a visible 7–10px gap from the body. `ConnectedExpandTab` now accepts an optional bottom-tail inset and anchors the corner tab to the painted body edge. `ExpandTabBounds` supplies the inset only for `Down` orientation.
4. Preserve 4-direction tail placement, justified text, active last paragraph, All Chat history, voice timing, settings persistence, UI authorization, shadow, motion and scene physics. No worktree cleanup or private file changes.

## Testing

Smoke tests updated: the legacy footer-height assertion now reflects the new compact footer. Added a deterministic contract verifying two-/three-line intrinsic heights (58/74px), exact 26×24px tab dimensions, body overlap, and proper downward-tail anchoring with no monitor overrun. Previous C5.4/C5.5 geometry assertions remain applicable.

The edits were committed and source-reviewed remotely. **No .NET Windows build, smoke run or live UI inspection has been performed for C5.6**. Native validation is required before acceptance.

From Windows repository root:

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s15-c5-6-bubble-compact-spacing-expand-tab
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

Visual acceptance: normal short text, long truncated paragraph, expanded/collapsed, tail down/up/left/right, seated near taskbar, 100%/150% DPI and screen corners. Confirm no text clipping/overlap, button click area remains usable, auto-hide and existing chat settings still apply, and the tab is visibly flush with the panel at all four tail orientations. Owner untracked files remain untouched.
