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
