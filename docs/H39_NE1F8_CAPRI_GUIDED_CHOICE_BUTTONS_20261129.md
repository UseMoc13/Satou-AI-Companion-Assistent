# H39-NE1F.8 — Capri Guided Choice Buttons & Descriptions

Date: 2026-11-29 (Asia/Jakarta)
Branch: feature/h39-ne1f8-capri-guided-choice-buttons
Base: feature/h39-ne1f7-capri-guided-spoken-answer
Status: **CI PASS** on Windows/Linux Python and Windows .NET 10; real owner Windows audio/visual QA pending.

## Verified CI — 2026-11-29

GitHub Actions: https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46234773641

- Ubuntu Python 3.12 guided button/popup owner and legacy Qwen/Groq/privacy suites: PASS
- Windows Python 3.12 same suites: PASS
- Windows .NET 10 WinForms desktop build: PASS
- Executable test commit: dfe64c62e0999fe04f04accf23ffba80df45c61c. Later commits are documentation-only.
- Synthetic QA has **no live Groq/Ollama, Whisper, Supertonic audio, avatar drag or native DPI visual acceptance**. Those require owner testing.

## Owner acceptance and new requirement

NE1F7 owner confirmed guided mode works: PostgreSQL uses privacy-local Qwen, cuplikan and then iya triggers the original full reading without a second model request. One full Supertonic run: 14/14 chunks, 38.23s synthesis, 81.98s playback, 86.85s elapsed, no >=1s underruns. The owner requests visible described options and numbered buttons matching Capri's existing uncertain-Mic confirmation style.

## Implemented

New CapriGuidedChoicesPopup.cs uses the pre-existing CapriVoiceActionButton style, applies the current Night City/Capricorn/Cyberchip theme, follows the avatar and stays within the active display. The same ChatPanel submission pipeline is used for button clicks, never a new permission surface. The complete model answer remains in chat.

Stage choose:
1. Opsi 1 · Kesimpulan — Inti jawaban jika ada; jika tidak, poin pembuka.
2. Opsi 2 · Lengkap — Baca seluruh penjelasan yang sudah ada di chat.
3. Opsi 3 · Cuplikan — Baca bagian awal, lalu tawarkan versi lengkap.

Stage full_offer:
1. Opsi 1 · Ya, lanjut — Bacakan seluruh penjelasan yang tadi.
2. Opsi 2 · Tidak, cukup — Akhiri pembacaan; jawaban tetap di chat.

The popup displays while Capri speaks but only enables buttons after the existing voice phase becomes idle. It expires after four minutes and dismisses on owner off event. Clicking a button submits fixed normal text through ChatPanel.TrySubmitGuidedChoice and existing validated chat.submit; it cannot overwrite an unsent chat draft. Free typed input and F9 choices still work, including exact numbers 1/2/3 and opsi 1/2/3; stage-specific yes/no is recognized after preview or conclusion.

New one-way event voice.guided.options contains only validated request_id and fixed stage choose/full_offer/off. No prompt, answer, personal data, memory, tool, screen, audio, or cloud permission is transported in that packet. Python owner owns pending session, expiry, cancellation and routing. Explicit choice is local only, no second Qwen/Groq invocation. Existing cloud privacy filtering and consent remain intact.

Changed files include satou/voice/capri_guided_speech_h39ne1f7.py, satou/desktop_bridge/voice_feed.py, satou/voice/engine.py, ChatPanel.cs, AvatarForm.cs and the new popup. Added synthetic tests/test_h39ne1f8_capri_guided_choice_buttons.py and Windows/Linux Python plus Windows .NET CI workflow.

## Windows owner QA

1. Close Capri. Fetch origin, switch to feature/h39-ne1f8-capri-guided-choice-buttons, launch Start-Capri-Full.cmd.
2. In Settings > Voice use Capri · Typed Chat Speech = guided and restart if changed.
3. Send "jelaskan optimasi database PostgreSQL secara rinci" via ChatPanel. Verify the full answer appears and a floating popup offers 3 buttons with descriptions.
4. After the spoken options, click Opsi 3 · Cuplikan, then Opsi 1 · Ya, lanjut. Check same full original answer read and no new model invocation. Repeat and choose Opsi 2 · Tidak, cukup.
5. Test Opsi 1 · Kesimpulan and Opsi 2 · Lengkap directly. Test typed "opsi 3" and F9 voice "opsi tiga" / "iya". No implicit tool or cloud access.
6. Verify disabled choices during processing, popup dismissal after expiry/ESC/unrelated question/character switch/Groq status change, theme switching and avatar movement.
7. Check old Mic confirmation popup, manual chat draft preservation, 4-minute TTL, and local privacy logs. No untracked user backups should be modified.

Commands:
    python -m unittest discover -s tests -p "test_h39ne1f8*.py" -v
    python -m unittest discover -s tests -p "test_h39ne1f7*.py" -q
    dotnet build apps/satou-desktop/Satou.Desktop.csproj --nologo

GitHub CI: https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/workflows/h39-capri-guided-choice-buttons.yml

## Limits

CI uses synthetic tests and a .NET build, not live mic, voice, window placement or true Qwen answer quality. Full spoken answer still takes its natural playback time. This release is a functionality milestone, not a guaranteed TTS speed-up.
