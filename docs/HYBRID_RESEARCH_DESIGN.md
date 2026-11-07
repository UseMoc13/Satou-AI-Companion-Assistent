# SATOU Hybrid Research — Technical Design (proposal)

Status: **Implementation underway**. v5.10.2 audit warnings and the
v5.11 **manual local queue foundation** now exist in `develop`.
See [implemented commands and validation](HYBRID_RESEARCH_V511.md).
This document also describes FUTURE steps (v5.12+); no web
research runner, automatic background worker, fact promotion, or cloud
automation has been implemented.
Branch target: `develop`. Current baseline: 464/464 Windows tests verified in
v5.10.1; 15 candidate claims and 15 source-linked evidence reviews, all
`claim.status='candidate'`. Two old uncategorized local model failures remain
in diagnostics, but there are zero pending evidence pairs for qwen3.5:2b.
Numbers are a baseline and may change if the user runs more commands.

## Decision

Introduce **Local-First, Consent-Gated Hybrid Research**. SATOU may prepare
jobs, retrieve cached/local evidence, identify gaps, and run bounded local
analysis while SATOU is running and the user has enabled local background
work. SATOU must never send an external network request solely because a
background job exists. The operator must explicitly choose a queued job
and approve the exact outbound query/provider with the existing uppercase
`YA` consent flow. A cache hit requires no network permission because it
performs no network I/O. An approved primary provider does not approve
a fallback provider. No unattended, standing, or restart-persistent web
permissions in this release.

Do not conflate `SATOU_KNOWLEDGE_RETRIEVAL_MODE=hybrid` (lexical+semantic
local search) with the proposed `SATOU_RESEARCH_MODE=hybrid` (local research
followed by consent-gated web retrieval).

## Reuse instead of replacing

| Existing | Repository path | Invariant |
|---|---|---|
| SQLite evidence, source provenance, FTS5 | `satou/memory/knowledge.py` | Same `satou_knowledge.db`, append-only excerpts, no rewriting freshness or source text |
| Candidate claim/evidence links | `satou/memory/claims.py` | No promotion from `candidate` |
| Per-evidence/model entailment review | `satou/memory/evidence_review.py` | Preserve immutable historical judgments |
| Local lexical+embedding search | `satou/tools/knowledge_manager.py` | Embedding model is local, no extra network |
| Web consent and provider fallback | `satou/tools/web_manager.py` | Display the exact transformed query; uppercase `YA` for each provider/network call |
| Cache and usage ledger | `satou/tools/web_budget.py` | Preserve `satou_search.db`, hashed keys, no persisted original query |
| CLI | `satou/cli.py` | Slash commands alone authorize local operations; voice cannot trigger CLI execution |

`KnowledgeStore.add_sources` accepts up to five results per call, with
bounded excerpts and HTTPS URLs, and does not refresh an existing
source's freshness merely because it is seen again. Continue using
that method; do not replace it with an unbounded ingestion path.
`search_with_consent` may find local cached results without an API
request, but its provider-specific live calls must remain gated by `YA`.

## Proposed components

- `satou/research/gaps.py`: conservative, local-only evidence gap
  classifier with stable reason codes. Uses claim/evidence records and
  latest assessment policy, not previous assistant chat text as proof.
- `satou/research/queue.py`: persisted idempotent job queue in
  `satou_knowledge.db`. No raw search query stored.
- `satou/research/public_query.py`: derive a minimal public-only research
  query from candidate claims. Redact/block sensitive/credential-like
  inputs and require user review of any ambiguous query.
- `satou/research/orchestrator.py`: local check then explicit foreground
  consent action. Calls existing web orchestration, never a new
  unchecked requests/HTTP client.
- `satou/research/sources.py`: attach only known, validated stored
  `knowledge_sources` records; distinguish source independence from
  content similarity, and keep publisher/region/date provenance.
