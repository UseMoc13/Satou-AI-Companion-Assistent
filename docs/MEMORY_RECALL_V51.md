# Satou AI Core v5.1 — Reliable Memory Recall

## What the Windows results showed

**136/136 tests passed** for v5, and SQLite correctly stored two name
facts (William as `user.name`, Satou as `assistant.name`). However,
Qwen3.5 2B mishandled direct memory questions:

- `Siapa nama saya?` sometimes incorrectly acted as if it knew no name,
  or answered `Saya William` as though it were the user.
- `Apa yang kamu ingat tentang saya?` invented an emoji habit that had
  never been saved as a user fact.

The defect was **not data persistence**: the v5 implementation only
provided the stored facts as part of the LLM's prompt.

## New deterministic recall (local, read-only)

For a **small explicit allowlist** of memory questions, Satou now
formats the answer directly from SQLite `companion_facts`:

```text
Kamu > Siapa nama saya?
Satou [companion-memory] > Nama kamu William.

Kamu > Siapa nama kamu?
Satou [companion-memory] > Namaku Satou.

Kamu > Apa yang kamu ingat tentang saya?
Satou [companion-memory] > Ini yang tersimpan tentang kamu: Nama: William; Kesukaan: bermain game.
```

This path is used by both text `Assistant.reply` and voice
`Assistant.reply_stream`, so simple name questions no longer depend
on model inference. Facts remain split into user and assistant namespaces.

Only explicitly matched recall questions use this shortcut. General chat
still uses the LLM, with relevant memory as context. If a fact has been
removed via `/forget-fact`, subsequent direct recall will not invent
that fact. There is no new API call, embedding model, or dependency.

**Important:** `!fast`, `!local`, and `!cloud` remain explicit model
overrides and intentionally bypass local deterministic shortcuts,
consistent with existing arithmetic and clock behavior. Cloud prompts
can contain relevant memory context if the user explicitly enables that
backend.

## Windows validation

```powershell
git switch develop
git pull origin develop
python -m unittest discover -s tests -v
python main.py
```

Previous baseline: 136 passed. This patch adds **12 offline tests**
and updates one older integration test, so **148 tests expected**.

Test the data already present from v5:

```text
/facts
Siapa nama saya?
Siapa nama kamu?
Apa yang kamu ingat tentang saya?
Apa yang saya suka?
```

Then optionally remove a test memory via `/forget-fact ID` using the
actual ID shown by `/facts`. Repeat the direct recall question; deleted
facts should not appear. Avoid deleting real preferences by accident.

For voice, `python main.py --voice` and ask `Siapa nama saya?`.
The answer should use the `[stream]` output path with a local
deterministic reply and no `[Profile] Ollama first token` for that
turn. Whisper misrecognition remains possible; F8/F9/ESC confirmation
behavior is unchanged.

## v5.1.1 — Windows feedback fixes and LLM context

The first v5.1 Windows run executed 148 tests: **145 passed, 3 errors**.
All three errors were caused by earlier test fixtures omitting
`settings.name`; they did **not** indicate corrupted SQLite data.
The direct name lookup worked in both the live text and Piper voice trials.

A second issue appeared when Whisper transcribed the user question as
`Apa yang kamu ingat dengan saya?`. That phrase was not on the strict
direct-recall list, so the model incorrectly claimed it had no long-term
memory. It is now recognized as an observed alternate phrasing.

**Important architecture detail:** SQLite remains the source of truth,
and Python retrieves context on behalf of the LLM. The model does not
get direct unrestricted SQL access. For explicit fact questions, Python
formats accurate answers without Qwen. For open-ended questions,
Python retrieves relevant facts and includes them in the model's
context, allowing Qwen to reason and respond naturally.

The voice streaming path previously omitted the structured
`relevant_facts()` retrieval in its ordinary LLM branch; this is now
aligned with text chat.

Two more regression tests are added. **Expected total: 150**, pending
Windows test verification.

## Companion memory design decision (user preference)

The current deterministic SQLite answers are a **temporary reliability
baseline** while companion memory is under development. The intended
long-term interaction is **model-mediated**:

1. Satou/Python retrieves relevant facts from local SQLite (eventually
   semantic retrieval, not just exact keywords).
2. Retrieved facts are labeled as data, with user/assistant ownership,
   and combined with relevant conversation history.
3. The Qwen model analyzes the user's current conversational context and
   produces a natural, flexible response grounded in those facts.
4. Satou does not grant Qwen unrestricted SQL execution. The application's
   memory layer handles database reads and checks authorization.

When the retrieval/grounding design is sufficiently reliable, even simple
memory questions should normally be answered by the LLM using fetched
facts, rather than through a rigid text template. The deterministic
answer path can remain as a narrowly scoped fallback if desired.

This preference is **recorded for future development**, not enabled in
v5.1.1: no behavior change has been made to the existing direct recall.

## v5.1.2 regression fixture correction

After the v5.1.1 update, the Windows user test ran 150 cases:
**147 passed and 3 failed**. All three failures came from
`tests/test_ollama_stream.py`, whose fake `MemoryStore` used a generic
`Mock` with no iterable `relevant_facts()` return value.

The test fixture now returns `[]` for this method, consistent with the
real SQLite-backed API when no relevant facts exist. No production
memory logic, voice code, or LLM inference behavior was changed.
Expected suite remains **150 tests** pending verification on Windows.

## Boundaries and future improvements

This is **not general semantic memory**. The strict question patterns
may not match every way a user can express a question. Expanding them
later should be based on demonstrated transcription patterns, not broad
guessing rules.

- Auto-memory remains **disabled** by default.
- Only companion facts are enumerated in direct profile recall; older
  free-form `/memories` remain accessible through their existing commands.
- No change to Piper, Qwen3.5, Whisper CPU or Ollama keep_alive.
- No changes to the safe read-only tool permission boundaries.
