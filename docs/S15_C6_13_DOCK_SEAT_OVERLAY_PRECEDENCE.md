# S15 C6.13 — Capri seated in front of dock; confirmation menu may overlap dock

**Date:** 2026-11-26  
**Branch:** `feature/s15-c6-13-dock-seat-overlay-precedence`  
**Parent:** `feature/s15-c6-12-capri-confirmation-audio-cache`  
**Status:** implemented and committed; native Windows build, smoke and visual acceptance pending.

## Owner evidence and requested behavior

The owner supplied two Windows screenshots showing that the voice-confirmation four-button popup is unnecessarily pushed **above** Capri's answer bubble when near the bottom dock. They explicitly prefer the panel to be able to **overlap the dock** if needed. Additionally, when Capri is seated and intersects the dock, dock chrome appears above Capri while idle; hovering temporarily brings Capri back in front, then returns dock to the front when hover ends. The owner says the latest spoken confirmation audio is working, and previously measured real Supertonic cache MISS 14.75s vs HIT 3.42s (9/9 cache tests plus 6/6 voice regression passed).

## Root cause

- `CapriVoiceConfirmationPlacement.Choose` treated the dock rectangle as a hard exclusion; the earlier C6.11 search made the menu jump farther away instead of permitting the user's chosen overlap.
- The C6.9/C6.11 HWND repair raised the avatar and transient hover overlays to the topmost band, but did not **explicitly move the topmost dock behind Capri** when they physically intersected. The hover toolbar Show/Hide changed sibling window stacking and could temporarily mask the underlying seated-dock ordering problem.

## Changes

- `CompanionScenePolicy.CapriSeatAboveDock` is a pure geometry/character predicate. It is true only for **visible seated Capri overlapping its own dock**. No other application windows are inspected or reordered.
- `AvatarForm.EnsureTopmost` preserves the existing `SetWindowPos(HWND_TOPMOST, SWP_NOACTIVATE)` for Capri, and additionally calls `SetWindowPos(dock.Handle, avatar.Handle, ...SWP_NOACTIVATE)` only when the **owned dock is already TopMost**, is visible, the Capri sprite is visible/seated and their visible rectangles overlap. This moves the dock just **behind Capri**, without changing the dock's persisted `TopMost` preference, its bounds, size or input focus. Existing bubble/voice-review/hover overlay ordering then stays above the avatar and dock. No role or keyboard permissions change.
- CapriHoverBar visibility transitions (Show **and** Hide) trigger immediate non-activating foreground repair, instead of relying on periodic 330ms checks or hovering to keep Capri above dock.
- `CapriVoiceConfirmationPlacement.Choose` ignores dock collisions for the **active four-button review panel** only, while still avoiding the avatar's visible body and existing speech bubble, and clamping controls to the working area. The `dock` parameter is preserved for all existing call sites; other surfaces' collision handling is unchanged.
- Desktop smoke updates the C6.11 tests that previously required dock-avoidance: it now asserts that a popup may overlap the dock and that dock presence does **not change the panel position** for the same avatar and bubble. Added seated Capri overlap predicate regression cases.

## Protected baseline

C6.12 audio WAV cache, 29 Capri default spoken templates, C6.10 Supertonic speech, bubble answer history, chat/All Chat, F7/F8/F9/ESC, four compact buttons, Quick Input correction, manual Mic default, avatar physics, Settings, dock themes/preferences, current Gemma model, S16 privacy/provider readiness and user-local data are unchanged. This change should not be used as acceptance for unrelated S16 routing migration.

## Windows validation

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s15-c6-13-dock-seat-overlay-precedence

dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python -m unittest discover -s tests -p "test_s15_c6_12_confirmation_audio_cache.py" -v
python -m unittest discover -s tests -p "test_s15_c6_10_capri_spoken_review.py" -v
python main.py --voice --avatar --character capri
```

1. Seat Capri directly on the dock, with Capri's body visibly overlapping its top chrome. Leave the mouse away for several seconds: **dock must remain behind Capri throughout**, with no hovering required.
2. Hover into/out of Capri repeatedly, including when its three-button Chat/All/Mic toolbar appears and disappears. There should be no momentary dock-in-front frame or return to wrong ordering after hover ends.
3. Open a voice-confirmation bubble while Capri is near the dock. The four-button panel may be **in front of dock**, close to the avatar, with no special effort to avoid dock. All four controls must be clickable, without moving onto the bubble or blocking Capri's sprite where a free slot exists.
4. Move dock, click its own buttons, open Settings and interact with forms. Dock controls and keyboard focus remain usable despite Capri's higher visual position.
5. Test non-overlapping seats, floating, taskbar, window seats, and Satou: no unnecessary reordering or UI changes.
6. Recheck confirmed voice answer in bubble, cached spoken review, Quick Input and four confirmation buttons.

**Important:** no Windows .NET runtime / physical visual QA was run from the GitHub editing environment. Commit and smoke additions are not proof of resolution. Do not delete, stage or clean the user's untracked backup files, local .env, benchmarks or audio manifests; preserve all private files when switching branches. If the fix regresses, return to unchanged C6.12 after checking local Git status.
