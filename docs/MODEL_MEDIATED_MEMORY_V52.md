# Satou Companion Memory v5.2 — Model-Mediated Recall (preview)

The user verified **150/150 unit tests passed** for v5.1.2 on Windows.
No further testing of that exact baseline is needed.

## Design direction

The long-term preference is for the **AI model to interpret context and
compose answers** using memories retrieved from SQLite. Python owns the
database, the retrieval rules and the safety boundary. Qwen3.5 receives
only relevant memory snippets as context, and has **no unrestricted
SQLite or SQL execution capability**.

v5.2 introduces the first selectable version of this behavior in both
text and streamed voice:

```dotenv
SATOU_COMPANION_MEMORY=true
SATOU_MEMORY_RESPONSE_MODE=model
SATOU_COMPANION_AUTO_CAPTURE=false
```

`model` routes direct memory questions (and existing open-ended chat)
to the normal LLM path with retrieved facts and conversation history.
For example, `Siapa nama saya?` supplies `user.name: William`
as factual context, and **Qwen creates the answer**. Model wording
may vary, and small-model hallucinations remain possible; the memory
table is the source of truth.

`direct` (the **default**) retains v5.1 deterministic SQLite
responses for a short allowlist of fact questions and is a stable
fallback during development.

The previously validated arithmetic and clock shortcuts remain
independent of the memory mode.

### Scope and limitations

- This is **not yet semantic vector retrieval**. Memory relevance
  still uses the existing local lexical matching and question-type hints.
- Factual grounding is encouraged in the system prompt, but no language
  model is guaranteed to follow its instructions correctly.
- `/facts`, `/forget-fact`, and the local database are the source of
  truth for actual stored facts. No automatic write permission is given
  to the LLM.
- Opt-in auto capture remains disabled by default. Voice transcript
  F8/F9/ESC confirmation logic and safe PC tools are unchanged.
- Explicit cloud routing (`!cloud`) may send retrieved relevant facts
  to a cloud backend if that backend is explicitly enabled.
- No new Ollama models or dependencies are required for this preview.

## Windows preview

```powershell
git switch develop
git pull origin develop
python -m unittest discover -s tests -v
```

Expected **157 tests** (150 passed before v5.2, plus 7 new tests);
not yet validated on the user's laptop.

Then update `.env` to `SATOU_MEMORY_RESPONSE_MODE=model` and run:

```powershell
python main.py
```

Examples:

```text
/facts
Siapa nama saya?
Apa yang kamu ingat tentang saya?
Berdasarkan hal yang kusukai, game apa yang bisa kamu sarankan?
```

In `model` mode, answers display `Satou [chat]` instead of
`Satou [companion-memory]`. Voice replies use Ollama streaming and
Piper TTS as usual. Switch to `direct` to compare the older behavior.

## Later work

A future v5.3 should improve relevance with opt-in local embeddings
or a hybrid keyword/vector retriever, with relevance thresholds and
a configurable prompt fact budget. The intent is to improve contextual
awareness without over-collecting data or making the assistant claim
unrecorded memories.
