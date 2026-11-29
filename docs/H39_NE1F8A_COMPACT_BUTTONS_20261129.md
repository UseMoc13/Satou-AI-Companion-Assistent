# H39-NE1F.8a — Compact Guided Choice Buttons

Date: 2026-11-29 (Asia/Jakarta)
Branch: feature/h39-ne1f8a-compact-guided-buttons
Base: feature/h39-ne1f8-capri-guided-choice-buttons
Status: GitHub Actions PASS, 3/3 (Windows/Linux Python + Windows .NET 10), native Windows owner UI check required.

CI evidence: https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46238552474
The executable/test commit 33ededde70bd25414b80379963e3ce6bc28945de passed; later commits are documentation-only. This does not substitute for screenshot/UI and actual Supertonic microphone testing.

## User reference

The owner shared a screenshot of the existing Capri uncertain-transcript confirmation popup (Bicara Lagi / Ketik Ulang / Benar / Batal), plus a log showing Whisper low-confidence confirmation. They want the Guided response choice popup to use the **same compact stacked button appearance**, with short labels such as "Lengkap" and "Ya, lanjut". The Mic transcript confirmation popup itself must remain unchanged.

## UI change only

File: apps/satou-desktop/CapriGuidedChoicesPopup.cs

- Uses the exact **CapriVoiceActionButton** control already used by CapriVoiceConfirmationPopup.
- Compact width 144 logical px; button position (6, 5 + index * 32), button size 132 x 28 logical px. Same topmost, Night City palette, border and accent strokes as the voice-confirmation popup.
- Guided first stage: **Kesimpulan / Lengkap / Cuplikan**. Compact height 102 logical px.
- Guided follow-up stage: **Ya, lanjut / Tidak, cukup**. Compact height 70 logical px.
- Option numbering remains in the spoken prompt and typed/F9 aliases: "opsi satu", "opsi dua", "opsi tiga", or "opsi 1/2/3".
- Explanations are retained as descriptive hover tooltips and accessibility labels, not large text labels taking extra vertical space. Spoken guidance continues to explain the choices.
- Clicks continue to use the existing guarded ChatPanel chat.submit route, one-shot button dispatch, and the Python owner session. No changes to privacy, model routing, tool consent or Mic confirmation flows.
- The popup continues to follow Capri and clamp to the monitor via CapriVoiceConfirmationPlacement.Choose; it is separate from the original transcript-review popup.

## Owner acceptance

1. Stop Capri; fetch and switch to feature/h39-ne1f8a-compact-guided-buttons; launch Start-Capri-Full.cmd.
2. Settings > Voice: Capri · Typed Chat Speech = guided; save and restart as needed.
3. Ask Capri to explain PostgreSQL optimization in detail. Verify a **small, narrow three-button popup** near Capri, labels Kesimpulan / Lengkap / Cuplikan, matching the screenshot's magenta buttons.
4. Hover the buttons to see the descriptions; test click Cuplikan, followed by Ya, lanjut or Tidak, cukup in the small two-button popup.
5. Test typing "opsi 3" and using F9 "opsi tiga". Confirm same behavior and no second Qwen/Groq generation.
6. Create a low-confidence F9 transcript to verify the original four Mic confirmation buttons remain unchanged; make sure both popups are not mistaken for each other.
7. Check corner positioning, following the avatar, above-dock behavior, DPI scaling, cursor hover and inactive-busy button gating.

## Tests

- Updated tests/test_h39ne1f8_capri_guided_choice_buttons.py to assert compact labels, dimensions, tooltip, and same placement.
- Existing H39 NE1F8 CI workflow applies to branch names feature/h39-ne1f8*.
- Python synthetic and Windows .NET WinForms build tests cannot substitute for native human screenshot/audio acceptance.

```powershell
python -m unittest discover -s tests -p "test_h39ne1f8*.py" -v
dotnet build apps/satou-desktop/Satou.Desktop.csproj --nologo
.\Start-Capri-Full.cmd
```
