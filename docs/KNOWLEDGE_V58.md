# Satou v5.8 — Knowledge Store foundation (stage 1)

Satou's *persistent knowledge* is separate from:

- `satou.db` — personal/companion memory.
- `satou_search.db` — 1-hour-style request cache and provider usage ledger.
- `satou_knowledge.db` — source-linked, persistent web evidence, **not verified facts**.

This is a **generic** foundation: no rules tied to Arknights, ICEY, Hollow
Knight or any particular game. It supports other subjects equally.

## Status and limitations

Implemented:

1. SQLite FTS5 lexical retrieval (no additional API requests).
2. Small, bounded source records (title, URL and ≤550-character web snippet),
   provenance links, timestamps, and 1–365 day freshness configuration.
3. Exact duplicate suppression by normalized snippet content hash. Different
   pages with identical normalized excerpts share one knowledge record with
   multiple source links. An updated excerpt is stored as a separate version.
4. Optional save of **already consented and relevance-filtered** web results.
   Search provider approvals still require exact uppercase `YA`. Saved
   knowledge cannot trigger a new web request.
5. Optional local-Qwen context injection in text and streaming voice paths.
   The system labels this as **untrusted external evidence**, including
   whether it needs verification. It does **not** inject this new knowledge
   into cloud override `!cloud`.
6. `/knowledge-stats` and `/knowledge-search KATA_KUNCI` commands.
   Both operate fully offline.

Not implemented yet: semantic embedding search, LLM fact extraction,
true semantic consolidation, fact conflict resolution, idle processing,
automatic refresh, web page extraction, knowledge deletion UI, and
adaptive routing to a larger reasoning model. These belong to later stages,
and must not be claimed as existing features.

**Freshness is an age marker, not a reliability or publisher verification
score.** Repeating a search against saved/cached evidence does not reset
its freshness. Old records remain stored until a later retention feature
manages them. The FTS5 index only retrieves potentially relevant snippets;
Qwen can still misinterpret or hallucinate.

## Configuration

All v5.8 flags are **false by default**. Add these to your private
`.env` only if you choose to participate:

```dotenv
SATOU_KNOWLEDGE_ENABLED=true
SATOU_KNOWLEDGE_AUTO_SAVE=true
SATOU_KNOWLEDGE_CONTEXT=true
SATOU_KNOWLEDGE_FRESH_DAYS=30

# Existing web search settings; still requires YA
SATOU_WEB_SEARCH_MODE=manual
SATOU_WEB_ROUTER_MODE=smart
SATOU_SEARCH_PROVIDER=tavily
# SATOU_WEB_CACHE=true is separate and optional.
```

- `ENABLED`: allow creating/accessing the separate knowledge database.
- `AUTO_SAVE`: after an authorized successful web search (or its existing
  approved cache), keep filtered source excerpts. No personal chat text,
  raw search query or API key is stored in the knowledge database.
- `CONTEXT`: retrieve up to two lexical matches and pass labelled,
  bounded context to local Qwen. Off by default because source content
  may be inaccurate or include adversarial instructions.
- `FRESH_DAYS`: marks evidence for later verification; does not delete it.

With `ENABLED=false`, reading knowledge stats does **not** create a new DB.
`AUTO_SAVE=false` still allows manual inspection of previously saved
knowledge. `CONTEXT=false` stops new knowledge retrieval being forwarded
to Qwen, but does not erase stored records.

## Commands and tests

```powershell
git switch develop
git pull origin develop
python -m unittest discover -s tests -v
python -m unittest discover -s tests -p "test_knowledge_store.py" -v
python main.py
```

In Satou:

```text
/knowledge-stats
/knowledge-search Arknights
/search-usage
/search-cache
```

**Optional live test:** Enable the three knowledge flags, ask a new
`/research` question, approve Tavily with `YA` only if you want the
network call and potential API charge. Afterwards, `/knowledge-stats`
should show newly stored source entries and `/knowledge-search <topic>`
should find them. The offline search command itself never spends credits.
Ask a related local (non-web) question and inspect whether the context
improves the answer; it is still model-generated, not guaranteed truth.

When testing a cached query, `/search-usage` should not increase on a
cache hit. Repeating a non-cached search may consume credits, so test
the `YA` denial path first.

All new SQLite connections are explicitly closed on Windows. The unit
tests use mock web functions and temporary local DBs; no real API credits
are needed to run them.
