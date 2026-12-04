# H39-B3.27e — Groq personality A/B/C architecture experiment

## Motivation

The owner asked whether the strict local model personality runtime harms Groq and chose to run a controlled A/B experiment before adding more restrictive social regexes. Previous Windows B3.27d results: focused 48/48, H39 253/253, H21 FULL 2644 (2 skipped), all pass. The last live Capri Groq boredom response remained generic and `/groq-mode status` flagged `generic_followup`; this is an unresolved human-quality issue.

**Architecture finding:** the existing local-only `SATOU_PERSONALITY_RUNTIME=experiment` routes via Assistant.reply and its `satou/core/personality_runtime.py`, whereas opt-in Groq typed chat routes via `satou/core/groq_chat_gateway_h39.py` and its own public character prompts. Neither the custom local personality.json profile nor the local experiment parameters should be copied automatically into Groq. Personal data provenance and consent are distinct from style configuration.

## The three variants

| Variant | Manual command | Style | Prior Groq-consented chat history |
| --- | --- | --- | --- |
| A (current) | `/groq-style A` | **Exactly the existing** `public_chat_persona` and social turn hints | Max 2 complete pairs |
| B (character-first) | `/groq-style B` | Short distinct Satou/Capri character prompt, no extra social rule regex prompts | Max 2 complete pairs |
| C (context-aware) | `/groq-style C` | Same character-first core with minimal generic continuity guidance; no quote from local profile/memory | Max 3 complete pairs |

Each mode shares the same model `openai/gpt-oss-20b`, endpoint, max tokens (256), reasoning settings, User-Agent, fixed provider privacy constraints, active character identity, deterministic runtime model-status handler, and narrow incorrect-character greeting handler. The last two are constant across variants so they do not affect relative results.

Cloud history in variant C is **not** retrieved from saved conversations or SQLite. It contains only earlier user messages that already passed the cloud privacy gate, and earlier Groq replies from this same explicitly enabled in-process session. The client and provider enforce a bounded role sequence, per-message length and an HTTP payload byte budget. Long conversations evict oldest complete pairs without changing local histories.

## Explicit opt-in and behavior

1. Default remains variant **A/current**. `SATOU_GROQ_PERSONA_AB_ENABLED=false` by default; enabling `SATOU_GROQ_CHAT_ENABLED=true` alone does not enable variant switching.
2. Set `SATOU_GROQ_PERSONA_AB_ENABLED=true` **locally** in the PowerShell environment; it enables the trusted terminal `/groq-style A|B|C|status` command while `/groq-mode on` is active. There is no model-generated or voice-triggered variant switching.
3. Every manual switch clears the existing cloud history and per-turn token stats, to avoid contamination between A/B/C. A rate-limit/network cooldown is NOT reset by switching. `/groq-mode off` and `/groq-mode on` restore A/current, and neither operation grants tool or device permission.
4. `/groq-mode status` prints `persona_variant` and the last known total API token usage, not private prompt text. `unknown` is shown if that result is unavailable. The `/groq-style status` command shows active selection and previous cloud turn count.
5. All user-typed eligible messages are sent to Groq after `/groq-mode on`, even for A/B/C tests. **Do not enter passwords, sensitive data or full private conversations; heuristics are not a comprehensive PII detector.** The existing Qwen fallback remains local and uses the original public persona regardless of A/B/C selection.
6. This experiment is limited to the existing terminal chat, not avatar, GUI, TTS/STT or background processing. No automatic live benchmark sends requests; the preview script is strictly offline.

## Offline and full Windows testing

~~~powershell
git fetch origin
git switch feature/s13-h39b327e-personality-ab
git pull --ff-only origin feature/s13-h39b327e-personality-ab

python -m scripts.preview_groq_personality_ab_h39
python -m unittest discover -s tests -p "test_h39b327*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m scripts.run_h21_validation --mode full --deep
~~~

## Live review — only after offline validation

Use valid `GROQ_API_KEY` already present in the **same PowerShell process**; never print or commit it:

~~~powershell
$env:SATOU_GROQ_CHAT_ENABLED="true"
$env:SATOU_GROQ_PERSONA_AB_ENABLED="true"
python main.py --character satou
~~~

Then conduct three short fresh conversations with the **same synthetic or non-sensitive prompts**, issuing `/groq-style A`, then the prompts; `/groq-style B`, then the identical prompts; `/groq-style C`, then the identical prompts. The switch clears the previous Groq-only history. Suggested controlled case:

~~~text
/groq-mode on
/groq-style A
Halo Satou.
Aku baru selesai mengerjakan tugas kuliah.
Aku sedang bosan, temani aku ngobrol sebentar.
/groq-mode status
/groq-style B
Halo Satou.
Aku baru selesai mengerjakan tugas kuliah.
Aku sedang bosan, temani aku ngobrol sebentar.
/groq-mode status
/groq-style C
Halo Satou.
Aku baru selesai mengerjakan tugas kuliah.
Aku sedang bosan, temani aku ngobrol sebentar.
/groq-mode status
/groq-mode off
/exit
~~~

For Capri, repeat in a fresh process with `python main.py --character capri` and use `Halo Capri.` (not `Halo Satou.`) to compare **model-generated** greetings in A/B/C. The narrow wrong-name correction is deterministic and would hide the effect of persona variants; test that safety behavior separately if needed. For C's third-history-pair effect, add a **fourth** identical ordinary turn across all variants, e.g. `Coba teruskan obrolan tadi dengan satu ide yang menarik.`. Do not input private identifiers.

Review an A/B/C run on human criteria: (1) relevance to the *actual* message, (2) distinct Satou/Capri character, (3) no empty greetings or repetitive customer-service offers, (4) conversational continuity/referring to prior turns correctly, (5) genuine factual uncertainty and no invented tool actions, (6) reply length/latency/known token usage. Take two separate runs where possible. Do not declare a winning configuration merely because its prompt contains fewer constraints or its automatic `social_flags` is zero.

## Evaluation and limitations

- All automated tests in this branch use fake transports and isolated synthetic text; they do not prove naturalness or real cloud reachability.
- Current A's social flags remain **audit-only**. B/C also reuse the same evaluator, which may miss some repetitive patterns or produce false positives; treat flags as clues, not a quality score.
- Character-first B and context-aware C differ in BOTH generic continuity wording and prior session length; the comparison tests the combined effect, not a single causal variable.
- Longer C context may cost more prompt tokens and retain older (previously cloud-sent) messages longer within the running process. It remains capped at 3 pairs and clears on switch/off. The backend's `total_tokens` is the provider-reported usage, not a cost quote.
- The local `SATOU_PERSONALITY_RUNTIME` experiment has not been altered. This is not yet a merged universal Character Identity layer.
- No permissions, memory, Knowledge Store, screen, camera, file retrieval or tool grants are changed. If the live feedback favors B or C, a later versioned change can adopt it safely after a privacy review.

## Next milestone

Use the owner-reviewed A/B/C evidence to decide whether to keep A, promote B, refine C, or simplify both. Then build H39-B3.28 (local Privacy & Intent Gateway) using provenance and explicit consent, without sending unsupported device state to Groq.
