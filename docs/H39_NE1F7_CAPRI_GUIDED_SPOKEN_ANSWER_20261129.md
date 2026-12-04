# H39-NE1F.7 — Capri Guided Spoken-Answer Choices

Date: 2026-11-29 (Asia/Jakarta)
Branch: feature/h39-ne1f7-capri-guided-spoken-answer
Base: feature/h39-ne1f6-adaptive-chat-speech-delivery (owner functional confirmation)
Status: offline CI PASS on Windows/Ubuntu Python 3.12 and Windows .NET 10; live owner Windows audio/UI acceptance pending.

## Verified automated QA — 2026-11-29

GitHub Actions: https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46232957713

| Job | Result |
| --- | --- |
| Ubuntu Python 3.12 guided-mode and prior Qwen/Groq/privacy regressions | PASS |
| Windows Python 3.12 same suites | PASS |
| Windows .NET 10 Capri Settings build | PASS |

Tested executable head: 20f3e7cefa01999199e7d27a430e34d6a16757e7. Later documentation-only commits do not alter tested executable source. This is synthetic CI, not real microphone/Whisper/Supertonic audio or human QA.

## Goal and workflow

The fourth setting in Settings > Voice > Capri · Typed Chat Speech is **guided**.
The three original settings (full, smart_summary, chat_only) remain unchanged.

For a managed Capri typed-chat answer 480–4000 characters long, the ENTIRE original response is still published to ChatPanel. Rather than speaking it immediately, Capri asks:

"Jawabannya sudah ada di chat. Mau aku bacakan kesimpulan, penjelasan lengkap, atau cuplikannya?"

Choose via Chat or F9 (after existing STT and confirmation safeguards):
- "lengkap" immediately reads the original already-generated answer, without contacting the model again.
- "cuplikan" reads an extractive opening preview and asks "Mau aku bacakan penjelasan lengkapnya juga?" Say "iya" or "tidak".
- "kesimpulan" reads an explicitly titled conclusion/ringkasan section if present; otherwise it clearly says no explicit conclusion was supplied, and reads a *poin pembuka*, NOT a new inferred semantic conclusion. It then asks if the full explanation should be read.

Normal short casual replies under 480 characters are spoken normally without an extra question.

## Contracts, privacy and safety

- New pure, deterministic module: satou/voice/capri_guided_speech_h39ne1f7.py. One pending answer is held ONLY in RAM for up to 240 seconds, capped at 4000 characters (ChatPanel wire limit); no database, log, transcript persistence, network access or second AI inference.
- VoiceEngine intercepts ONLY a short, exact user choice during an outstanding local guided session. Choices are resolved BEFORE Groq/Qwen/assistant tool routing. Unknown user text discards the session and continues normal chat. Choices are not permission, approval or command authorization.
- Original chat text always remains visible before spoken choices. Any full reading is the same original string with no model replay.
- Pending offer is cleared on unrelated new message, expiry, ESC, quit, character switch and explicit Groq ON/OFF action. No pending content is forwarded to a cloud request. Existing strict Groq privacy guard, consent, context isolation and Qwen local fallback stay unchanged.
- The legacy live model-to-audio streaming path is bypassed ONLY for guided Capri typed chat so the full result can be displayed before asking the spoken choice. Other modes keep their existing streaming behavior. No Supertonic inference, audio parameters or chunk sizes changed.
- The closed settings enum now supports full, smart_summary, chat_only, guided. Existing settings default remains full.

## Windows acceptance

1. Close Capri, fetch and switch to the NE1F7 feature branch, launch Start-Capri-Full.cmd.
2. Settings > Voice > Capri · Typed Chat Speech = guided; save and restart.
3. Chat: "aku bosan nih" -> normal short Groq social reply, no selection prompt.
4. Chat: "jelaskan optimasi database PostgreSQL secara rinci" -> entire original technical answer is visible, while Capri speaks ONLY the choice question.
5. Reply "cuplikan" through Chat, or F9. Capri gives an extractive preview and asks whether to read full. Reply "iya" -> original full answer is spoken; reply "tidak" -> stop at short acknowledgement. No second model call.
6. Repeat with "kesimpulan" -> explicit conclusion when present, otherwise honest opening preview; follow with "iya" or "tidak".
7. Repeat and choose "lengkap" at first question -> original full answer spoken once.
8. Send unrelated chat while waiting -> fresh prompt is processed normally. Also check ESC, explicit Groq ON/OFF, character swap and four-minute expiry.
9. Keep private logs/files out of Git; verify console only prints allowlisted choice labels, no original answer. Verify speech subtitles and first-audio quality on your own Windows machine.

## CI / local commands

    python -m unittest discover -s tests -p "test_h39ne1f7*.py" -v
    python -m unittest discover -s tests -p "test_h39ne1f6*.py" -q
    python -m unittest discover -s tests -p "test_h39ne1f5*.py" -q
    dotnet build apps/satou-desktop/Satou.Desktop.csproj --nologo

GitHub workflow: https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/workflows/h39-capri-guided-spoken-answer.yml

## Limitations

- Not a true generated conclusion or semantic re-summarization; it never makes new factual claims about the answer. If no explicit conclusion is present, the voice accurately labels the preview as such.
- Full spoken answer may take just as long as before. This changes control over playback, not time to generate the full answer for Chat.
- Voice/Gesture/Workspace/Research responses do not automatically initiate the guided offer. Only managed Capri typed Chat opens it; exact choices can be supplied via typed Chat or F9.
- CS0649 and RequestsDependencyWarning seen in prior owner logs are independent pre-existing maintenance issues.
- GitHub CI is synthetic; real Whisper/Supertonic/desktop appearance must be validated by the owner.