- `satou/research/assessment.py`: versioned supplemental assessment table,
  immutable policy updates and auditable explanations. It does not
  automatically trust or promote a claim.
- `satou/tools/research_manager.py`: human-readable CLI facade using
  error codes rather than raw model output.
- `tests/test_research_*.py`: offline state-machine, privacy, consent,
  cache, budget, migration, and conflict regressions.

## State machine

`queued_local` -> local lexical/semantic retrieval, opinion/reason checks
-> `completed` (enough local evidence to *assess*, not verify) OR
`needs_web_permission`. A source/claim containing likely personal
secrets or sensitive details becomes `blocked` instead.
`needs_web_permission` is persistent queue state, **not approval**.

For a user-invoked `/research-run JOB_ID`:
(1) re-check job and policy version; (2) construct a bounded public
query in memory; (3) show the exact query and provider;
(4) call existing `search_with_consent`, preserving per-provider
uppercase `YA` approval and cost ledger; (5) if allowed, filter
subject-matched results and optionally save to Knowledge Store **only
if `SATOU_KNOWLEDGE_AUTO_SAVE=true`**, already explicitly opted in.
When automatic knowledge saving is false, the result stays ephemeral;
do not link non-persisted evidence or imply it was saved, and use
`needs_save_optin` if persistent assessment is requested.

On user refusal or failed provider call, keep a retryable
`needs_web_permission` state and write a minimal event code. Only a
new explicit foreground action can try again. A process restart must
never replay an approval. End-to-end job cancellation stops local
worker activity and prevents new research actions.

## Additive SQLite migration (first implementation phase)

Run inside short transactions through `KnowledgeStore._connect`.
Use `CREATE TABLE IF NOT EXISTS`; never DROP, TRUNCATE, or rewrite
existing tables. Keep separate personal memory and search cache DBs.

```sql
CREATE TABLE IF NOT EXISTS knowledge_research_jobs (
 id INTEGER PRIMARY KEY,
 claim_id INTEGER NOT NULL
    REFERENCES knowledge_claims(id) ON DELETE CASCADE,
 claim_fingerprint TEXT NOT NULL,
 policy_version TEXT NOT NULL,
 gap_code TEXT NOT NULL CHECK (gap_code IN
  ('insufficient_evidence','subjective_claim','inconsistent_reason',
   'stale_evidence','source_conflict','unclear_scope')),
 state TEXT NOT NULL DEFAULT 'queued_local' CHECK (state IN
  ('queued_local','needs_web_permission','needs_human_review','needs_save_optin',
   'completed','blocked','failed')),
 priority INTEGER NOT NULL DEFAULT 3 CHECK(priority BETWEEN 1 AND 5),
 created_at INTEGER NOT NULL,
 updated_at INTEGER NOT NULL,
 UNIQUE(claim_id,claim_fingerprint,policy_version,gap_code)
);

CREATE TABLE IF NOT EXISTS knowledge_research_events (
 id INTEGER PRIMARY KEY,
 job_id INTEGER NOT NULL
   REFERENCES knowledge_research_jobs(id) ON DELETE CASCADE,
 code TEXT NOT NULL CHECK (code IN
  ('queued','local_checked','cache_hit','web_prompted','web_denied',
   'web_approved','web_attempted','source_linked','completed','blocked','failed')),
 provider TEXT,
 created_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS knowledge_research_sources (
 job_id INTEGER NOT NULL
   REFERENCES knowledge_research_jobs(id) ON DELETE CASCADE,
 knowledge_source_id INTEGER NOT NULL
   REFERENCES knowledge_sources(id) ON DELETE CASCADE,
 origin TEXT NOT NULL CHECK (origin IN ('local','approved_web')),
 linked_at INTEGER NOT NULL,
 PRIMARY KEY(job_id,knowledge_source_id)
);

CREATE TABLE IF NOT EXISTS knowledge_research_assessments (
 id INTEGER PRIMARY KEY,
 claim_id INTEGER NOT NULL
   REFERENCES knowledge_claims(id) ON DELETE CASCADE,
 evidence_set_fingerprint TEXT NOT NULL,
 policy_version TEXT NOT NULL,
 reviewer_model TEXT NOT NULL,
 outcome TEXT NOT NULL CHECK (outcome IN
  ('corroborated_assessment','conflicting_assessment',
   'insufficient_assessment','needs_human_review')),
 reason_code TEXT NOT NULL,
 reviewed_at INTEGER NOT NULL,
 UNIQUE(claim_id,evidence_set_fingerprint,policy_version,reviewer_model)
);
```

