# C16-1 — Capri runtime, voice and Chat integration audit

**Date:** 2026-11-26  
**Branch:** `feature/c16-1-capri-runtime-chat-audit`  
**Base:** `feature/s16-a9-local-qwen-persona-qa`  
**Status:** read-only structural audit and offline tests committed. **Owner Windows unit tests, .NET build/smoke, microphone and visual acceptance pending.**

## Why this stage exists

Owner explicitly paused Satou/Qwen-led desktop development and requested **Capri first**, with progress documentation durable enough to recover features after future regressions. The last owner-provided log confirms S16 A9 **12/12** and A1–A9 **92/92** offline Python tests; typed Satou Qwen/manual QA and counter reset worked. These results **do not** constitute Capri Chat/voice/Groq acceptance. This phase inventories existing Capri C5/C6 UI, Mic, voice confirmation, audio cache and provider boundary **without switching the live model**.

## Audited source-level routes (actual code, not architectural guesses)

| Source | Message/entry point | Python authority | Return/UI surface |
| --- | --- | --- | --- |
| Capri Chat/quick composer | `ChatPanel.SendCurrent` / `TrySubmitQuick` → `AvatarForm.SendTypedChat` emits `chat.submit` | `satou.desktop_bridge.voice_feed.validate_gui_chat` → `VoiceEngine` `gui_chat` → `_process_gui_chat` → `Assistant.reply_stream` | `VisualVoiceFeed.publish_result` sends `chat.result/chat.error`; `AvatarForm.ReadVoicePhaseLoopAsync` calls `ChatPanel.ShowAnswer`; ChatPanel `CapriAnswerChanged` mirrors the visible response to `CapriAnswerBox` |
| All Chat | `AvatarForm.OpenAllChatPanel` → `ChatPanel.ShowAllNear` | **No separate provider**; ChatPanel owns history/request/tool state | Passive bubble hidden while full Chat/All Chat explicitly visible |
| Capri Mic | `AvatarForm.ToggleCapriMicrophone` sends `voice.control` | `validate_gui_voice_control` → `VoiceEngine` `gui_voice_control` → authoritative F9 recorder/phase machine | `voice.control.result`, voice phase/subtitle events |
| Voice review/correction | Python `VoiceEngine` enters confirming and `publish_voice_confirmation` sends `voice.confirm.prompt` | `AvatarForm.ShowCapriReviewBubble` + four-button popup; `voice.confirm.action` validated again by owner for character, nonce and phase. Correction uses existing `CapriQuickComposer` rather than `chat.submit` | Non-final review in original `CapriAnswerBox`; **never** becomes Chat/All Chat history or tool approval |
| Confirmed spoken question | VoiceEngine `_process_turn` → `publish_voice_text("voice.question",...)` and `Assistant.reply_stream` or `Assistant.reply` | VoiceEngine retains model/permission authority; recording transcript must be explicitly accepted through F8/Benar where review applies | `voice.question` → ChatPanel `ShowVoiceQuestion`, `voice.partial` → `ShowPartial`, `chat.result` → `ShowAnswer`; Capri Mic bubble gated by `guiMicBubblePending` and `guiMicQuestionAccepted` |

### Privacy and routing distinction

The existing **S16 A2 privacy policy** rejects any actual Capri microphone, desktop-typed chat, memory, model output, file, screen, camera or tool data from the proposed Groq cloud route. Only an explicit, exact reviewed **synthetic fixture** can be planned for a cloud preview. **S16 A3–A4 policy/mock are not wired into the real `VoiceEngine`**, and the production Assistant still routes to legacy local `gemma3:4b`.

**Identified integration gap:** `VoiceEngine` currently calls `Assistant.reply_stream` / `Assistant.reply` for both validated typed desktop and confirmed mic requests. No end-to-end source-attested S16 provider-selection adapter is connected at those calls. A future Capri cloud implementation **must not** promote `chat.submit` or speech text to `PUBLIC_SYNTHETIC` merely because it was received through a trusted local UI. A GUI permission to show/record data is not a consent to upload data. No real Groq personal-message integration is approved in C16-1.

### Cancellation, phase and UI provenance

