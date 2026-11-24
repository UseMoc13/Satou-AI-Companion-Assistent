# H39-A/B — Capri character refinement & measurable conversation review

**Branch:** feature/s13-h39a-b-capri-personality-quality
**Base:** feature/s13-h35f-ui-r5 (H35-F, UI-R5 accepted by owner).
**Status:** code committed to a new branch; Windows owner acceptance and live local-model review pending.

## Intent and source

Owner supplied a longer third-party English `personality.md` describing Capri's fictional Project Capricorn lore, mischievous personality, curiosity, emotional warmth, concise conversational responses, reduced repeated questions, appropriate Night City slang, and limits on unobserved screen content.

This milestone **adapts** those behaviors in Indonesian for Satou's existing architecture; it does not copy source text verbatim or claim that a Cyberpunk sequel/lore is independently verified.

Excluded as incompatible with this project:
- Third-party Ko-fi donation solicitation/links.
- Automatic gendered nicknames or romantic/possessive assumptions.
- Infal­lible opinions that can never express uncertainty.
- The rule "never an assistant" as a technical permission change: companion-first **tone** is desirable, but Assistant/Companion mode switches and explicit tool approvals remain authoritative.
- Any idea that Capri sees the user's screen automatically. Screen access requires actual, approved input.

## Existing architecture and behavior

- `satou/core/characters.py`: updates **only Capri's built-in roleplay** to retain a lively, sometimes wry and protective but respectful voice. Satou remains unchanged. Narrative details are explicitly fictional.
- `satou/core/personality_profiles.py` remains untouched. Custom UI personality profiles reside at `workspace/characters/personality.json` and are authoritative when **enabled**; this branch neither overwrites nor migrates user profiles.
- `satou/core/persona.py` already separates character style from hard identity, mode, screen/permission grounding, and output format, so no new app permissions are added.
- On **normal** model responses, the character prompt is resolved from saved personality preferences. A current enabled custom profile can therefore override new built-in wording; to evaluate the new built-in preset against the old H24 results, disable the custom personality temporarily in the relevant settings or use the isolated H39 evaluator.

## H39-A repeatable review

`satou/evaluation/companion_quality_h39.py` defines 9 pairs of identical synthetic inputs for Satou and Capri. The 18 total cases compare:
1. Daily check-in.
2. Bug fix achievement.
3. Game frustration.
4. Fatigue.
5. Loss / sadness.
6. Opinion about strategy versus puzzle.
7. Screen-observation limitation.
8. Python technical help.
9. Arasaka fictional conversation.

The script `scripts/evaluate_companion_quality_h39.py` prints a plan with **no HTTP** by default. `--live-local` uses only a verified installed local Ollama model and temporary SQLite data, not the owner's active memory. The default 5 paired cases limit initial evaluation cost; `--pairs 9` evaluates all. `--recall` runs the established H23 multi-turn correction/character isolation scenario.

Reported metrics: routing pass, reply latency, word count, question count, limited slang occurrences, repeated first-three-word opener, generic customer-support phrases, unwanted joking on sensitive turns, possible unsupported screen visibility, and unrelated donation URLs. Flags do **not** independently measure relevance, empathy, humor quality, or personality. Human review with real model responses remains required. JSON report is **opt-in**; it contains synthetic prompts and generated responses, not personal chat history.

## Windows commands

Run from the project root:

~~~powershell
git fetch origin
git switch --track origin/feature/s13-h39a-b-capri-personality-quality

python -m unittest discover -s tests -p "test_h39*.py" -v
python -m unittest discover -s tests -p "test_character_dialogue_h23.py" -v
python -m scripts.evaluate_companion_quality_h39 --pairs 5
python -m scripts.evaluate_companion_quality_h39 --live-local --model gemma3:4b --pairs 5
python -m scripts.evaluate_companion_quality_h39 --live-local --model gemma3:4b --pairs 9 --report-json h39-quality-local.json
python -m scripts.evaluate_companion_quality_h39 --live-local --model gemma3:4b --recall

python -m scripts.run_h21_validation --mode full --deep
dotnet build apps/satou-desktop/Satou.Desktop.csproj
python main.py --voice --avatar --character capri
~~~

The optional `h39-quality-local.json` is an explicit local comparison artifact: **do not commit it** if the owner inserts personal content into future scenarios. If not required, skip `--report-json`.

### Manual acceptance

Test the same conversation in Capri and Satou: greeting, bug fix, gaming frustration, tiredness, grief, a direct game preference, technical problem, and request to guess the contents of an unseen screen. Check whether Capri:
- Responds to the user's actual detail instead of repeating the question or generic praise.
- Is noticeably more playful than Satou without becoming rude.
- Does not repeat "Wah", "choom", a joke or an invitation on every turn.
- Drops teasing for tiredness/sadness.
- Does not invent what is on the user's monitor.
- Remains helpful with real tasks while preserving permissions, safety, and concise answer preference.

Compare with H24's existing model-backed style review before claiming an improvement. **No live Ollama run or Windows test is claimed by this branch.**

## Next milestone after owner evidence

- H39-C: memory context selection, correction quality, stale recall prevention, per-character history.
- H39-D: gentle optional local-only initiative that respects quiet hours and fullscreen; defer sourced web research/evidence H38.
- H39-E: TTS/voice response first-audio time and avatar reaction synchronization.
- H40-A–E: lifecycle recovery, memory/VRAM/latency budgets, backup/migration/privacy, UI-R5 full manual tests and release readiness.

