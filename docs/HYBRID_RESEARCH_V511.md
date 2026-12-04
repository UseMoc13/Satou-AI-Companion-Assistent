# SATOU v5.10.2 + v5.11 Foundation — Quality Guard & Local Research Queue

Status: **implemented on develop, Windows validation pending**.
Previously verified baseline: **464/464 unittest cases**.
New tests: **16** in `tests/test_review_quality.py` and **21** in
`tests/test_research_queue.py`. Expected full-suite target: **501**
(unverified until the user runs it).

## Purpose

SATOU can now (a) audit the quality of existing evidence-review
decisions using conservative local rules and (b) queue source-gap
research *without* initiating internet searches. User permissions,
personal memory, search ledger and historical claims/reviews are not
changed by these features.

Historical baseline in real local data: 10 unique stored web snippets,
10 embeddings, 15 candidate claims and evidence links, 15 completed
Evidence Reviews, zero pending, 6 model-assessed `entails` and 9
`insufficient`. Source extraction still has 1 pending source;
2 prior failures remain `legacy_unknown`. These are NOT verified
real-world facts. No database should be manually deleted or recreated.

## Changes

### A. v5.10.2 — Semantic Quality Guard

New `satou/memory/review_quality.py`:
- New SQLite `knowledge_review_quality` table with immutable
  `(review_id, policy_version)` record and fingerprint of original
  evidence. Original `knowledge_evidence_reviews` table, claim
  status, source snippets and embeddings are never updated.
- `/knowledge-quality-scan [1-20]` explicitly inspects up to 20 most
  recent legacy reviews, recording safe fixed warning identifiers.
- `/knowledge-quality-audit [1-20]` prints read-only warning codes
  and original verdict/reason IDs, with no quote or raw LLM output.
- Policy: `review-quality-v1`. A future policy change must use a new
  version/record, never silently overwrite these warnings.

Known expected flags:
- #8 (`masterpieces`): `subjective_as_objective` on model `entails`.
- #5 (Windows release) and #14 (Dirtmouth location):
  `objective_labelled_opinion` when model says subjective opinion.
- #15 (15 million sales): `numeric_needs_corroboration`;
  a date/subject/scope check remains necessary before corroboration.
- #13 (Steam directly states 2D action adventure) may return
  `no_obvious_issue`. That is **NOT** an endorsement of source truth.

This is a deterministic *quality warning*, NOT model retraining,
re-evaluation of entailment truth, or automatic claim promotion.
Warned reviews remain historically present and unchanged.

### B. v5.11 (local-only foundation) — Gap Queue

New `satou/research/queue.py` and `satou/tools/research_manager.py`:
- Two additive SQLite tables:
  `knowledge_research_jobs`, `knowledge_research_events`.
- Queue metadata only: claim ID, hash, policy, gap code, state,
  priority and timestamps. No query, response, API key or user
  conversation text is stored in the new tables.
- `/research-plan CLAIM_ID` reads the existing local FTS5 index,
  calculates a conservative gap reason and lists relevant local
  source titles. It does **not** consult external sites.
- `/research-enqueue CLAIM_ID` idempotently adds a gap job.
- `/research-local JOB_ID` rechecks claim version, privacy hints and
  existing SQLite evidence; sets `needs_human_review` for opinion/reason inconsistencies,
  or `needs_web_permission` for missing corroborating sources.
  Neither state grants permission or dispatches any HTTP request.
- `/research-queue [1-20]` / `/research-status` show local metadata.
- `/research-cancel JOB_ID` irreversibly cancels the current job
  without deleting old claim/evidence/review rows.
- `/research-run JOB_ID` deliberately responds "not implemented".
  User consent/internet orchestration will come in v5.12 only.

Gap reasons supported:
`insufficient_evidence`, `subjective_claim`,
`inconsistent_reason`, `stale_evidence`, `source_conflict`,
`unclear_scope`. Initial heuristics return the most conservative
specific reason; `source_conflict` is only reserved for future scoped
multi-source detection, not automatically generated today.
A source's apparent relevance, many links, or `entails` result
is never treated as truth/corroboration.

Privacy screening rejects obvious email, credentials, long
identifiers and Windows user paths before a job is queued; this is
only a defense-in-depth scan, NOT a guarantee for future web
query construction. No web search path is currently connected,
even if privacy screening misses a sensitive string.

## Settings

For existing user-selected Hybrid mode in private `.env`:

```dotenv
SATOU_RESEARCH_MODE=hybrid
SATOU_RESEARCH_LOCAL_QUEUE=true

# These are reserved for later phases; no worker/web auto run yet:
SATOU_RESEARCH_BACKGROUND_LOCAL=false
SATOU_RESEARCH_WEB_MODE=manual
SATOU_RESEARCH_MAX_JOBS_PER_SESSION=5
SATOU_RESEARCH_MAX_WEB_REQUESTS_PER_RUN=1

SATOU_KNOWLEDGE_ENABLED=true
SATOU_KNOWLEDGE_CLAIMS_ENABLED=true
SATOU_KNOWLEDGE_REVIEW_ENABLED=true

# Existing consent policy, enforced independently:
SATOU_WEB_SEARCH_MODE=manual
SATOU_WEB_CACHE=true
SATOU_WEB_MONTHLY_LIMIT=20
SATOU_KNOWLEDGE_AUTO_SAVE=false
```

Default research mode and local queue are OFF in `.env.example`,
so new installs will not run research without opt-in.
Config `SATOU_RESEARCH_BACKGROUND_LOCAL=true` currently does NOT
start a thread, daemon, or scheduler. No feature will secretly
spend Tavily/SerpApi credits or send data to Gemini.

## Windows validation

```powershell
git switch develop
git pull origin develop
python -m unittest discover -s tests -p "test_review_quality.py" -v
python -m unittest discover -s tests -p "test_research_queue.py" -v
python -m unittest discover -s tests -v
python main.py
```

Inside SATOU, in order:

```text
/knowledge-claim-stats
/knowledge-review-stats
/knowledge-quality-scan 20
/knowledge-quality-audit 20
/research-status
/research-plan 8
/research-enqueue 8
/research-queue 20
/research-local 1
/research-status
/research-run 1
/search-usage
```

**Important:** the new job ID is returned by `/research-enqueue`;
use that number in `/research-local` instead of assuming job #1
on a nonempty database. A user may substitute claims #5 or #14.

Expected safety properties:
- Original claim count still 15 and review count still 15;
  all statuses remain `candidate`.
- New quality scan inserts one policy warning per observed historical
  review; a second scan is idempotent.
- Job enqueue may add a queue row; repeating it does not duplicate
  events or a job for the same claim version/policy/gap.
- Local job can move to `needs_human_review` (e.g. #8/#14)
  or `needs_web_permission` (missing independent source), with zero HTTP.
- `/research-run` never calls Tavily/SerpApi, no matter the setting.
- `/search-usage` should stay at previous observed 12 Tavily and
  2 SerpApi attempts, barring unrelated manual searches.
- Original `satou_knowledge.db` tables and `satou_search.db` remain.
- Error messages do not show API key or raw model output.

## Next implementation step: v5.12

Add an explicit foreground action for **one approved public-only
research query at a time**. It must reuse the existing
`search_with_consent()` exactly, prompt uppercase `YA` per
provider before any HTTP request, preserve ledger per-provider
monthly limits, and never treat job state as internet permission.
Separate opt-in needed for source persistence; cache hits do
not spend credits. Only after successful Windows safety tests
should local background scheduling be considered.

**No autonomous internet research is present in this version.**