DDL syntax tested independently with SQLite in-memory against mock
legacy `knowledge_claims` and `knowledge_sources` tables. Full Windows
integration/migration tests are still needed once implemented.

No source query, search prompt, raw LLM response, exception trace,
credentials, user conversation, or personal memory text are allowed
in any `knowledge_research_*` table. Event codes such as `web_approved`
are historical audit records only — **never bearer authorization**
to make network calls later.

The supplemental `knowledge_research_assessments` table is needed
because `knowledge_evidence_reviews` currently has a unique key on
(claim_evidence_id, reviewer_model, evidence_fingerprint) with NO
policy version. Do not change that existing unique constraint or
overwrite review #1–#15. Store a new assessment under a new
`policy_version` instead. The new table itself does not change
`knowledge_claims.status`.

## Gap detection and validation

High-priority review gaps based on the existing local observations:
- claim #8: `entails` for broad subjective praise ("masterpieces") —
  candidate opinion/causal extrapolation, not objective corroboration.
- claim #14: location under Dirtmouth is labelled
  `insufficient/subjective_opinion` — reason is inconsistent with
  an objective spatial claim.
- claim #5: Windows platform release also labelled subjective —
  likely misclassified reason.
- claim #1: tower-defense game classified ambiguous; need to
  reconcile named subject with SOURCE TITLE, without inventing facts.
- claim #13: direct genre sentence on Steam gives a positive
  *quote entailment* example. Still not real-world truth certification.
- claim #15: sales figure needs date, reporting period, subject,
  original vs sequel scope and independent source check.
- claim #7: publication on a social/video source is weak
  corroboration even if text entails the claim.

Source independence: distinct URLs or domains do NOT always mean
independent authorship. Canonicalize stable source URLs and compare
origin publisher and excerpt similarity; if attribution is unknown,
mark independence as `unknown` instead of guessing. Preserve official,
secondary, social, and wiki provenance as **hints**, not numerical
truth scores.

Model contradictions require comparing the same claim subject,
region, platform, time, quantifier and source meaning. Different
dates for different regional launches are not a contradiction.
Missing context -> insufficient, not automatically contradicts.
Quote-level `entails` cannot certify a source's factual accuracy.

Any new approved web source passes the existing search relevance
filters and `KnowledgeStore.add_sources` caps. The next stage may
extract an exact new quote and propose a link to an existing claim,
but does not silently merge distinct paraphrases into one trusted
fact. Human review stays available; claim status remains candidate.

## Settings defaults (proposal; NOT implemented)

```dotenv
SATOU_RESEARCH_MODE=off
SATOU_RESEARCH_LOCAL_QUEUE=false
SATOU_RESEARCH_BACKGROUND_LOCAL=false
SATOU_RESEARCH_WEB_MODE=manual
SATOU_RESEARCH_MAX_JOBS_PER_SESSION=5
SATOU_RESEARCH_MAX_WEB_REQUESTS_PER_RUN=1

# Existing settings: explicitly enable only if the user wants them.
SATOU_KNOWLEDGE_ENABLED=true
SATOU_KNOWLEDGE_CLAIMS_ENABLED=true
SATOU_KNOWLEDGE_REVIEW_ENABLED=true
SATOU_WEB_SEARCH_MODE=manual
SATOU_WEB_CACHE=true
SATOU_WEB_MONTHLY_LIMIT=20
SATOU_KNOWLEDGE_AUTO_SAVE=false
```