- UI `voice.control` only asks the owner to toggle; the Python engine decides whether the single recorder may start. The Mic must not create a second recorder or toggle repeatedly on duplicate IDs.
- Four voice review actions are **Bicara Lagi**, **Ketik Ulang**, **Benar**, **Batal**. The Quick Composer correction path is **not** an ordinary chat submission; F8/Benar cannot accept empty/unvalidated text.
- A confirmation bubble remains non-final until owner approval and never changes the remembered final answer. A confirmed Mic question/answer returns to the accepted Capri bubble rather than automatically forcing Chat/All Chat open.
- `ChatPanel` is authoritative for turn history, question/answer, pending requests and tools. Bubble and All Chat are projections, not new independent model sessions. Explicit full Chat stays authoritative when open.
- Local Supertonic spoken review and the static Capri WAV template cache belong to the existing C6.12 implementation; audio device, playback, cancellation and visuals require native Windows testing.

## Implementation delivered in C16-1

1. `satou/core/capri_integration_audit_c16.py`: 16 named **read-only source gates** checking the core C#/Python code paths above (including voice confirmation, audio cache, source policy, fallback mock and desktop smoke). It only reads bounded repository `.cs/.py` files; no user workspace, `.env`, secrets, network, microphone or provider activation. It reports gate names only, never source lines, transcripts or file contents.
2. `tests/test_c16_1_capri_integration_audit.py`: 9 offline tests including presence of the reviewed wiring, no traversal/symlink audit of user files, safe reporting, pure endpoint isolation and S16 Capri real-origin cloud denial.
3. Read-only terminal command `/c16-capri-audit`: outputs found/missing structural gates. **Source markers are a regression tripwire, not a security proof or an automated UI test.** New gate failures must trigger a human audit, not silent deletion of the check.
4. `docs/CAPRI_FEATURE_REGRESSION_BASELINE.md`: separate feature/QA/rollback reference. Maintain this with every Capri change.
5. `docs/PROJECT_STATUS.md`: dated owner evidence, branch and scope checkpoint, next stage/rollback reference.

### Important limit

C16-1 does **not** fix the previous Mic auto-silence bug, prove STT noise resistance or certify C6.13 foreground/window behavior; those need separate hands-on acceptance. It does not wire Groq, change personalities, route messages, alter the provider, modify settings, replace Chat/All Chat, change Supertonic cache, or touch any avatar/desktop window code.

## Windows QA commands

From repository root, exit the active Satou application first:

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-1-capri-runtime-chat-audit

python -m unittest discover -s tests -p "test_c16_1_capri_integration_audit.py" -v
python -m unittest discover -s tests -p "test_s16_a*.py" -v
python -m unittest discover -s tests -p "test_s15_c6_12_confirmation_audio_cache.py" -v
python -m unittest discover -s tests -p "test_s15_c6_10_capri_spoken_review.py" -v
python -m unittest discover -s tests -p "test_s15_c6_8_voice_confirmation_popup.py" -v

dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

Terminal-only optional read-only audit in a separate non-voice session:

```text
/c16-capri-audit
/s16-readiness
```

Expected: **9 C16-1 tests**; A1–A9 should remain **92/92**; source audit should be **16/16**. These are targets **not claims of Windows success**. Compare Capri visual/voice acceptance to the baseline document before any future route activation.

## Safe rollback / baseline references

- Current parent: `feature/s16-a9-local-qwen-persona-qa` (S16 92/92 owner verified).
- Last Capri GUI/audio line: `feature/s15-c6-13-dock-seat-overlay-precedence`, with `docs/S15_C6_13_DOCK_SEAT_OVERLAY_PRECEDENCE.md`.
- Capri audio cache: `feature/s15-c6-12-capri-confirmation-audio-cache`; preserve `workspace/audio_cache/confirmation/capri/`.
- Accepted visual 4-button bubble correction path: `feature/s15-c6-8-3-compact-actions-quick-correction` and its checkpoint document.

No branch is automatically merged or force-reset. **Do not use `git clean`, `git reset --hard`, or `git add -A`** in a workspace with owner files. The existing untracked `.env.backup`, `.env.backup-before-settings-fix`, benchmarks, audio manifests, user-local scripts, scratch files and original .env/custom settings must be preserved.

## Next Capri stage

**C16-2: Capri provider-boundary adapter and integration tests (offline mock first)**, but only after owner acceptance of C16-1. Implement explicit source provenance at the UI/VoiceEngine boundary, guarantee real text stays local under current policy, and test no Groq sends from typed Chat, All Chat, voice, private tool/memory/screen. Any real Groq dialogue would require a separately reviewed privacy design and consent contract; do not bypass synthetic-only restriction.
