# H39-B3.27f — Groq A/B/C conversation quality audit (no prompt tuning)

## Evidence: owner's Windows A/B/C trial

Baseline branch H39-B3.27e was tested on Windows (24 Nov 2026): Groq A/B/C offline preview succeeded, **64/64 focused tests**, **269/269 H39 tests**, **2660 H21 full tests with 2 skipped**; all passed. Mock H14–H17 audits passed (42/42, 57/57, 120/120, 24/24); no-execution invariants true.

Satou received the same four public prompts once in each variant. The variants worked with Groq GPT-OSS-20b, but dialogue quality differed:

| Aspect | A/current | B/character-first | C/context-aware |
| --- | --- | --- | --- |
| Greeting | Friendly but generic 'Ada cerita apa?' | Customer-service 'Ada yang bisa saya bantu?' | Strange slang / complaint-oriented opening |
| Finished coursework | Positive but generalized | Multiple follow-up questions | Offers unsolicited task assistance |
| Boredom | Asks for a topic | Asks for a topic and lists categories | Asks for a topic and offers categories |
| 'Satu ide' follow-up | One quote-collection idea | Three numbered ideas: violates 'satu' | One collaborative story idea; potentially engaging |
| Last-turn provider tokens | 340 | 494 | 492 |

These numbers are **last-turn token counts**, not total session costs. They do not establish any consistent speed difference. Only one 4-turn run per variant, only Satou, and no blind human ratings are available: **no quality winner has been established**. Satou's default startup banner displayed legacy `gemma3:4b` before `/groq-mode on`; the runtime status later correctly indicated Groq. Never confuse startup legacy config with active Groq route.

### Identified instrumentation bug

The previous `/groq-mode status` reported `social_flags=none` after the fourth turn because the field represented the **last answer only** and the original regular expressions lacked generic greeting and ordinary 'one idea' diagnostic categories. It was not a reliable session-quality summary. A clean `social_flags` label does not imply naturality or human review pass.

## Patch

- Added `satou/evaluation/groq_conversation_quality_h39.py`: pure, local, **read-only** heuristic review. Flags the observed generic greeting question, boredom topic prompt, unsolicited help offer after a finished-work update, and multiple numbered answers to an explicit *single-idea* request. It retains the existing flags for multi-question menus.
- The existing `social_flags` remains last-turn only; new `qa_reviewed`, `qa_flags` (fixed category:count IDs), `qa_token_sum`, and `qa_token_turns` summarize the **current selected style's** successful Groq turns. No transcript, response text, custom personality, device data or prompt is stored in these counters or printed in status.
- Switching A/B/C resets the counters and isolated Groq history, enabling fair within-session comparisons. `/groq-mode off` and `/groq-mode reset` also clear counters. API rate-limit cooldown survives style switches.
- The current replies, three prompts, provider URL/model/params, privacy gateway, local fallback, local Character Identity, tool/voice/avatar handling, and Groq request frequencies **are unchanged**. No additional remote calls, automatic retries, postprocessing, penalties, or response rewriting.

These heuristics are descriptive warnings **only**, not an overall quality score or a substitute for human review. Language-variant false positives and misses are possible. Aggregate token counts are derived from provider-reported per-call usage only, with a separate count of turns with known token usage.

## PowerShell validation

~~~powershell
git fetch origin
git switch feature/s13-h39b327f-conversation-qa
git pull --ff-only origin feature/s13-h39b327f-conversation-qa

python -m unittest discover -s tests -p "test_h39b327*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m scripts.run_h21_validation --mode full --deep
~~~

## Optional live QA

Run only if the API key is valid in the local shell, and only with public/non-sensitive text. The Groq privacy text filter remains heuristic and cannot be assumed to detect all private information.

~~~powershell
$env:SATOU_GROQ_CHAT_ENABLED="true"
$env:SATOU_GROQ_PERSONA_AB_ENABLED="true"
python main.py --character satou
~~~

Use the same four prompts for A, B and C, switching with `/groq-style A`, `/groq-style B`, `/groq-style C`. After each four-turn run, enter `/groq-mode status`. Expect `qa_reviewed=4` and an aggregate `qa_flags` identifying at least some generic response patterns. `social_flags` may be `none` after a good fourth reply even when earlier responses were poor. Switch clears aggregate QA state. The `qa_token_sum` captures provider-reported tokens across all four calls (if `qa_token_turns=4`).

Repeat in a separate Capri process with `python main.py --character capri`. No Capri results were supplied in this A/B/C run, so do not generalize Satou's quality findings to Capri.

## Acceptance and next milestone

- Engineering acceptance requires focused tests, all H39 tests and H21 full regression on Windows. No QA branch is accepted solely from unit tests.
- Human review acceptance requires a second independent A/B/C run for Satou and one for Capri using the same 4-turn public scenarios, with a **manual** score for relevance, character fidelity, continuity, nonrepetitive replies and false claims.
- If a variant consistently wins, migrate its public persona to a shared versioned character layer without pulling local SQLite memories into cloud prompts. If none wins, evaluate Groq model parameters, reply length and conversation context before adding more hard-coded social prompts.
- H39-B3.28 Privacy & Intent Gateway remains the next architectural milestone after quality evidence review. Current privacy overblocking of conceptual screenshot questions remains unresolved.
