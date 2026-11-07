# SATOU v5.12 — Foreground Consent-Gated Research (proposed)

Status: **feature branch; automated validation on the Windows development machine pending**.
Base is v5.11 on develop (the previous full-suite target was **501 tests**, not yet
verified). This change adds 13 offline tests and updates one v5.11 assertion.
The **new** full-suite target is 514 tests. Do not treat the target as a passed result.

## Scope

The opt-in CLI command `/research-run JOB_ID` allows **one** public claim
candidate from an already locally checked research job to be sent to
the existing consent-controlled web search implementation.

It does not run in the background. It does not contact Gemini/Ollama,
promote candidate claims, verify factual accuracy, bypass an API budget,
fetch actual web pages, or modify historical evidence reviews.

## Required settings

Retain the local v5.11 settings and the existing web-search consent:

```dotenv
SATOU_RESEARCH_MODE=hybrid
SATOU_RESEARCH_LOCAL_QUEUE=true
SATOU_RESEARCH_WEB_MODE=manual
SATOU_RESEARCH_MAX_WEB_REQUESTS_PER_RUN=1
SATOU_WEB_SEARCH_MODE=manual
SATOU_KNOWLEDGE_ENABLED=true
SATOU_KNOWLEDGE_CLAIMS_ENABLED=true
SATOU_KNOWLEDGE_AUTO_SAVE=false
```

The default research mode remains OFF. Existing provider credentials,
local monthly budget and cache settings remain unchanged. The selected
provider must have a valid API key to make a live request.

## Usage

After `python main.py`, enter the following commands **at Satou's
`Kamu >` prompt, not in Windows PowerShell**:

```text
/research-queue 20
/research-plan 13
/research-enqueue 13
/research-local JOB_ID
/research-run JOB_ID
/research-status
/search-usage
```

Replace `JOB_ID` with the returned job ID. A claim classified as
`needs_human_review` cannot be passed to the web runner.

The public query is made only from the claim itself and is displayed
exactly by `search_with_consent`, with the selected provider. The
operator must type **uppercase `YA`** for a live request. Any other
answer denies the HTTP call. If the result is already in the local
search cache, no new HTTP request or approval prompt is required.
One command never authorizes another command, and queue state does not
count as authorization.

Normal `/search` behavior is unchanged. For `/research-run` only,
the fallback provider is turned OFF on a copy of settings: therefore,
one call cannot spend more than one provider request, even if a
fallback is configured for regular search.

## Data and privacy rules

- The local query builder rejects obvious email addresses, personal
  wording, phone/ID patterns, credentials, file paths, URLs, control
  characters, oversized text and prompt-injection phrases. The filter
  is conservative but **not a perfect sensitive-data detector**.
- Claim version, job cancellation and quality gap are checked before
  consent and re-checked immediately before a live HTTP call.
- Search results are shown without changing the job's
  `needs_web_permission` state; consent is never persisted.
- By default results remain ephemeral. Only the **existing** independent
  `SATOU_KNOWLEDGE_AUTO_SAVE=true` option allows them to pass through
  `maybe_store_web_sources` for bounded local evidence storage.
- No automated claim-to-source binding, entailment judgment or fact
  promotion occurs, even if saving was opted into.
- Private memory databases and historical 15 candidate claims/reviews
  must not be deleted or migrated destructively.

## Windows validation

```powershell
git switch develop
git pull origin develop
git fetch origin feature/v5-12-consent-research
git switch feature/v5-12-consent-research

python -m unittest discover -s tests -p "test_public_query.py" -v
python -m unittest discover -s tests -p "test_research_run.py" -v
python -m unittest discover -s tests -p "test_research_queue.py" -v
python -m unittest discover -s tests -p "test_web_manager.py" -v
python -m unittest discover -s tests -v

python main.py
```

The public-query tests are in `test_research_run.py`; there is no
separate `test_public_query.py`. Expect the first command to find 0
tests, then the second to run the public-query and consent tests.
Full-suite target: **514** (not yet run). Confirm that
`/knowledge-claim-stats`, `/knowledge-review-stats` and `/search-usage`
are unchanged before and after a denied request.

## Deliberate limitations

The first v5.12 slice is **single-request and foreground-only**.
It displays bounded provider snippets; it does not claim that snippet
text establishes independent corroboration. Jobs are not marked
`completed` by an API result. Human review, source independence,
region/time/edition distinctions and auditable assessment belong to
later phases.

There is no unattended permission, background web worker, cloud
fallback, or automatic claim verification.