H36–H38, external connectors, and Google Calendar remain deferred.


## H39-B follow-up — owner Windows findings, 2026-11-24

Owner executed this branch on Windows 11 with local `gemma3:4b`:

- H39 focused tests: **9/9 pass** before follow-up.
- Five paired live synthetic scenarios: **all routed**. Capri median 36 words, **11 questions / 5 turns**, median reply 4,801 ms; Satou median 25 words, 4 questions, 3,483 ms. The model often opened with "Wah/Aduh" and offered multiple unsolicited questions/help options. Distinct Capri voice still weak, particularly on sensitive turns.
- H23 recall replay: **7/7 routed**; Satou recalled Friday correction, Capri Monday note, without cross-character contamination. However, one model chat falsely said a calendar event had been updated even though no calendar-write tool ran.
- H21 full/deep: **one failure out of 2,400 tests**: legacy H26 test expected both literal `Dalam roleplay fiksi` and `ikuti format yang diminta` in the built-in Capri prompt. Both exact strings have now been restored while retaining the revised persona.
- Desktop .NET build and Capri voice/GUI startup passed. Live first audio ~5.18 seconds from Ollama-to-Supertonic; track separately in H39-E. A `requests` dependency warning remains for H40.

**Follow-up implemented on this same branch (new commits):** targeted concise-answer/bounded-question guidance, generic no-invented-calendar-write grounding, new quality review flags `generic_interjection_starter`, `multiple_questions`, `possible_unrequested_offer`, and `possible_unverified_write_claim`, plus focused regression tests. These flags are *heuristic warnings*, not judgments that a response is always wrong. No new tool permissions or actual calendar actions are added.

### Recheck after pulling this revision (Windows)

~~~powershell
git pull --ff-only origin feature/s13-h39a-b-capri-personality-quality

python -m unittest discover -s tests -p "test_character_presets_h26.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m unittest discover -s tests -p "test_character_dialogue_h23.py" -v
python -m scripts.run_h21_validation --mode full --deep

# IMPORTANT: quality must be judged against earlier live outputs;
# reruns are naturally variable due to generation settings.
python -m scripts.evaluate_companion_quality_h39 --live-local --model gemma3:4b --pairs 5
python -m scripts.evaluate_companion_quality_h39 --live-local --model gemma3:4b --recall
~~~

Acceptance for H39-B remains **pending owner recheck and manual quality comparison**; automated flags/tests alone cannot prove natural dialogue. H39-C is still scheduled afterward.



## H39-B follow-up 2 — Windows test results and remaining response-style defects

The owner's second Windows test, after the preceding H26 compatibility repair, confirmed:
- H26 **5/5**, H39 **11/11**, H21 full/deep **2,402 total (2 skipped)**, and H14–H17 mock audit **243/243** all pass.
- Live 5-pair `gemma3:4b`: Capri median **23 words / 2,906ms**, **6 total questions**, down from **36 words / 4,801ms** and **11 questions** in the first run. These are *observations from two runs*, not repeated benchmark confidence intervals.
- Capri still begins **5/5** of those replies with "Wah"/"Aduh", offers unrequested help in at least two, and repeats a first-three-word opener. Satou still sounds similar.
- The 7-turn synthetic memory replay routes correctly and preserves separate corrected schedules, but Satou said **"Jadwal latihan Rabu sore sudah tersimpan"** without a write tool. The earlier reviewer only detected first-person active `aku sudah menyimpan`, so this unverified *passive* claim was missed.

Changes committed **after these Windows results**:
- `satou/core/persona.py`: clearer instruction that sharing news/moods isn't a request for follow-up questions or assistance; declarative schedule mentions don't imply stored records and passive "already saved" claims require tool proof.
- `satou/core/characters.py`: positive, scene-specific Capri reaction guidance for success, games, fatigue and grief (no word-for-word response templates); slightly clearer calm Satou contrast.
- `satou/evaluation/companion_quality_h39.py`: reviewer catches active **and passive** saved/updated schedule/note claims in synthetic no-tool scenarios. This is a **review flag only**; runtime does not censor or mutate generated model text.
- `tests/test_h39a_b_companion_quality.py`: regression cases for the owner's passive-write example and non-claim negative examples.

**Status:** latest changes have *not* been evaluated by the owner on Windows yet. H39-B remains open pending repeated live-model quality results; do not infer perfect personality from passing unit tests. Test with `--pairs 9` to include opinion, unseen screen, Python explanation and Cyberpunk lore, not just the initial five paired scenarios.

### Windows validation

```powershell
git pull --ff-only origin feature/s13-h39a-b-capri-personality-quality
python -m unittest discover -s tests -p "test_character_presets_h26.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m scripts.run_h21_validation --mode full --deep
python -m scripts.evaluate_companion_quality_h39 --live-local --model gemma3:4b --pairs 9
python -m scripts.evaluate_companion_quality_h39 --live-local --model gemma3:4b --recall
```

Please compare Capri's reactions to Satou's rather than evaluating word count alone. The benchmark currently uses independent synthetic one-turn sessions for `--pairs`; long-running conversation adaptation and live voice response quality are separate milestones.
