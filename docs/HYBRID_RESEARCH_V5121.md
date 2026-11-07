# SATOU v5.12.1 — Local Source Wording Audit (experimental)

Status: **feature branch**, not merged to develop. This change builds on
v5.12 (514/514 tests already confirmed on Windows by the operator).
Adds **8 new offline tests**, bringing the expected total to **522**
until verified again on Windows.

## Motivation

On a real Tavily research run for claim #13 (Hollow Knight as a
"classically styled 2D action adventure"), four sites returned near
identical marketing descriptions: MobyGames, Steam, Walmart and Nintendo.
Four URL results are not four independent confirmations.
As a consequence, Satou must not promote candidate claims from link counts
or from the superficial appearance of agreement.

## Changes

- `satou/research/source_quality.py` compares at most five normalized,
  bounded excerpts and reports whether **12 consecutive words** are
  repeated between two snippets. This is a possible *reused wording*
  signal, not a determination of plagiarism, organizational dependence,
  source credibility or factual truth.
- Also reports same-hostname duplicates. Different hostnames **do not**
  imply independent publishers, and a lack of detected copied wording
  **does not** imply independence.
- `/research-source-audit JOB_ID` reads up to five already-saved
  **lexically retrieved** knowledge snippets. It is strictly local,
  does not call an LLM or internet search and does not persist an
  assessment. These are candidate matches to the claim, **not**
  already-linked corroborating evidence.
- An explicit `/research-run JOB_ID` now prints the same wording audit
  on its returned snippets, after the usual YA consent gate, without any
  additional network calls.
- Fixed outdated v5.11 CLI copy in `/research-status` and
  `/research-local` that incorrectly described the web runner as not
  implemented. The web runner is still manually invoked and gated.
- No changes to database schema, claim.status, the 15 historical
  evidence reviews, the API budget, search cache or existing opt-in flags.

## User's current baseline

```text
Knowledge: 14 items / 14 source links
Embedding index: 10 indexed / 4 pending
Claims: 15, evidence links: 15
Extraction: 9 processed / 5 pending
Evidence Reviews: 15, pending: 0
Queue: job #1, claim #13, needs_web_permission
Tavily usage: 13 requests; SerpApi: 2
```

These are observed values before the patch. Running
`/research-source-audit 1` must **not** change any of them.

## Validation on Windows

```powershell
git switch feature/v5-12-consent-research
git pull --ff-only
python -m unittest discover -s tests -p "test_source_quality.py" -v
python -m unittest discover -s tests -p "test_research_run.py" -v
python -m unittest discover -s tests -p "test_research_queue.py" -v
python -m unittest discover -s tests -v
python main.py
```

At Satou's `Kamu >` prompt:

```text
/research-status
/research-source-audit 1
/knowledge-stats
/knowledge-claim-stats
/knowledge-review-stats
/research-queue 20
/search-usage
```

Expected: `/research-source-audit 1` prints a local-only audit,
possibly showing a group with similar description wording, without
spending credits or creating more knowledge rows. The exact group
membership depends on the top five lexical candidates. It never
marks a claim verified or changes the queue state.

Optional (local manual-only):
```text
/knowledge-index 4
```
This indexes the four pending snippets via local Ollama embedding
model and must not call Tavily or SerpApi.

Do **not** run `/knowledge-extract` solely to test this patch: it
would process the five pending source records and legitimately create
new candidate claims. That is separate behavior.

## Future work

Independent corroboration requires source provenance (publisher,
authorship, publication date, original quotation vs copied promotional
material), entity/time/region scoping and explicit review. This patch
is a conservative diagnostic layer only, not an evidence scoring engine.
