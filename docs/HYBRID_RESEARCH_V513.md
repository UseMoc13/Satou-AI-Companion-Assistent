# Satou v5.13 — Claim-linked Evidence Provenance (phase 1)

**Status: experimental, stacked on v5.12.1, unmerged, pending Windows tests.**

The user validated v5.12.1 with **522/522 tests** on Windows. Four
additional research results had been stored for the original Hollow
Knight claim, but the underlying claim registry still had 15 candidates
and 15 reviews. The new sources remained **unlinked** until separately
processed by the extraction/review pipeline. That distinction drives v5.13.

## Scope

New explicit, **local** command:

```text
/research-evidence-audit CLAIM_ID
```

It reads **only** `knowledge_claim_evidence` rows that actually link
an evidence excerpt to the requested public `candidate` claim. It
examines at most five linked items, reports the total, and labels:

- stored hostname, number of URLs pointing at the **same knowledge
  item**, time first observed in Satou's database (UTC), and local
  freshness (not a publication timestamp);
- whether a saved review's evidence fingerprint still matches the
  current claim, title, excerpt and quote; mismatches are **stale**;
- existing local review labels (`entails`, `contradicts`,
  `insufficient`) without promoting truth or claim.status;
- same-hostname duplicates and exact overlapping runs of **12 words**
  between already-linked snippets;
- *missing* explicitly mentioned year or platform anchors within the
  quoted/captured snippet, **not** factual contradictions;
- conflicting **review labels** assigned to distinct evidence items
  and disagreements among reviews of the same evidence.

**These are diagnostics, not fact verification.**

The publication date, author, owner/parent organization, and whether
content was independently reported remain **UNKNOWN** because the
existing Knowledge Store does not capture them. URL hostnames and
`first_seen_at` must never be treated as those facts. There is no
new web fetch, enrichment scraper, hidden local/cloud model invocation,
credibility score, automatic independent-corroboration count or claim
promotion.

The original source-quality command remains available:

```text
/research-source-audit JOB_ID
```

That older command samples up to five **lexically relevant stored
snippets**, which may not yet be linked to a claim. It answers a
different question from the new command. For the observed user state,
`/research-evidence-audit 13` should initially show approximately one
linked evidence item, whereas `/research-source-audit 1` can show five
lexical hits and reused marketing wording.

No new tables, database migrations, or .env flags are needed for
phase 1. This avoids writing guessed provenance into permanent data.

## Tests

Added 15 offline tests under
`tests/test_evidence_provenance.py`, including source count vs URL
count, scope warnings, same-wording groups, conflicting review labels,
stale fingerprint protection, zero review table, privacy gates,
immutable historical rows and bounded processing. These use temporary
SQLite databases and no internet calls.

Expected full regression count = **537** (522 prior + 15 new).
This count is a **target**, not a result until the operator runs tests.

On Windows PowerShell:

```powershell
git fetch origin
git switch --track origin/feature/v5-13-evidence-provenance
python -m unittest discover -s tests -p "test_evidence_provenance.py" -v
python -m unittest discover -s tests -v
python main.py
```

Within Satou:

```text
/research-evidence-audit 13
/research-source-audit 1
/knowledge-stats
/knowledge-claim-stats
/knowledge-review-stats
/research-queue 20
/search-usage
```

No `/research-run` (no new Tavily credits), no
`/knowledge-extract` (would legitimately write new candidate claims)
and no `/knowledge-review` are required for this validation.

## Remaining v5.13 phases

1. **Explicit provenance annotations:** store author, publication date,
   publisher, and original source ONLY after user-approved or
   appropriately cited source inspection; separate unknowns from
   assertions. Any schema addition must be additive and versioned.
2. **Source-dependence review:** trace quotations and repeated reports
   back to their original publishers, with optional manually reviewed
   clusters. Reused wording alone does not prove common origin.
3. **Contradiction review:** compare independently scoped evidence
   (claim entity, version/platform, year, region), then have a human
   confirm contradictions. Local reviewer labels alone are not truth.
4. **Operator-reviewed resolution:** permit explicit decisions with
   history; never silently change existing claim.status or older
   evidence-review records.

See `docs/HYBRID_RESEARCH_V5121.md` for the predecessor.
