## v5.9.1 — Hybrid subject precision fix

The user confirmed **22/22 semantic tests** and the complete
**347/347 Windows unit tests**. Live Ollama **embeddinggemma** was
downloaded and indexed all 10 previously saved web excerpts;
`/knowledge-stats` showed `10 terindeks | 0 belum diindeks`.
`/knowledge-search Hollow Knight` and the Silksong query returned
topically suitable results, with **no increase in Tavily or SerpApi
usage**.

A remaining live failure was exposed: `/knowledge-search Arknights`
returned two relevant Arknights sources, then **a wholly unrelated
Hollow Knight: Silksong article** as result #3. Similarity embeddings
can link articles about the same *kind* of subject without proving
that they discuss the *same entity*.

v5.9.1 applies a **generic query-subject consistency guard** during
hybrid fusion. If FTS5 has already produced a strong title/subject
match, other vector candidates must contain the query's subject
terms before being shown in the same result list or passed to Qwen
as knowledge context. Otherwise, no relevant third result is better
than an unrelated third result. If no strong lexical anchor exists,
semantic-only matches remain available for paraphrased questions.
This is a precision-first lexical/semantic heuristic, *not*
verified entity linking, model fine-tuning, or semantic deduplication.

The guard **does not delete or rewrite** the 10 source excerpts,
their embeddings, source URLs or search cache. It makes **no web
request and does not reindex** existing embeddings.

**5 new offline regressions** cover high cosine similarity for an
unrelated topic, natural-language requests, semantic-only
paraphrases, explicit related titles, and safe Qwen evidence
context. Expected full suite: **352** (347 Windows-verified
baseline + 5), pending new Windows test run.

```powershell
git switch develop
git pull origin develop
python -m unittest discover -s tests -p "test_knowledge_semantic.py" -v
python -m unittest discover -s tests -v
python main.py
```

Inside Satou:

```text
/knowledge-search Arknights
/knowledge-search Hollow Knight
/knowledge-search Hollow Knight Silksong
/knowledge-stats
/search-usage
```

**Expected:** The `Arknights` list must no longer contain the
Silksong source. Two Arknights sources instead of an unrelated third
one is a valid outcome. Previously indexed notes should still
show `10 terindeks`, and web API usage should remain unchanged.
For a semantic-only paraphrase, hybrid retrieval can still return
a matching source even when FTS5 finds none.

# Satou v5.9 — Semantic Knowledge Memory (stage 1)

**Current baseline:** v5.8.1 passed **325/325** tests in the user's
Windows Python 3.12 environment. The original game/related-sequel
source ranking was verified with actual stored knowledge.

v5.9 adds **opt-in semantic retrieval** to the existing SQLite FTS5
Knowledge Store. The feature remains local-first and manual; it does
not train Qwen, automatically merge facts, erase source references,
schedule idle work, or request an internet search.

## Architecture

- `satou_knowledge.db` retains the existing `knowledge_items`,
  `knowledge_sources`, and `knowledge_fts` tables.
- A separate `knowledge_embeddings` table stores normalized vectors,
  keyed by source-record ID and **embedding model name**.
- A *single manual* `/knowledge-index` command batches up to
  **10 records by default** (maximum **12**) through the local
  Ollama `/api/embed` endpoint. There is **no automatic indexing**
  or paid API call.
- Re-running the command **skips indexed records**. If new knowledge
  is saved from an already-approved web search, it becomes pending
  until indexed.
- An indexer batch validates all vectors and dimensions before saving;
  malformed vectors should not result in a partial batch.
- `hybrid` retrieval combines FTS5 keyword results with local
  cosine similarity using a bounded reciprocal-rank fusion. Exact
  topic titles keep priority so a spin-off/DLC should not displace
  a named original work. This is a general heuristic rather than
  a game-specific entity dictionary.
- If Ollama is unavailable, the model is absent, or the index is
  empty, retrieval **falls back to lexical FTS5**. A local model
  is only used when explicitly enabled and vectors exist.
