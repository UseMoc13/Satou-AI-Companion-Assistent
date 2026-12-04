## v5.9.4 — Extraction Diagnostics & bounded JSON retry

**Last user-verified baseline:** 382/382 Windows unit tests, including
30/30 claim tests, passed in v5.9.3. Live extraction reached
14 candidates, 8/10 source excerpts processed and 2 pending.
A read-only audit flagged four existing candidates with unsupported
or ambiguous factual context. The search usage ledger stayed at
12 Tavily and 2 SerpApi HTTP attempts.

This milestone separates the **reason for an extraction failure**
from the content of the failed response. The new command
`/knowledge-extract-diagnostics` displays aggregate counts only,
never excerpts, model responses, URLs, queries, error traces or keys.

**Categorized terminal failure reasons:**
`invalid_json` (not parseable JSON or empty/oversized output),
`invalid_schema`, `invalid_claim`, `quote_mismatch`,
`unsupported_number`, `ambiguous_reference`,
`unsupported_entity`, `unsupported_qualifier`,
`model_error`, `storage_error` (SQLite failure), and `unknown`. Old failures from v5.9.3
that have no stored reason are reported as `legacy_unknown`;
their original reason is **not** reconstructed or guessed.
Only the fixed reason identifier and a count are stored in
`knowledge_claim_failure_reasons` inside the same existing
SQLite Knowledge database. No old rows, source snippets, embeddings,
candidate claims, audit statuses or URLs are rewritten or purged.

For a **manually invoked** `/knowledge-extract`, one extra local
Ollama request is allowed when the **first** attempt returned
`invalid_json` or `invalid_schema`. The retry receives only the
same bounded source title and snippet plus format-specific
instructions; it **never** includes the previous malformed raw
model output. A second invalid response is retained as a failure,
no third attempt occurs, and the source remains pending.
Failures caused by fabricated evidence, unsupported named details,
date mismatch or a model runtime error **do not** cause extra
retries. No outside API search, automatic cloud model fallback,
background scheduling or model downloads occur.

The format retry is enabled by default **only within explicitly
requested extraction**. Disable it with:

```dotenv
SATOU_KNOWLEDGE_EXTRACT_FORMAT_RETRY=false
```

A failed batch reports safe codes and retry counts; the persistent
diagnostics command is read-only for counters. The candidate
`/knowledge-claim-audit` remains a separate, read-only heuristic
quality review, NOT a fact verifier. All claims remain
`candidate`, including legacy claims not flagged by the audit.

**New tests:** 24 offline regressions in
`tests/test_knowledge_diagnostics.py`. Expected **406 tests**
(382 Windows-verified baseline + 24 new), pending the new Windows
run. Existing v5.9.3 tests remain.

### Windows commands

```powershell
git switch develop
git pull origin develop
python -m unittest discover -s tests -p "test_knowledge_diagnostics.py" -v
python -m unittest discover -s tests -p "test_knowledge_claims.py" -v
python -m unittest discover -s tests -v
python main.py
```

Within Satou:

```text
/knowledge-claim-stats
/knowledge-extract-diagnostics
/knowledge-extract 2
/knowledge-extract-diagnostics
/knowledge-claim-stats
/knowledge-claim-audit 20
/search-usage
```

**What to inspect:** before new extraction, previous failure attempts
may be labeled `legacy_unknown`; after an unsuccessful new batch,
specific reasons should appear. `format_retries` counts extra
local model requests, not new source records or web API calls.
Do not expect previously processed excerpts to be re-extracted,
and do not expect 100% extraction success with Qwen3.5:2B.
After a successful batch, processed and candidate counts may grow,
but the 10 original source snippets, 10 embeddings, and any
pre-existing claims must remain intact. No Tavily/SerpApi credits
should increase.

### Next milestone — v5.10

A distinct, reviewed **Evidence Entailment & Conflict Detection**
engine will compare the meaning of a claim against an exact source
quote, distinguish insufficient support and source conflict,
consider region/time/platform context and retain reversible audit
history. It must never automatically promote source quotations
to verified truth. Cloud review, if added, will be optional and
requires separate consent. The v5.9.4 reason codes are diagnostics,
**not** scores of truth or source credibility.

## v5.9.3 — Extraction quality guard and non-destructive audit

The user verified **24/24 claim tests** and the **376/376 full
Windows suite**. In a live `qwen3.5:2b` run, the first three stored
source excerpts yielded six candidate claims, but later extraction
batches produced two or more failed responses. Eight candidates were
present after five sources had been processed. No Tavily/SerpApi
credits were consumed.

**Live quality issue:** a candidate about Arknights celebration
events combined a Global schedule, a specific event name and CN
timing, despite its evidence quote mentioning only the Global
schedule. Other candidates used context-dependent wording such as
"Permainan ini", "first" and "tahun yang sama".

The latest fix adds generic conservative source-anchor checks:
- A candidate with deictic/relative subject or time references is
  rejected in favor of a standalone claim.
- Newly mentioned quoted event/product names, uppercase acronyms
  (including region identifiers), named terms and ordinal/time
  qualifiers must be present in the source excerpt's chosen quotation
  and/or title as appropriate; invented dates still fail existing
  numeric checks.
- The extractor prompt demands a source-anchored standalone subject,
  emphasizes truncated snippets and prohibits expanding names,
  ordering or release-region contexts beyond the quote.
- Manual **`/knowledge-claim-audit [1-20]`** checks *previously
  stored candidates* using the new heuristics and prints candidates
  that need inspection. This command is **read-only**: it does not
  erase, rewrite, reverify or reclassify legacy claims.
- Candidate claims never become trusted facts automatically. This
  remains a heuristic; linguistic paraphrases or incorrect original
  sources can still be wrong. False rejections are possible, and the
  Qwen 2B model's output reliability is unchanged. Try 4B only if
  already installed and needed; changing the configured extractor
  model indexes the pending processing ledger separately.

**Six extra offline regressions** cover unsupported names/regions,
missing ordinals, ambiguous subjects, relative dates and read-only
audit controls. Expected full suite: **382 tests** (376 Windows
baseline + 6), pending fresh Windows verification.

Recommended checks:

```powershell
git switch develop
git pull origin develop
python -m unittest discover -s tests -p "test_knowledge_claims.py" -v
python -m unittest discover -s tests -v
python main.py
```

Then inside Satou:

```text
/knowledge-claim-stats
/knowledge-claim-audit
/knowledge-claims 20
/knowledge-extract 3
/knowledge-claim-audit 20
/knowledge-claim-stats
/search-usage
```

The saved source and embedding totals should remain unchanged.
Existing candidates (including imperfect old ones) are **not
automatically cleaned**; review the audit output. Failed sources
may remain pending for retry. There are no new web requests and no
automatic cloud use.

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
