# S15 C6.11 — Capri hover/dock z-order and confirmation action placement

**Branch:** `feature/s15-c6-11-hover-dock-zorder-voice-actions`
**Parent:** `feature/s15-c6-10-capri-spoken-review-bubble`
**Status:** remote code + smoke fixture committed; actual Windows compilation and visual acceptance pending.

## Owner evidence and defect

Owner screenshot (2026-11-26) shows Capri's compact four-button Night City voice confirmation partly behind the dock at the lower-left. Owner also observed that hovering Capri causes the sprite to go behind dock for several frames before restoring itself. No issue was reported with the already accepted bubble text, four labels, Quick Input correction, or Supertonic spoken confirmation.

The earlier C6.9 correction used `HWND_TOPMOST / SWP_NOACTIVATE` to reassert **avatar** z-order every 330 ms. It did not assert the complete hierarchy of the bubble, review buttons, and hover toolbar. Showing `CapriHoverBar` with the **dock as owner** could temporarily reorder the topmost dock above Capri. Separately, `CapriVoiceConfirmationPlacement.Choose()` could return the original side candidate even when it overlapped the dock, because all primary bubble-relative candidates were unavailable.

## Narrow correction

1. **Z-order:** `AvatarForm.EnsureTopmost` maintains Capri's nonactivating native z-order and, when relevant, restores the topmost HWND order of the **existing answer bubble, four-button confirmation popup, and hover toolbar** after the avatar. Does not activate Capri or change window positions or sizes. Hidden/closed overlays are skipped.
2. **Hover ownership:** show the hover toolbar as owned by **AvatarForm**, not the dock, so creating it does not raise a dock-owned topmost hierarchy. Immediately force one nonactivating z-order correction after hover toolbar appears, rather than waiting for the animation timer's 330 ms interval.
3. **First popup appearance:** after showing the pending confirmation actions, immediately correct Capri's overlay stack so buttons appear above dock from the first visible frame. Existing bubble and confirmation nonce lifecycle are unchanged.
4. **Placement:** `CapriVoiceConfirmationPlacement.Choose` now searches bounded nearby safe candidates (avatar flanks, above/below bubble, above/below dock) if the preferred slot is blocked. It avoids intersections with avatar, bubble, and dock when a fully clear slot fits inside the working area, then uses the on-screen fallback if nothing fits.
5. **Regression:** desktop smoke adds a geometry fixture with an avatar, bubble and taskbar-level bottom dock, requiring an action panel slot with no intersection.

## Protected features

Do not alter C6.8.3 visually accepted Night City four-button labels **Bicara Lagi / Ketik Ulang / Benar / Batal**, button dimensions, Capri bubble, right-click Quick Input correction, voice nonce permissions, C6.10 spoken confirmation, model selection, cloud settings, STT/TTS backend, manual Mic default and experimental auto-stop, avatar physics/sprites or C6.9 always-on-top semantics. No private local data was modified.

## Owner Windows QA

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s15-c6-11-hover-dock-zorder-voice-actions
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python -m unittest discover -s tests -p "test_s15_c6_10_capri_spoken_review.py" -v
python main.py --voice --avatar --character capri
```

Inspect the following *in order*:

- Hold cursor outside Capri, then move onto Capri repeatedly while dock is below the sprite. There should be **no brief behind-dock flicker** at hover toolbar appearance.
- Open the uncertain-transcript review bubble and four-button panel near bottom taskbar/dock. None of the four buttons should be visually buried under the dock; all remain clickable.
- Test avatar at left/right edges, seated on taskbar or dock, floating, and over a non-fullscreen window. Confirm the four buttons avoid body/bubble/dock where a free slot exists.
- Open Settings and Chat; Capri should stay in front of dock without stealing keyboard focus or disabling dock controls.
- Click Bicara Lagi, Ketik Ulang (existing mini composer), Benar and Batal. Check phase transitions, local Supertonic review voice and resulting Capri bubble.
- Switch to Satou and make sure the original minimal dark mode and Settings interaction remain unchanged.

**Do not treat committed code or geometry tests as Windows acceptance.** Check full build and smoke results. If regressions occur, preserve all untracked owner files, check git status, and return to the unchanged C6.10 branch; never run destructive reset/clean.
