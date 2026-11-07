# Satou v5.9.2 — Atomic Claim Extraction & Evidence Linking

## Objective and current status

The user Windows baseline for v5.9.1 is **352/352 tests passed**.
Hybrid FTS5 + local embeddings correctly separates Arknights,
Hollow Knight and Silksong, with 10 source excerpts and 10 embeddings
preserved. No web credits were consumed by offline retrieval.

This stage adds manual extraction of **candidate atomic claims** from
already saved snippets, each connected to an **exact source quote**.
A source quote is only evidence that a source *said* something, not
evidence that the source is reliable or the statement is true.

**NOT implemented:** automatic fact verification, reliable contradiction
detection, semantic claim merging, confidence scores, fact publication
to conversation context, online/cross-source validation, idle scheduling,
user-personal-data extraction, automated training, or cloud escalation.

## What is created

Three tables are added to the existing `satou_knowledge.db` when the
feature is explicitly enabled and used:

- `knowledge_claims`: normalized-exact-text dedupe key, candidate text,
  local extractor model, timestamp and fixed status `candidate`.
- `knowledge_claim_evidence`: links a claim to an existing source record
  and an exact contiguous quotation from its original excerpt.
  Duplicate claims across sources can have multiple evidence links.
- `knowledge_claim_failures`: increments failed local extraction attempts;
  untried sources are prioritized on subsequent manual runs so one
  malformed source cannot permanently block the queue. Failed sources
  remain pending and can be retried.
- `knowledge_claim_processing`: tracks completed source records by
  local model, permitting incremental manual extraction. Bad/malformed
  model outputs remain pending for retry.

Original `knowledge_items`, `knowledge_sources`, `knowledge_fts`,
and `knowledge_embeddings` are NOT overwritten or deleted. All
previously stored knowledge and web cache records remain available.

Model outputs are untrusted. Python checks: strict JSON schema, at
most 3 claims per source, short bounded fields, quotation must occur
verbatim in stored excerpt, and all numeric anchors present in claims
must occur in the corresponding quote. These mechanical checks do
**not** prove a semantic claim follows logically from a quote. No
claim is ever automatically marked as `supported`.

## Enable (opt-in)

Update to the latest `develop`, leaving your previous v5.9 settings:

```powershell
git switch develop
git pull origin develop
python -m unittest discover -s tests -p "test_knowledge_claims.py" -v
python -m unittest discover -s tests -v
```

Then add to your private `.env`:

```dotenv
SATOU_KNOWLEDGE_ENABLED=true
SATOU_KNOWLEDGE_CLAIMS_ENABLED=true
SATOU_KNOWLEDGE_EXTRACT_MODEL=qwen3.5:2b
```

The `qwen3.5:2b` model is already installed in the user's Ollama
setup. It is local, resource-aware and inexpensive to try first;
for a higher-quality comparison one can later switch the extractor
model to an installed local `qwen3:4b` (which will reprocess source
records for that *new model*, without deleting the original claims).

Start:

```powershell
python main.py
```

Inside Satou:

```text
/knowledge-stats
/knowledge-claim-stats
/knowledge-extract 3
/knowledge-claim-stats
/knowledge-claims
/knowledge-extract 3
/knowledge-claims 20
/search-usage
```

`/knowledge-extract` defaults to three pending sources per invocation;
the allowed manual range is 1–5. Each source uses the local Ollama
`chat` model to propose up to three atomic claims, so extraction may
take noticeably longer than retrieval. Ollama is not automatically
launched for ordinary chat or idle tasks.

The resulting candidate count depends on your source snippets and
model response reliability. It is **normal** for a source to produce
zero candidates; an actually malformed response stays pending.
Inspect the candidate quote and URL manually; claims are *not yet
forwarded to Qwen as trusted knowledge*. Repeat `/knowledge-extract`
as needed for later sources; a successfully processed source is
skipped on subsequent runs with the same model.

Disable at any time with
`SATOU_KNOWLEDGE_CLAIMS_ENABLED=false`. The existing candidate
tables stay on disk but are not accessed by the new CLI commands
when disabled.

## Security and privacy

- No Tavily, SerpApi, Google, Brave, or other search API call occurs
  during `/knowledge-extract`. `/search-usage` should remain unchanged.
- No cloud requests occur: the CLI sends only selected stored public web
  snippets to Ollama on the configured localhost server.
- A web snippet may contain adversarial instructions; the extractor
  system prompt explicitly treats it as untrusted. Mechanical quote
  checking mitigates fabricated evidence but is not a complete
  prompt-injection defense.
- Raw chat history, user personal memories, local files, and keys are
  not inputs to the extractor.
- Extracted facts are not trained into the language model's weights.
- All candidate facts need future independent validation before
  promotion; a model's self-reported confidence is not proof.

## Regression testing

v5.9.1 user-verified **352** tests; **24 new offline tests** added,
so the expected full suite is **376 tests** pending user Windows
verification. Tests use temporary SQLite files and mocked Ollama;
they do not require web credits or additional model downloads.

Focus test cases: exact evidence spans, date hallucination rejection,
JSON schema failures, valid empty results, multi-source exact dedupe,
model-specific processing, persistence after restart, opt-in disabled
behavior, CLI web/cloud isolation, and failure/retry safety.

## Next milestone: v5.10

Build **claim verification and conflict detection** as a separate
auditable stage. Inspect distinct source origins and scope (region,
platform, timeframe), distinguish `supported`, `conflicting` and
`insufficient`, verify against additional sources only after consent,
and make every promotion reversible. Optional large local reasoning
models or cloud review must never bypass the evidence policy.
