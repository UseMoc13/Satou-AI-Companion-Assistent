# H39-NE1F.4 — Natural Voice Conversation & Response Length Control

Date: 2026-11-29 (Asia/Jakarta)
Branch: feature/h39-ne1f4-natural-voice-conversation
Base: feature/h39-ne1f3-capri-emotional-voice
Status: **focused offline CI PASS Windows/Linux and .NET 10 PASS**; real owner Groq/voice conversation acceptance PENDING.

## Why this milestone

The owner tested five short conversations with Capri on Groq + Supertonic:

| Owner message | Original behavior |
| --- | --- |
| aku sedih hari ini | Reasonably empathetic but asks for more details and offers options |
| hore akhirnya berhasil! | Short celebratory follow-up, broadly acceptable |
| aku bosan nih | Repetitive offer to help, multi-choice prompts |
| menurutku perlu evaluasi dulu | Misinterprets target as boredom, writes a long four-section plan |
| sedang duduk di dock | Interprets desktop dock as harbor, invents wind/waves/boats, produces long advice |

Owner Supertonic performance counters for the five turns were:
- Voice cues: gentle, bright, playful, reflective, then neutral.
- Playback: 12.05, 4.83, 8.24, **44.98**, **42.71** seconds.
- The long evaluation and dock answers produced **nine audio chunks each**.
- Audio itself was complete. Trimming was 0 ms. Fixing speech tempo cannot reliably shorten a very long model answer.

The request therefore targets *answer composition and semantics* before TTS, not forced audio trimming, changing Supertonic voice assets, or Emotion & Expression sprites.

## NE1F.4 implementation

1. New pure local classifier in satou/core/capri_conversation_pacing_h39ne1f4.py emits only fixed prewritten PUBLIC guidance:
   - evaluate_target: on a short unspecific "menurutku perlu evaluasi dulu", ask what should be evaluated **without inventing the topic or writing a generic four-section plan**.
   - dock_ambiguous: desktop dock can be a UI panel, not necessarily a harbor; do **not** invent weather, sea, boats, file names, app content, or avatar position.
   - suggest_after_boredom: when "ada saran?" directly follows a *previously consented Groq user turn* about boredom, offer **one concrete activity**, not a menu of 3–5 suggestions.
   - celebration, boredom, comfort, casual: concise human conversation. Comfort is explicitly NOT assigned the smaller token cap.
2. Only Capri gets these special instructions; six tone presets and Satou's independent persona are preserved.
3. Groq persona A/B/C receives fixed guidance. Previous user text is classified to a boolean-like enum **only if it was already present in the same isolated, user-consented Groq cloud session**. Text from private Satou history, files, screen, camera, notes, memory/SQLite, or unrelated sessions is NOT read or inserted. The specific user's previous words are NEVER interpolated into the system instruction.
4. Provider still uses the same fixed model, endpoint, low reasoning, privacy validator and opt-in. For narrowly recognized short Capri social turns, max_completion_tokens changes from 256 to **192**. Provider only accepts this strict allowlist of two budgets. Non-social, technical, longer, quoted, multiline, and Satou turns continue to use **256**. Short supportive "aku sedih hari ini" remains 256 rather than risk suppressing essential empathy/safety instructions.
5. This is a generation budget and prompt nudge, **not** a hard truncation. The answer, visible chat text, consented Groq-only response history and spoken TTS text remain **identical**. No partial sentence cut, removal of safety advice, new retry, or independent Groq request is introduced.
6. There is no new permission to access the desktop or activate Groq/memory. One-shot local avatar-grounded NE1F.2 replies remain local, and Supertonic NE1F.3 emotional tempo is unaffected.

## Offline regressions

Tests are implemented in tests/test_h39ne1f4_natural_voice_conversation.py:
- Narrow, context-safe classification; do not truncate technical tasks or quote/code.
- All six tones and A/B/C Groq personas remain under 550 characters; hints contain only fixed text, not the user's statements.
- "Ada saran?" only uses the previous opt-in Groq message about boredom and never accesses private local history.
- Dock never treated as verified avatar/harbor geography.
- Explicit mocked HTTP transport confirms exact 192 and 256 numeric budgets and rejects arbitrary values.
- Mocked native provider confirms dynamic budget in the actual gateway and shows unrelated/technical requests are unchanged.
- A mocked long Groq answer is returned intact to chat/TTS; no unsafe postprocessing.

Cross-platform workflow: https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/workflows/h39-capri-natural-conversation.yml
Includes Windows/Linux NE1F.4 + legacy persona/social/voice regressions, and Windows .NET 10 build. No live Groq HTTP calls in CI. A full 5,745-test memory regression is not required for dialogue-only changes.

## Automated acceptance checkpoint — 2026-11-29

Run: https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46222567952

At source commit `d9548462dc90fe47a9da7148540709e7df6ef107`:
- Windows Python: **136/136 PASS** across 21 NE1F.4 targeted tests, 16
  Groq A/B/C history tests, 12 conversation quality tests, 26 six-tone tests,
  17 earlier social calibration tests, 26 local avatar/privacy tests, and
  18 Supertonic/emotional voice tests.
- Ubuntu Python: **136/136 PASS** across the same seven groups.
- Windows native .NET 10 WinForms build: **PASS**.
- No live Groq call, no real audio ONNX synthesis, no personal data export,
  no new permissions or SQLite modification during CI.
- The older initial NE1F.4 CI correctly detected two failures where B/C
  prompts silently dropped long hints at the 550-character limit. Corrected
  via shorter fixed public instructions and condensed public continuity for
  context-aware Capri. These corrected checks now pass on both OSes.

The entire 5,745-test historical regression was NOT rerun for this
dialogue-only change. Previous full memory acceptance remains separate.
A lower completion token budget is not proof that real generated responses
will always fit 1–2 sentences or be more natural. Real owner acceptance
and actual Supertonic duration/chunk measurement are still needed.

## One owner acceptance (after CI)

Use the new feature branch:
\`\`\`powershell
git fetch origin
git switch --track origin/feature/h39-ne1f4-natural-voice-conversation
.\Start-Capri-Full.cmd
\`\`\`

In one Capri typed-chat session, with existing Groq consent:
1. "aku bosan nih" then "ada saran?" -> ideally one concrete idea, not five-item list.
2. "menurutku perlu evaluasi dulu" -> clarify what needs evaluation; don't hallucinate that boredom is the evaluated subject.
3. "sedang duduk di dock" -> must NOT describe a real harbor (boats/waves) or pretend Capri can see a dock; optionally clarify desktop dock.
4. "Tolong evaluasi kode Python secara terperinci" -> technical task remains detailed; no 1–2-sentence social cap.
5. "aku sedih hari ini" -> maintain empathy, no inappropriate sarcasm or rushed/generated multi-step lists.

Compare backend=groq, duration/chunk count from terminal, and actual speech. Tests can prove plumbing and prompt contracts, not that a live stochastic model will always obey them.

## Acceptance boundaries

- **Feature implemented and can be auto-tested; owner audible/text QA is still required.**
- Keep Emotion & Expression Engine deferred pending real sprite assets.
- Do not automatically save Groq-extracted real chat as memories; previous 32-case synthetic audit had too many false positives.
- Do not claim model quality improvement from offline-only mocks. If output remains long, consider a separate explicit concise-chat setting and a carefully validated provider-side output format, with independent human review; never truncate substantive/safety-critical responses after generation.
