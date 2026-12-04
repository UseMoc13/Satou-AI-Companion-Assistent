# H39-NE1F10 — Mic Confirmation Popup Priority Over Guided Choices

Date: 2026-11-29 (Asia/Jakarta)
Base: feature/h39-ne1f9-choice-popup-controls
Branch: feature/h39-ne1f10-mic-review-popup-priority
Status: **GitHub Actions 3/3 PASS** (Windows/Ubuntu Python + Windows .NET 10); actual owner Windows visual/audio acceptance PENDING.

## Verified CI evidence

- Main NE1F10 run: https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46241119245
- Legacy social regression run: https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46241119225
- Both workflows PASS after adjusting the legacy NE1F8 assertion for the deliberate new Mic-priority readiness guard.
- Executable + test source CI head: e3116408b20c626730186d7dd6c4844067546acb. Later documentation-only commits do not change tested executable code.
- These synthetic tests verify code contracts and .NET build; they do not constitute proof that exact Windows HWND placement, screenshots, actual F9 Whisper or TTS audio behave correctly until owner testing.

## Owner-reported bug

Screenshot showed an uncertain Whisper transcription asking for review ("Bicara Lagi", "Ketik Ulang", "Benar", "Batal"), while the Guided choice popup (Ya, lanjut / Tidak, cukup / Tutup) was **still visible and overlapping it**. An example distorted transcript was "Чупликанья." while the intended choice was "cuplikan". This is a UI focus/z-order regression, not evidence that the LLM routes or the privacy boundary failed.

Root cause: AvatarForm tracked the voice phase and merely disabled Guided choice buttons outside idle. The popup remained visible while the Mic transcript-review overlay used the same avatar-relative placement. ReassertCapriOverlay() also raised the Guided window AFTER the confirmation popup in the Win32 topmost band.

## H39-NE1F10 implementation

**Only Windows UI overlay behavior changed; the authoritative Python VoiceEngine Guided state, F9 transcript approval and Groq/Qwen routing are retained.**

- CapriGuidedChoicesPopup: new transient suspendedForMicReview state. SuspendForMicReview(true) hides the guided/suggestion window **without clearing PendingId, stopping its 240-second timer or sending a chat command**. While suspended, Present() and PresentSuggestions() may accept a newly authoritative stage but DO NOT show or raise their HWND. ClickChoice cannot dispatch while suspended. SuspendForMicReview(false) restores the popup only if it is not disposed and a pending ID still exists; user-initiated Tutup/Dismiss and owner "off" clear the ID and cannot be resurrected.
- AvatarForm: latches capriMicChoiceSuspended from **recording** through **processing/confirming/speaking** until **idle**, so changing to a temporary processing phase never flashes an old popup over Whisper review. It immediately suspends Guided UI on voice.confirm.prompt, BEFORE showing the review bubble and buttons, even if review events arrive out of phase. Incoming voice.guided.options packets while reviewing update the hidden stage but cannot show it. Suggestion popups are likewise suppressed during Mic review. The overlay z-order now raises the original Mic transcript-confirmation popup LAST, above Guided, answer bubble and hoverbar.
- Original uncertain-Mic popup remains the same 4 buttons and keeps its existing F7/F8/F9/ESC flow. Choosing Benar continues through existing validated owner routing; an unrelated or misrecognized voice phrase clears the old Guided session as previously. This milestone DOES NOT auto-map unknown Cyrillic Whisper output to "cuplikan".
- We do not create new tool permissions, provider prompts, background processing or network requests. Chat/F9 Guided choices and owner RAM-only timeout still work. UI-only dismissal remains UI-only.

## Windows acceptance

1. Close Capri, fetch and checkout branch feature/h39-ne1f10-mic-review-popup-priority, start Start-Capri-Full.cmd with Settings > Voice > Typed Chat Speech=guided and explanation buttons=true.
2. Ask for a detailed PostgreSQL optimization reply and choose Cuplikan. At the "Ya, lanjut / Tidak, cukup / Tutup" stage, use F9 and intentionally speak too softly or unclearly to trigger the existing transcript review.
3. As soon as recording starts, Guided buttons should hide. During "Bicara Lagi / Ketik Ulang / Benar / Batal" confirmation, ONLY the original confirmation popup should remain visible, never overlapping Guided buttons.
4. Click "Bicara Lagi", retry recording; old choices should remain hidden until the voice phase returns to idle. If the owner session still has a valid choice, its latest stage reappears; if the voice turn consumed/cancelled it, no old popup should reappear.
5. Test "Ketik Ulang" and manually correct the transcript to "iya" or "tidak", then confirm. Verify the Guided answer resolves once and the new/off stage respects the voice cycle. Do not auto-approve a wrong transcript.
6. Test clicking "Tutup" before starting F9. The user-hidden choice should NOT reappear after returning to idle; typing or speaking a choice remains valid only if the owner hasn't canceled/timed out the session.
7. Verify a normal manual Chat response without Mic can still show the Guided options; option buttons and suggestion buttons remain usable when no transcript review is active.
8. Check dock/taskbar topmost ordering, avatar movement, mic review correction composer placement and edge-monitor DPI. UI screenshots/audio are required for final owner acceptance.

## QA

- New synthetic tests: tests/test_h39ne1f10_mic_review_popup_priority.py. Assert suspension cannot submit commands or consume owner session, hidden Present paths, phase latch, review priority in topmost ordering, review popup unchanged, privacy unchanged and Guided choices still work.
- CI workflow: .github/workflows/h39-capri-mic-review-popup-priority.yml. Runs new tests, NE1F9/8/7/6/5 and privacy/audio regressions on Ubuntu and Windows Python 3.12, Windows .NET 10 desktop build.
- Commands:

    python -m unittest discover -s tests -p "test_h39ne1f10*.py" -v
    python -m unittest discover -s tests -p "test_h39ne1f9*.py" -q
    dotnet build apps/satou-desktop/Satou.Desktop.csproj --nologo

## Separate issues observed in logs

- Whisper sometimes transcribes "cuplikan" as Cyrillic ("Чупликанья"). Its low-confidence confirmation and F7 correction are the right safe fallback. STT language/vocabulary/phrase robustness can be audited separately; do not silently guess or auto-confirm a doubtful word.
- The sampled Qwen PostgreSQL explanation contained questionable or nonexistent settings (e.g. "min_maintained_stats"), so users should NOT run unverified ALTER SYSTEM/VACUUM or SQL in production. This UI milestone does not certify LLM content quality or change the technical response prompt.
- Legacy CS0649 and requests dependency version warning are unrelated maintenance items.
