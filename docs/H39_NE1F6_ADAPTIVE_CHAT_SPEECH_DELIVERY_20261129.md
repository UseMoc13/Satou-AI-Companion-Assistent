# H39-NE1F.6 — Adaptive Capri Typed-Chat Speech & Local Technical Depth

Date: 2026-11-29 (Asia/Jakarta)
Branch: feature/h39-ne1f6-adaptive-chat-speech-delivery
Base: feature/h39-ne1f5-contextual-technical-personality at fe0b61b31f97825ea0c54bd22ca66fd7e2cd9ac9
Status: GitHub Actions Windows/Ubuntu Python + Windows .NET 10 PASS (run 46232037692); real Windows owner audio/UI/content acceptance PENDING.

## Verified CI evidence

GitHub Actions: https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46232037692

- Windows Python 3.12: **PASS** — NE1F6 and selected legacy tests.
- Ubuntu Python 3.12: **PASS** — identical selections.
- Windows .NET 10 WinForms build: **PASS**.
- Tested executable-source head: aadf988199b2d9c949a483e1d3a15cac6956753b. Following commits are documentation-only.
- No real Groq, Qwen, STT/TTS audio or user device exposure occurred in CI.

## Owner evidence and problem

Owner confirmed on NE1F.5: "aku bosan nih" used Groq and retained social Capri; "jelaskan optimasi database PostgreSQL secara rinci" selected privacy-local Qwen, technical_detailed; chat output was long, and Supertonic logged 14/14 speech chunks, synthesis 42.48 seconds, playback 81.55 seconds, total 88.36 seconds (one run). A 3.43-second inter-chunk gap happened once. This evidence is a long reply, NOT proof that TTS inferencing itself needs replacement. The technical answer included possible factual imprecision, not necessarily a generation bug.

## Implemented

### 1. Capri typed-chat speech mode (new, restart required)

New Settings > Voice > "Capri · Typed Chat Speech", key SATOU_CAPRI_CHAT_SPEECH_MODE:

- full (DEFAULT): unchanged, entire already-generated answer spoken by selected TTS backend.
- smart_summary: ONLY for answers at least 480 characters long. Extracts bounded opening prose from the EXISTING answer (not model-generated), removes common Markdown markup and fenced code blocks, speaks an explicitly labelled preview, and explicitly states the full explanation is in chat. Short answers still play fully.
- chat_only: typed Capri ChatPanel still shows the complete generated answer; no response TTS is initiated. This setting does not disable GUI Mic confirmations, F9 voice answers, or system feedback.

The speech copy is produced in satou/voice/capri_chat_speech_h39ne1f6.py and invoked solely by VoiceEngine._speak_gui_answer. The original reply is published through feed.publish_result BEFORE this is called, including local avatar/dock responses and opt-in Groq responses. No provider reload, prompt rewrite, context expansion, response storage, extra inference, network request, silence trimming, ONNX change or tool operation occurs. Invalid/absent modes fail back to legacy full. One fixed-category performance log appears only for smart_summary/chat_only. 
Important: smart_summary is an extractive *spoken preview*, not a true multi-document semantic summary. If no coherent prose can be extracted, it returns to FULL to avoid omitting essential information silently.

### 2. Explicit local technical depth (new, restart required)

New Settings > AI Models > "Capri · Local Technical Depth", key SATOU_CAPRI_TECHNICAL_DEPTH:

- auto (DEFAULT): local Qwen NE1F.5 budgets technical=192, technical_detailed=320.
- focused: local Qwen technical=160, technical_detailed=240, focused guidance.
- extended: local Qwen technical=256, technical_detailed=480, bounded extra depth guidance.

Only explicit technical requests detected by the existing deterministic classifier, and only Capri local Qwen, are affected. Existing SATOU_CAPRI_TECHNICAL_STYLE=off takes precedence; nontechnical social turns remain 160 tokens, Satou remains unchanged. Longer outputs are not proven more correct: Qwen 4B can still hallucinate. Extended speech may take LONGER in full mode; use smart_summary to hear a short preview while reading details.

### 3. Routing and security remain unchanged

Groq is NOT newly granted access to arbitrary technical questions, actual database schemas, private project material, memory, files, screen or device evidence. The existing conservative cloud_text_allowed privacy filter continues to route blocked PostgreSQL/database requests to local Qwen and preserves fixed/canonical public-concept exceptions and explicit consent. The "general technical knowledge => automatically cloud" idea is intentionally deferred: confidently separating generic words from personal snippets needs a separately reviewed and tested egress contract. This milestone is a presentation and local-model controls improvement, not a cloud routing policy relaxation.

### 4. Regression and QA

New tests: tests/test_h39ne1f6_adaptive_chat_speech.py.
New workflow: .github/workflows/h39-capri-adaptive-chat-speech.yml (Windows and Ubuntu Python 3.12 plus Windows .NET 10 WinForms build). Legacy privacy, Qwen style, dock, Supertonic delivery and pacing suites are included.

Checks cover mode defaults, full audio-text identity, non-LLM bounded preview, fenced-code protection, short-response passthrough, chat_only actual engine TTS early exit, invalid config, Satou isolation, fixed provider privacy gate and WinForms closed enum, depth token budgets and style opt-out. Tests are synthetic and do not evaluate Qwen factual accuracy or live Supertonic ONNX/audio, and do not verify Windows UI visuals.

## Windows owner acceptance checklist

1. Close Capri, fetch and switch to the new branch.
2. Set Settings > Voice > Capri · Typed Chat Speech = smart_summary; Save and restart.
3. Set Settings > AI Models > Capri · Local Technical Personality = adaptive, Local Technical Depth = auto; Save and restart if changed.
4. Test "aku bosan nih": expect normal Groq social reply and short full speech.
5. Test "jelaskan optimasi database PostgreSQL secara rinci": expect qwen-local-privacy, full answer in Chat and a short spoken excerpt with the closing line "Penjelasan lengkapnya ada di chat."; if technical correctness is questionable, preserve it for independent content review.
6. Switch to chat_only and restart: same chat answers should appear but response TTS should not play. F9 confirmation audio should remain independent.
7. Switch to full and restart: entire answer should be spoken exactly as before.
8. Optionally compare Local Technical Depth focused versus extended using the same prompt, recording lengths and factual accuracy separately.
9. Inspect no unapproved Groq payloads, the existing control/consent flow, cancel/ESC, preview subtitle, and first-audio/queue timings.

## Commands

powershell:

    git fetch origin
    git switch --track origin/feature/h39-ne1f6-adaptive-chat-speech-delivery
    python -m unittest discover -s tests -p "test_h39ne1f6*.py" -v
    python -m unittest discover -s tests -p "test_h39ne1f5*.py" -v
    dotnet build apps/satou-desktop/Satou.Desktop.csproj --nologo
    .\Start-Capri-Full.cmd

If already checked out on this branch, use git pull --ff-only. Local untracked backups should never be deleted or staged. Real user acceptance is separate from GitHub Actions.

## Pending / nonclaims

- Owner's live Windows Qwen/Groq request, actual Supertonic audio and UI settings acceptance are still required.
- A semantic summary, automatic Groq technical export or always-accurate technical answers are NOT implemented.
- No proven wall-time reduction or audio gap guarantee. smart_summary should reduce spoken length on eligible long replies, while underlying model generation remains unchanged.
