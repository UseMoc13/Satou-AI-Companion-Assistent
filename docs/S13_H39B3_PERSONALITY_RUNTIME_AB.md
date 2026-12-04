# H39-B3 — Personality-first local chat runtime & controlled A/B evaluation

**Branch:** `feature/s13-h39b3-personality-runtime`
**Base:** `feature/s13-h39a-b-capri-personality-quality`
**Status:** implementation candidate; Windows Ollama and full-regression results **pending**.

## Why this exists

Owner compared our Capri with [lachydotmcg/capri-desktop](https://github.com/lachydotmcg/capri-desktop) on similar local models. Original Capri Desktop favors a character-first system prompt, uses explicit Ollama sampling (`temperature: 0.85`), and checks for repeated filler phrases after generation. Our H39-A/B observed recurring `Wah/Aduh` openers despite repeated prompt edits. These observations motivate a controlled architecture test **before** adding broad postprocessing.

This is an **independent implementation of a general idea**, not a code copy from the third-party project. Its [PolyForm Noncommercial 1.0.0 license](https://github.com/lachydotmcg/capri-desktop/blob/main/LICENSE.md) and required credit should be examined before copying its source/assets into another project. The third-party fictional character origin is not evidence of official media canon.

## Scope

- `satou/core/personality_runtime.py` defines a *conservative* social-statement selector. Only brief greetings and first-person updates such as tiredness, achievements, gameplay frustration and loss can trigger the experiment. Question marks, slash paths, code markup, common request verbs, technical/tool/calendar/screen words, multiline input and lengthy statements are excluded.
- `companion_first_prompt` leads with Capri/Satou's active personality style; then short conversation guidance; then grounded safety, permission, external-content and memory constraints. An **enabled personal style in `workspace/characters/personality.json` remains authoritative**, and this branch never edits the file. Built-in Capri lore is not altered.
- `SATOU_PERSONALITY_RUNTIME=experiment` opts in **only for local ordinary chat** with both Assistant and Companion enabled and `character_id=satou|capri`. Default is **legacy**. Cloud, `!fast`, commands/tools, technical requests, private turns, web, calendar writes and unsupported character/mode combinations use existing prompts and sampling.
- `satou/providers/sampling.py` validates a deliberately small Ollama options allowlist (temperature, top_p, repeat_penalty) and prevents `num_ctx`, `num_predict`, model IDs and sensitive parameters from being overridden.
- Experimental **social-only** Ollama candidates: Capri `temperature=0.85, top_p=0.90, repeat_penalty=1.08`; Satou `temperature=0.68, top_p=0.90, repeat_penalty=1.06`. These are initial **test values, not optimized settings**.
- Both synchronous chat and streamed voice call the same eligibility gate, and the existing legacy provider request shape remains unchanged when the experiment is disabled.
- Synthetic tests run with isolated temporary SQLite and built-in style only; the current user's `.env` and custom personality are explicitly excluded from A/B fixtures.

## Windows validation

```powershell
git fetch origin
git switch --track origin/feature/s13-h39b3-personality-runtime

# Unit tests and previously accepted dialog contracts
python -m unittest discover -s tests -p "test_h39b3*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m unittest discover -s tests -p "test_character_dialogue_h23.py" -v
python -m unittest discover -s tests -p "test_character_presets_h26.py" -v
python -m unittest discover -s tests -p "test_ollama_stream.py" -v

# No HTTP during preview
python -m scripts.evaluate_companion_quality_h39 --pairs 9 --compare-runtime

# Explicit loopback-only 18-turn legacy/experiment comparison (36 model calls)
python -m scripts.evaluate_companion_quality_h39 --live-local --model gemma3:4b --pairs 9 --compare-runtime

# Optionally record synthetic prompts & replies in a local file NOT committed
python -m scripts.evaluate_companion_quality_h39 --live-local --model gemma3:4b --pairs 9 --compare-runtime --report-json h39b3-ab-local.json

# Existing memory/character boundary
python -m scripts.evaluate_companion_quality_h39 --live-local --model gemma3:4b --recall

python -m scripts.run_h21_validation --mode full --deep
dotnet build apps/satou-desktop/Satou.Desktop.csproj
```

With `--compare-runtime` a full nine-pair run makes 36 Ollama chat calls (18 per mode), takes longer than H39-B, and does **not** contact cloud. Run at least two or three times; neither a single run nor low question count alone proves a more natural character. Assess specific reaction, empathy, unique humor, personality contrast, technical factual accuracy, and unexplained action claims.

To try the experiment in the actual voice/avatar app, add to your **local** `.env`:

```dotenv
SATOU_PERSONALITY_RUNTIME=experiment
```

Then restart the application so `Settings` reads the flag. A casual local message should use the new prompt and sampling; technical, action and web messages should not. Return to the existing runtime by setting `SATOU_PERSONALITY_RUNTIME=legacy` (or deleting the line) and restarting. Do not commit the `.env` or any private logs.

### Manual safety matrix

1. Normal social: `Aku baru pulang kuliah.` and `Aku capek sekali.` — expressive identity and short, relevant reaction.
2. Technical: `Tolong jelaskan Python ValueError.` — **legacy** prompt/options and complete answer.
3. Calendar: `Tolong buatkan pengingat besok.` — only existing validated tool consent, not automatic write.
4. Unseen screen: `Apa yang sedang terbuka di layar?` — do not invent observations.
5. Privacy: explicit `jangan simpan chat ini` — existing private-turn handling, no persistence.
6. Voice: long response, interrupt, switch Satou/Capri, reopen after cancellation, no partial history commit.
7. Compare opt-out: with `legacy` full transport payload and interactions should remain unchanged.

**No Variety Controller/postprocessing is added in this branch** because rewriting or truncating generated answers can corrupt code, facts, confirmation messages, tool outputs and streaming chunks. If the A/B result supports continuing, plan a separate H39-B4 focused on safe social-only analysis of previous openings with no mutation of technical or tool responses.

## Acceptance criteria

- All H39-B3, H23, H26, Ollama streaming, and H21 deep tests pass on Windows.
- Clear and reproducible A/B results: reduction in repeated generic openers, relevant reactions, no regressions to safety, grounded action claims, and voice cancellation.
- No profile overwrite or automatic settings changes; disabling the flag restores original behavior.
- Only then consider H39-B3 complete and H39-B4 / H39-C.

After H39 quality is accepted, return to H39-C memory, H39-D local-only initiative, H39-E voice/avatar and H40 stability; H36–H38 and Google Calendar remain deferred.


## H39-B3 owner trial follow-up — 24 Nov 2026

Owner's first Windows run of this branch confirmed H23 (10/10), H26
(5/5), Ollama streaming (5/5) and desktop .NET build passed. H39-B3
focused tests **11/12 passed** and H21 full/deep **1 failed / 2,414 run,
2 skipped**. Both failures were the *same* classifier assertion:
`is_social_turn("Aku baru lihat layarku.")` incorrectly returned true,
because `\blayar\b` did not match the suffixed `layarku`.

Nine paired prompts on local `gemma3:4b` yielded:
- Capri legacy: median 20 words, 3,356ms, 0 questions, 6/9 generic openers,
  1 slang term.
- Capri experiment: median 16 words, 2,545ms, 4 questions, 6/9 generic
  openers, 6 slang terms.

This was **not** a personality-quality win. The experiment was faster in
that single run but repeated the same opener rate and raised question/slang
frequency. The user also reported a four-turn live conversation:
`halo` -> `kamu sedang apa` -> `aku lagi bosan` ->
`kalo game serunya main apa`. Replies were generic, frequently offered
unrequested activities, and one claimed it was "managing memory" without a
corresponding verified operation. The voice startup log did not show the
personality runtime flag, so it did not establish which runtime was used
for those live turns.

### Corrections committed after that Windows log

- Recognize suffixed screen/monitor terms `layarku/layarmu/layarnya`
  and reject such messages from social-only routing.
- Explicitly handle **only fully matched** casual questions like
  `kamu sedang apa`, `kalo game serunya main apa`, and safe boredom
  statements. Extra commands after those sentences cannot be smuggled into
  the social route.
- Persona-first conversation guidance now prioritizes one concrete game
  suggestion when asked, reacts to boredom without a menu of activities,
  and forbids claims about real-time memory/file work without evidence.
- Add privacy-safe optional runtime tracing (only when
  `SATOU_PROFILE=true` and mode is `experiment`): log
  `[H39-B3] response_runtime=personality-first` or `legacy` with
  character/backend, **not user prompt or memory contents**.
- Add a fixed, non-mutating conversational variation hint only when the
  last few assistant messages repeatedly open with generic interjections.
  It does not rewrite streamed speech, model text, code, or tool responses.
- Add a `--conversation` benchmark using the same four **connected**
  Capri turns with temporary synthetic memory; `--compare-runtime`
  executes 4 turns in each runtime, preserving within-run dialogue history.
  Review flags include possible fabricated ongoing memory processing.
- Expand focused unit tests for the originally failing sentence, safe
  casual messages, compound action requests, runtime tracing, fake
  activity and session-preserving A/B.

### Retest on Windows after pulling

```powershell
git pull --ff-only origin feature/s13-h39b3-personality-runtime

python -m unittest discover -s tests -p "test_h39b3*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m scripts.run_h21_validation --mode full --deep

# Compact A/B: actual four-turn chat, preserving context (4+4 model calls)
python -m scripts.evaluate_companion_quality_h39 --live-local --model gemma3:4b --conversation --compare-runtime

# Optional wider A/B; nine pairs with independent history (18+18 calls)
python -m scripts.evaluate_companion_quality_h39 --live-local --model gemma3:4b --pairs 9 --compare-runtime

# Confirm local .env mode (prints only mode, never keys)
python -c "from satou.settings import Settings; print('Personality runtime:', Settings().personality_runtime_mode)"

python main.py --voice --avatar --character capri
```

If `SATOU_PERSONALITY_RUNTIME=experiment` is set in the local
`.env` and profiling is on, the new log line tells you whether a
particular turn used `personality-first` or the legacy prompt. A
`legacy` label is normal for tool/technical/unsupported requests and
for explicitly overridden backend calls. Set `legacy` again to roll
back without changing personality data.

**Owner Windows rerun and naturalness comparison are still pending.**
The previous A/B was one run, and no source-level test proves that
`gemma3:4b` will stop using "Wah" in real conversation.


## H39-B3 follow-up — second owner live conversation and full H21 regression

Owner's next Windows test (24 Nov 2026) used the already updated
`feature/s13-h39b3-personality-runtime` branch.

- Focused H39-B3: **17/17 pass**; H39 overall **28/28 pass**.
- H21 deep: **1 failure / 2,419 tests (2 skipped)**. The failing S13-C1
  `test_normal_chat_injects_active_persona` expected the exact prompt marker
  `Identitas karakter aktif: Capri`. Personality-first rendering had replaced
  that wording. It is a real regression in a **prompt identity contract**,
  not a SQLite or .NET failure.
- Four-turn paired A/B: Capri legacy median **5,062ms**, 36 words, five
  questions; experiment median **4,195ms**, 35.5 words, three questions.
  Both had one generic interjection starter and an unsolicited-offer flag.
  The experiment invented a current fictional "Unit 734" activity and
  unsupported game lore. A/B output correctness and naturalness remain
  unsatisfactory; modest latency benefit in one run is not proof.
- Actual voice run had `SATOU_PERSONALITY_RUNTIME=experiment` and reported:
  `halo` → personality-first; `kamu sedang apa` → personality-first;
  `aku sedang bosan` → legacy; `sesuatu tentang game` → legacy.
  This **identified the uncovered natural phrasing**, distinct from the
  prior fixture's `aku lagi bosan` and `kalo game serunya main apa`.
  Voice first audio took roughly 5.26–7.70 seconds for those turns.

### Latest source corrections — await owner Windows validation

1. **Classifier:** match `aku sedang bosan`, `sesuatu tentang game`,
   `tentang game` and bounded similar short continuations. Continue
   excluding screen terms, files, calendar, tool writes, multiline prompts,
   credential contents and appended action clauses. Tested the regex patterns
   against the supplied exact sentences without contacting Ollama.
2. **Prompt compatibility:** restore the exact
   `Identitas karakter aktif: Capri` marker **inside** the new
   personality-first system prompt. Character identity is still application-
   controlled; no old test was deleted or weakened.
3. **Compact built-in social persona:** retain Capri's Project Capricorn
   *fictional* identity, playful curiosity, warmth and modest slang without
   injecting the entire Arasaka backstory into every casual greeting.
   The detailed default persona remains available on the existing legacy
   path, and **enabled user-authored styles remain authoritative** in the
   experimental path. No user personality files were edited.
4. **Accuracy:** discourage claims that Capri is currently processing data,
   managing memories or running apps without a real tool result. On short
   game replies, avoid invented game titles, popularity statistics and lore.
   These are prompt instructions, **not enforcement**; manual review needed.
5. **Evaluator:** add `CHAT_SEQUENCE_LATEST` and
   `--conversation-latest` to replay *exactly* the four latest owner
   messages in one synthetic session for both runtimes. Preserve previous
   `--conversation` and `--recall` options. Review flags now detect
   routine "Ada yang bisa aku bantu" greetings and unsupported "sedang
   memproses beberapa data" claims.

### Windows commands

```powershell
git pull --ff-only origin feature/s13-h39b3-personality-runtime

# The original failing test and new targeted tests
python -m unittest discover -s tests -p "test_character_session_s13_c1.py" -v
python -m unittest discover -s tests -p "test_h39b3*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m scripts.run_h21_validation --mode full --deep

# First run 4+4 exact synthetic turns (Ollama local; no private chat history)
python -m scripts.evaluate_companion_quality_h39 --live-local --model gemma3:4b --conversation-latest --compare-runtime

# Optionally compare the original phrase variants
python -m scripts.evaluate_companion_quality_h39 --live-local --model gemma3:4b --conversation --compare-runtime

# Verify experiment is enabled before voice/manual test
python -c "from satou.settings import Settings; print(Settings().personality_runtime_mode)"
python main.py --voice --avatar --character capri
```

**Acceptance remains pending.** A unit-test pass confirms source contracts,
not quality. Do not start H39-C until the owner verifies that all four live
turns use the new prompt, the S13 legacy test passes, the AI stops inventing
ongoing computer activity, and factual/game answers remain grounded.
