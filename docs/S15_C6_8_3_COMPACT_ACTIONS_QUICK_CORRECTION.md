# S15 C6.8.3 — Compact voice actions / Quick Input correction / confirmed bubble

**Date:** 2026-11-26  
**Branch:** `feature/s15-c6-8-3-compact-actions-quick-correction`  
**Base:** S15 C6.8.2.  
**Status:** implemented/committed; Windows build, smoke and real GUI/microphone acceptance **not yet verified**.

## Owner's screenshot feedback

Four screenshots showed Night City action buttons too large, positioned far from the avatar, sometimes overlapping the avatar/dock or separated from the confirmation bubble. The user requested smaller text/buttons, better side/below-bubble placement, reuse of the existing **right-click Capri mini text input** for **Ketik Ulang**, and guaranteed **Capri bubble** answers after a confirmed voice request.

## Narrow implementation

- `CapriVoiceConfirmationPopup.cs`: four action panel is now **144 × 134 pixels** (previously 178 × 170), individual buttons **132 × 28 pixels** with smaller 7.75pt text. Keeps four buttons only: Bicara Lagi, Ketik Ulang, Benar, Batal, Night City clipped corners and rail/border styling. **Removed the embedded correction TextBox and resize-for-edit path.** Its Ketik Ulang action opens the existing composer via a callback; no secondary editor popup is created.
- `CapriQuickComposer.cs`: same right-click mini input window, styling and placement. Added temporary `BeginVoiceCorrection()` callback that routes Enter to owner-side `voice.confirm.action:edit` rather than ordinary `chat.submit`. Pre-fills the current transcript. On accepted local packet, it restores any previously unsent chat draft and hides; on invalid/unavailable owner it keeps the edit visible for retry. Escape closes correction without sending anything. Existing normal quick chat behavior is unchanged.
- `AvatarForm.cs`: `OpenCapriVoiceCorrection` initializes/reuses Capri's real `CapriQuickComposer` with a phase/nonce-checked callback; **never sends the correction as a new chat turn**. Corrected text must still be validated/echoed by the existing Python VoiceEngine, then the bubble updates and **Benar** enables. Voice review dismissal restores/hides temporary composer safely.
- **Confirmed replies to bubble:** on `voice.phase` transition **confirming → processing**, the UI sets the existing `guiMicBubblePending` safeguard. It prevents automatic full Chat opening and retains the original C6.6 bubble behavior. The accepted `voice.question` event then marks the question accepted; subsequent Capri answer partial/final events show via the existing passive `CapriAnswerBox`. Explicit user-opened Chat/All Chat still takes precedence.
- **Position:** 8px side gap instead of 12px, compact footprint. Bubble collision fallback now chooses positions **near Capri's visible avatar bounds**, checks for overlap with avatar/bubble/dock, prefers below bubble where possible, then uses above/opposite side when blocked; always clamps to monitor work area. Bubble geometry/tails and dock itself are unchanged.

No new STT/model, voice recorder, TTS, AI provider, cloud routing, or tool permissions. C6.7.4 safe manual Mic default, C6.7.5 Settings duplicate .env recovery, existing popup nonce authorization, personality-driven bubble dialogue, and C5.7 bubble/Chat/All Chat remain in place.

## Owner Windows testing

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s15-c6-8-3-compact-actions-quick-correction

python -m unittest discover -s tests -p "test_s15_c6_8_1_confirmation_style.py" -v
python -m unittest discover -s tests -p "test_s15_c6_8_voice_confirmation_popup.py" -v
python -m unittest discover -s tests -p "test_s15_c6_7_4_manual_safe_mode.py" -v
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

### Acceptance checklist

1. Four compact Night City vertical buttons appear beside Capri (same labels as C6.8.2), no other menu/preview/heading.
2. Move Capri to four monitor corners, taskbar/dock, another window, floating/standing; buttons do not cover the visible avatar, the speech bubble or dock when an alternative fits. If preferred side collides with bubble, try below bubble first; no massive horizontal displacement.
3. **Ketik Ulang** opens the **same one-line Capri Quick Input** as short right-click, prefilled with Whisper transcript; Enter submits the validated edit only; no normal chat turn, no tool call, no second text editor. If you have an unsent mini-chat draft, it reappears after correction.
4. After accepted edit, the confirmation text updates in the **original Capri bubble** and Benar is reenabled only on authoritative Python echo. F7/F8/F9/ESC remain functional.
5. **Benar** transitions to processing; actual Capri response shows as incremental/final bubble without forcing Chat/All Chat open. The review bubble does not overwrite final answer or chat history.
6. **Bicara Lagi** and **Batal** preserve old single-owner voice behavior; empty transcript cannot be confirmed.
7. Verify ordinary right-click composer, Chat/All Chat scroll/window position, theme toggles, avatar poses and Settings save still behave as before.

**Caveat:** The code was committed through GitHub. Native Windows .NET/Python test execution and screenshot QA have **not** been run in this environment. If the experimental visual behavior fails, safely return to the unchanged `feature/s15-c6-8-2-bubble-confirmation-actions-only` branch after checking local status; do not alter or delete personal .env/customizations.
