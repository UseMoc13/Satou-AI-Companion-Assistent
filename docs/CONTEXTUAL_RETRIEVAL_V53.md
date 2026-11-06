# Satou Companion Memory v5.3 — Contextual Retrieval Preview

**Baseline:** The user verified **157/157 unit tests passed** for v5.2.
The new v5.3 changes require Windows validation.

## Architecture

The preferred design remains **model-mediated memory**:

1. Satou Python reads the local SQLite `companion_facts` table.
2. A lightweight, deterministic retriever selects likely relevant facts.
3. The selected facts (labeled `user.*` or `assistant.*`) are added to
   the existing Qwen3.5 prompt alongside recent conversation.
4. The AI generates the answer; it has no unrestricted SQL or database
   write access.

This release improves **retrieval**, not the LLM weights and not the
persistent memory schema. No new package, download or GPU model is needed.

## New optional contextual retrieval

A local scorer can now bridge a small set of topical aliases:
`game / permainan / gim / gaming`, `proyek / project / pekerjaan`,
`suka / preferensi / favorit`, and name references. It also recognizes
short follow-up questions such as `Yang mirip itu apa?` when a recent
user utterance establishes a topic. Earlier assistant-generated text is
not treated as the source of user facts.

Results are ranked and limited by both number of facts and total character
budget. Nonmatching questions should not dump unrelated personal facts
into the model's prompt.

**This is not semantic embeddings or vector RAG yet.** Topic aliases are
narrow heuristics; unsupported paraphrases may still be missed.

## .env

The stable defaults are unchanged:

```dotenv
SATOU_COMPANION_MEMORY=true
SATOU_MEMORY_RESPONSE_MODE=direct
SATOU_MEMORY_RETRIEVAL_MODE=lexical
SATOU_MEMORY_FACT_LIMIT=5
SATOU_MEMORY_FACT_BUDGET=700
SATOU_COMPANION_AUTO_CAPTURE=false
```

To preview the preferred model-driven answer with contextual retrieval,
set these two lines in your local `.env`:

```dotenv
SATOU_MEMORY_RESPONSE_MODE=model
SATOU_MEMORY_RETRIEVAL_MODE=contextual
```

A `direct` response mode still bypasses Qwen for the restricted list
of v5.1 fact questions; `model` is needed for model-mediated answers.

## Update and validation

```powershell
git switch develop
git pull origin develop
python -m unittest discover -s tests -v
python main.py
```

The new `tests/test_contextual_retrieval.py` adds **9 tests**.
Expected total: **166 tests**, pending Windows validation.

Example manual trial after saving a preference with `/remember-fact`:

```text
/facts
/remember-fact Saya suka Hollow Knight.
Rekomendasikan permainan yang cocok berdasarkan kesukaanku.
Yang mirip itu apa?
```

The second query should retrieve the saved preference even without
mentioning `Hollow Knight` verbatim. Qwen then decides how to answer.
This **does not guarantee** that Qwen's suggestions are correct.

## Safety and limitations

- `SATOU_COMPANION_AUTO_CAPTURE=false` remains the default.
- The previous `/facts` and `/forget-fact ID` commands remain the
  authoritative memory management controls.
- Deleted companion facts are read from SQLite afresh and are not
  retrieved again from this structured-memory index. Existing in-session
  chat history is a separate source and may still contain old mentions;
  `/reset` clears that short-term context.
- `!cloud` explicitly opts into a cloud provider and may send selected
  memory context there; normal routing remains local.
- Whisper, Piper, Ollama keep_alive and tool approval gates are unchanged.
- Embedding-based semantic retrieval and source provenance controls are
  postponed until after the lightweight retrieval baseline is validated.
