# S15 C6.8.2 — Bubble dialogue and four-action Night City panel

**Date:** 2026-11-26  
**Branch:** `feature/s15-c6-8-2-bubble-confirmation-actions-only`  
**Parent:** `feature/s15-c6-8-1-nightcity-confirmation-refinement`  
**Status:** implemented/committed, Windows .NET build, smoke, and live UI/voice acceptance **pending**.

## Owner clarification and screenshot

The C6.8.1 screenshot showed a large 'CAPRI / VOICE CHECK' window containing a transcript, instruction text, and four buttons. That is **not the requested interaction**. Capri must ask its natural, personality-influenced confirmation **using its existing answer bubble**. The separate near-avatar popup must show **only four vertical actions** at rest: **Bicara Lagi**, **Ketik Ulang**, **Benar**, **Batal**. No heading, menu, transcript preview, status area, or other explanatory text in the action panel.

## What changed

- **Capri bubble:** `AvatarForm.ShowCapriReviewBubble()` renders the existing `voice.confirm.prompt` message through the accepted `CapriAnswerBox`. `ApplyVoiceReview()` expands the existing bubble to show the question and transcript during review, keeping it non-final (no auto-hide) until the voice phase leaves confirming. On completion/cancel/retry, `FinishVoiceReview()` resets expansion and hides the review. This does not add review content to persisted answer history, `capriLastAnswer`, Chat, or All Chat.
- **Natural text:** `review_display_text` keeps Capri's question and recognized utterance in **one paragraph**. The C5.7 answer bubble normally projects only its last paragraph; otherwise it could show only the quoted transcript and omit the question.
- **Four buttons only:** `CapriVoiceConfirmationPopup` normal state is a compact 178×170 Night City dock-like action panel with custom clipped-corner buttons, glow/rail-colored borders, no title and no review text. Actions remain routed through the same nonce-bound Python event queue:
  - **Bicara Lagi** → original F9 retry
  - **Ketik Ulang** → temporary textbox only while editing; the action becomes **Simpan Teks**, submits to Python for validation; corrected words are shown in Capri's bubble; Benar stays disabled until the validated echo arrives
  - **Benar** → original F8 confirmation (never tool authorization; disabled for empty transcript)
  - **Batal** → original ESC cancel
- **Position:** prefers left/right of the visible sprite; **if the preferred side hits the bubble, moves below the bubble first**, as requested. If the dock blocks below, tries above; another side is a final fallback. Clamps to monitor work area. Takes the existing bubble bounds and dock bounds without repositioning either.
- **Lifecycle:** popup and bubble are dismissed when leaving `confirming`; old history answers do not replace an active review. F7/F8/F9/ESC terminal fallback remains available. Managed Capri popup still does not speak the long terminal confirmation script.

## Protected baseline

No new bubble renderer, no avatar pack/sprite edits, no changes to accepted C5.7 bubble placement/tails for normal answers, Chat/All Chat, avatar physics, Settings, manual Mic default/experimental Mic auto-stop, Whisper/Supertonic, current model routing, privacy policies or tool permissions. This is a visual routing/layout refinement only.

## Windows validation

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s15-c6-8-2-bubble-confirmation-actions-only

python -m unittest discover -s tests -p "test_s15_c6_8_1_confirmation_style.py" -v
python -m unittest discover -s tests -p "test_s15_c6_8_voice_confirmation_popup.py" -v
python -m unittest discover -s tests -p "test_s15_c6_7_4_manual_safe_mode.py" -v
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

Accept only after owner confirms visually:
1. On unclear speech, Capri asks in its **speech bubble** (same look and tail as normal answer), not inside the action panel.
2. Panel contains *exactly* four vertically stacked labels, no heading/preview/instructions. Dock styling and small footprint align with screenshot of Capri dock.
3. Bubble remains visible until choice; if text is long, existing bubble expand styling is used; no transcript silently approved without being viewable.
4. Action panel stays beside avatar when space permits, falls below bubble on collision, avoids dock when possible, and remains within work area on left/right edges.
5. Retry, edit (temporary input), verified save then Benar, and Batal work; F7/F8/F9/ESC fallback still works.
6. After confirm/cancel, bubble review disappears; old answer history is unchanged; subsequent Capri reply displays normally; no flicker or Chat/All Chat jump.
7. Try theme changes, moving avatar/windows, dock at bottom and side, no transcript, truncated/noisy STT, and permission fail-closed.

**Rollback:** the previous C6.8.1 branch stays intact. Confirm local Git status and preserve untracked files, private `.env`, user JSON and avatar assets. No force reset or cleanup.

**Verification caveat:** branch changes are committed through GitHub; native Windows compilation and live visual/audio QA have not been run in this environment.
