# Satou v5.17-E5g-d2 — Contextual STT Hints and Selective Ambiguity

**2026-11-09 | Stacked Draft after PR #47 | OFF by default | Local/offline**

## Evidence / problem

Real owner Windows voice turns showed Whisper Base CPU/int8 recognizing `JavaScript` and `Hollow Knight` more often after manually using a short `SATOU_STT_PROMPT` containing those names, with individual STT times **0.70–0.81 seconds**. However, phrases such as `Apa perbedaan Python dengan jawabah?` (avg logprob -0.50), `Apakah memutahu game Hollow Knight?` (-0.53) and `bahasa pemokraman` (-0.49) were still damaged without triggering the previous -0.85 confirmation threshold. Prompt benefit is a **hypothesis**, not yet a controlled A/B conclusion. Unknown names such as `ZELE` cannot be judged without ground truth; we must not silently replace them.

## Scope delivered

Three new settings, each **OFF/default neutral**:

```dotenv
SATOU_STT_CONTEXT_HINTS_ENABLED=false
SATOU_STT_CONTEXT_TOPIC=auto
SATOU_STT_SELECTIVE_REVIEW_ENABLED=false
```

- When `SATOU_STT_CONTEXT_HINTS_ENABLED=true`, the existing **one** faster-whisper call still receives a single bounded `initial_prompt`. Static, publicly curated technical names are appended by topical category up to **8 terms** and a **240-character maximum** where space permits. User-defined base prompt is **never truncated**, and no new prompt terms are added if it is too long.
- `SATOU_STT_CONTEXT_TOPIC=programming` or `games` manually fixes the category for an explicit test/session; `none` adds no extra words. `auto` only derives an ephemeral category from **F8 accepted or F7 manually typed** transcript text. It lasts for no more than **two subsequent STT calls**, and only category+counter are retained, **not the original utterance or pronunciation alias**.
- Auto-accepted, unconfirmed Whisper output, Qwen guesses, model answers, web results and unverified personal knowledge are never promoted into trusted topic signals. No SQLite writes, personal vocabulary records, model fine-tuning, audio saving, web/cloud calls, additional Ollama calls or second Whisper decode.
- `SATOU_STT_SELECTIVE_REVIEW_ENABLED=true` adds a *separate* conservative gate for a few observed, semantically disruptive **exact token patterns** (`jawabah` in a programming comparison, `Jafa Script` in a comparison, `Java Scrape` in a comparison, or `Apakah memutahu/motau game ...`). When hit, the original text is held for existing F8 accept / F7 type correction / F9 retry / ESC discard. It **never** rewrites a word or fabricates a correct term. The match list is narrow and not claimed to recognize every Indonesian or English error.
- Unknown names/novel vocabulary are treated as valid by default: a sample such as `Apakah kamu tahu ZELE?` does not trigger a special review merely because the word is not in a dictionary. All earlier normal Whisper score-based confirmation remains intact.
- `SATOU_VOICE_REVIEW_ALL=false` is compatible and recommended to avoid confirmation for every utterance. Use `SATOU_VOICE_SPOKEN_CONFIRMATION=false` optionally if the long spoken confirmation prompt is bothersome; terminal F7/F8/F9/ESC remains available.
- `SATOU_STT_PROMPT` supplied by the user remains first. The dynamic selector **does not erase user-supplied static terms**, even if they relate to a different topic; prefer a small broad base during topical evaluation.

## Windows acceptance test

```powershell
git fetch origin
git switch --track origin/feature/v5-17-e5gd2-contextual-stt-gates
python -m unittest discover -s tests -p "test_v517_e5gd2_contextual_stt.py" -v
python -m unittest discover -s tests -v
```

New suite: **30** offline mocked tests. Previous branch had **1,674 tests enumerated** and 15/15 focused E5g-d1 OK. Expected new total is **1,704**, with approximately **6 skips** on the owner's Windows symlink configuration. **Do not report that any E5g-d2 test has passed on the owner's computer until owner supplies log.**

### Optional runtime smoke — opt in deliberately

```powershell
$env:SATOU_STT_PROMPT="Satou, Ollama, Python, Windows."
$env:SATOU_STT_CONTEXT_HINTS_ENABLED="true"
$env:SATOU_STT_CONTEXT_TOPIC="programming"
$env:SATOU_STT_SELECTIVE_REVIEW_ENABLED="true"
$env:SATOU_VOICE_CONFIRMATION="true"
$env:SATOU_VOICE_REVIEW_ALL="false"
$env:SATOU_VOICE_TYPED_CORRECTION_ENABLED="true"
$env:SATOU_VOICE_SPOKEN_CONFIRMATION="false"
python main.py --voice
```

Try saying `Apa perbedaan Java dengan JavaScript?`, `Halo!`, and a natural technical question, without private details. The first may correctly transcribe and proceed; `Halo!` must not be forced to confirmation. To deliberately test the selective gate, speak a previously challenging question and see whether Whisper produces a matching suspect phrase. If it does, **F7** can type your intended sentence without retriggering Whisper. The selective gate does not guarantee triggering on an arbitrary mishearing.

To test `auto` mode, set `SATOU_STT_CONTEXT_TOPIC=auto` **before startup**, then trigger a confirmation and explicitly F7-type a harmless, domain-specific phrase such as `Apa perbedaan Java dengan JavaScript?`. The next two transcriptions will receive only the curated programming hints added to the original small prompt. Without an explicitly confirmed term, `auto` does **not** learn silently from high-confidence yet wrong STT output.

To compare with no hints (informal, not controlled A/B): set `SATOU_STT_CONTEXT_HINTS_ENABLED=false` and restart; keep every other setting the same. A proper A/B requires the **same user-approved audio samples** in both conditions and comparing entity correctness, word errors, false confirmation rate and STT latency. The PR does **not** start audio recording or retain audio automatically, nor does it claim improved accuracy without that experiment.

### Explicit rollback

Set both `SATOU_STT_CONTEXT_HINTS_ENABLED=false` and `SATOU_STT_SELECTIVE_REVIEW_ENABLED=false` (or remove the two temporary PowerShell overrides), then restart. No model uninstall, permanent `.env` edit, memory change, cloud or database migration is required.

## Performance / privacy gates

- Whisper **one** decode per utterance, no local LLM on the STT path.
- Only bounded Python token matching and a short prompt; measure real overhead and accuracy against a paired baseline before defaulting ON.
- Context state holds just a broad domain and a counter in RAM, not transcripts, aliases, or audio; model's usual chat history and voice terminal output remain governed by their preexisting settings.
- Never enable `review_all` or indiscriminately raise the confirmation threshold to get higher recall; this would make ordinary voice conversations less usable.
- This is **not** a Verified Personal Speech Lexicon. E5g-e remains an explicit separate approval and rollback/deletion workflow.

## Acceptance

- [ ] 30 focused tests pass on Windows.
- [ ] Full suite passes, old STT prompt and F7/F8/F9/ESC behavior unchanged when opt-outs OFF.
- [ ] Manual coding and gaming hint profiles preserve 1 Whisper decode with no extra model.
- [ ] `auto` context only after explicit F7/F8 review and expires after two STT calls.
- [ ] No accidental correction of legitimate new names or speculative memory additions.
- [ ] Owner compares actual matched audio cases; no premature accuracy claims.
- [ ] Remain Draft and unmerged until explicit approval.