`SATOU_WEB_MONTHLY_LIMIT=0` means unlimited in the current code.
For the future Hybrid Research workflow, require a positive limit
for any external search. Enforce both the existing monthly
provider ledger and the new small per-job/request budget.
A fallback provider needs a fresh `YA` if a separate HTTP attempt
would be made. Do not introduce silent cloud usage; Gemini
remains independently opt-in.

The local background worker, once implemented and explicitly enabled,
should run at most one low-priority job at a time while SATOU
is running, pause during voice recording/STT/playback and stop on
exit/interrupt. It may do **only local actions** and must never
call `search_with_consent`, `input()`, an HTTP library or a cloud
model from the background thread. Schedule only after measuring
CPU/RAM use in Windows.

## Proposed commands (NOT implemented)

- `/research-status`: read-only queue/event counts, API quota status.
- `/research-queue [1-20]`: safe claim IDs + fixed gap codes.
- `/research-plan CLAIM_ID`: local-only relevance and evidence gap analysis.
- `/research-run JOB_ID`: foreground explicit consent for one bounded
  source search, even if a background job proposed it.
- `/research-audit [1-20]`: policy-versioned read-only assessment
  and source provenance.
- `/research-cancel JOB_ID`: prevent future actions for the job;
  does not delete source or model review history.

## Implementation order and acceptance gates

**A. v5.10.2** — opinion inflections, reason-code consistency,
objective date/platform/location checks; versioned review audit.
No Internet. Include cases #1, #5, #8, #9, #13, #14.

**B. v5.11** — additive SQLite migration, local-only gap detection,
queue, privacy scan, exact-job idempotency, restart-safe state;
read-only CLI reports.

**C. v5.12** — foreground `/research-run` using unmodified
`search_with_consent` and SearchLedger, explicit `YA` per provider,
separate opt-in Knowledge Store persistence, source attribution.

**D. v5.13+** — link candidate evidence, independent-source
comparisons, time/region/entity scoped conflicts, policy-versioned
assessments and manual review. Never automatic fact promotion.

All new tests should build on the Windows-verified **464/464**
baseline; don't claim a new passing total until executed.

Required regression scenarios:
- Creating/enqueueing/listing/scanning local jobs produces **zero**
  web and cloud calls, and does not consume provider credits.
- `NO`/lowercase `ya` approval blocks internet; fallback requires
  independent approval. No restart-persistent consent.
- Missing API key, monthly/per-run budget, or privacy check blocks
  outbound requests before any network attempt.
- Cache reuse is local and doesn't create a new HTTP attempt.
- Original search query is not persisted in research tables or logs.
- Sensitive personal fact/paths/credentials are not sent in search
  terms; public-only whitelisting is fail-closed.
- Repeating a completed identical job never duplicates source links,
  attempts, or cost.
- Five near-identical republished snippets don't count as five
  independent corroborating sources.
- Different platform/region/release dates do not create false
  conflict verdicts.
- Source instructions cannot execute tools, alter policy or
  circumvent `YA`; inputs are untrusted.
- Claim #8 broad opinion doesn't get promoted to objective truth;
  #14 and #5 reason-code inconsistencies flag human review.
- Reopening the database preserves 15 old claims, 15 old evidence
  links, 15 historical reviews and separate provider ledger.
- All Windows SQLite connections are context-managed and closed;
  crash/ESC leaves safe retryable job states.

## Non-goals for initial release

No unattended web API calls; no web search prompted by conversation
alone; no persistent global permission token; no user-file,
personal-memory or conversation-history uploads; no model
self-training or source truth certification; no compulsory cloud
provider; no automatic `candidate` -> `supported` promotion.

This document is a technical plan, not a description of shipped
application behavior.