- The optional answer-context pipeline for text and voice receives
  up to two snippets marked as **untrusted web evidence**. It does
  not forward this new knowledge to cloud mode.

No personal conversation, private file, web API key, or raw search
query is indexed by this feature. The embedding text contains only
*previously saved web source titles and excerpts*; query embeddings
are transient and are not added to SQLite.

## Windows setup

1. Retrieve the latest `develop` and verify the offline tests:

```powershell
git switch develop
git pull origin develop
python -m unittest discover -s tests -p "test_knowledge_semantic.py" -v
python -m unittest discover -s tests -v
```

2. Install an **Ollama embedding model** once, if not installed:

```powershell
ollama list
ollama pull embeddinggemma
```

`ollama pull` downloads from the model repository **only because the
user deliberately executes the command**; unlike Knowledge Store
lookup, it requires internet access. The default `embeddinggemma`
model can take some RAM/VRAM during indexing.

3. Add the following to private `.env`, preserving the existing
   Knowledge Store settings:

```dotenv
SATOU_KNOWLEDGE_ENABLED=true
SATOU_KNOWLEDGE_AUTO_SAVE=true
SATOU_KNOWLEDGE_CONTEXT=true
SATOU_KNOWLEDGE_SEMANTIC_ENABLED=true
SATOU_KNOWLEDGE_RETRIEVAL_MODE=hybrid
SATOU_MODEL_EMBED=embeddinggemma
```

To temporarily disable embeddings and keep the same source database,
set `SATOU_KNOWLEDGE_RETRIEVAL_MODE=lexical`; to avoid any semantic
model use, set `SATOU_KNOWLEDGE_SEMANTIC_ENABLED=false`.

4. Launch Satou:

```powershell
python main.py
```

Inside CLI:

```text
/knowledge-stats
/knowledge-index
/knowledge-stats
/knowledge-search Hollow Knight
/knowledge-search Hollow Knight Silksong
/knowledge-search Arknights
```

The initial `/knowledge-stats` should show the existing source
count (e.g., **10** for the user's previous experiment) and
`Embedding: 0 terindeks | 10 belum diindeks`. After
`/knowledge-index`, the new count should be 10 if all vectors
were accepted. If more than ten records, repeat
`/knowledge-index` until pending reaches zero.
This manual command does not use Tavily or SerpApi.

## Offline validation and safeguards

- Repeat `/knowledge-index`: expect **0 new embeddings** if no
  new source records have been added.
- Compare `/knowledge-search Hollow Knight` with
  `/knowledge-search Hollow Knight Silksong`: the first should
  prioritize the original source; the second may retrieve related
  work. A hybrid result is not a guarantee of factual accuracy.
- Try an unfamiliar paraphrase of a previously indexed topic:
  it may now find related content even without exact keyword matches,
  depending on embedding model quality.
- Stop Ollama and repeat a cached indexed query: **lexical fallback**
  should still work (without internet). The model-dependent path may
  add latency before the fallback.
- Reopen Satou and confirm indexing persists.
- `/search-usage` is independent; manual indexing does not increase
  web API usage. Search still requires exact uppercase `YA` per
  provider, unless an existing cache already covers the query.
- No background scheduler runs. No source deletes or semantic
  deduplication occur. Source freshness/expiry labels are retained.
- The vector index currently scans at most 4,096 stored embeddings
  per query; scaling to large knowledge libraries may later require
  approximate nearest neighbor indexing.

**Expected test count:** v5.8.1 Windows-verified baseline
**325 tests**, plus **22 new tests**, target **347 tests**.
The full Windows test count is pending user verification.

## Next stages

- Fact extraction and separate fact/evidence schema, with source links.
- Duplicate/contradictory claim detection with human-review controls.
- Provenance-aware consolidation, reversible history and retention.
- Optional idle consolidation with resource limits.
- Adaptive multi-model routing for harder reasoning tasks.

None of these later stages are implemented in v5.9 stage 1.
