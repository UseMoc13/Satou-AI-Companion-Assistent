# Satou v5.13 — Phase 4: Manual Dependency Review

**State:** experimental draft branch, not merged, Windows regression not yet run.
**Prior validated baseline:** v5.13 phase 3 = 589/589 tests passed.

## Why

Phase 3 found 1 candidate cluster and 10 source pairs based on reused
wording among Source #7, #11, #12, #13, #14. Those are **heuristic
candidate edges, not proof of copying**, nor independent support for
a claim. Phase 4 adds an explicit *human review ledger* to separately
record how an operator currently interprets each individual pair.

Nothing is automatically classified. No model decides a review, and
manual reviews are not statements of verified truth.

## New commands

Available when Knowledge Store is enabled:

\`\`\`text
/dependency-review-stats
/dependency-review-list 20
/dependency-review-show SOURCE_A SOURCE_B 10
\`\`\`

These **read only** and do not send network requests, consume web
credits, create dependency review tables, or ask permission.

To write a decision, first set in your local \`.env\`:

\`\`\`dotenv
SATOU_DEPENDENCY_REVIEW_ENABLED=true
\`\`\`

Restart Satou. The flag is **false by default**. A distinct provenance
annotation flag can remain off. For each manual decision issue:

\`\`\`text
/dependency-review SOURCE_A SOURCE_B DECISION
\`\`\`

Exactly three decisions are accepted:

- \`possible_dependency\` — operator thinks there may be a dependence
  worthy of further inspection. This does NOT mean established.
- \`insufficient_evidence\` — currently insufficient information to
  evaluate whether two publications have a common origin.
- \`rejected_hypothesis\` — operator rejects the *current suspected
  dependence hypothesis*, not proof that two publishers are independent.

Satou displays both Source IDs, detected pair signals, the intended
decision and the next review version. It asks you to type exact
uppercase **YA** on the local CLI. \`TIDAK\`, \`tidak\`, \`ya\`,
\`YA \`, Enter, EOF and Ctrl+C all reject persistence.

## Important data model boundaries

- \`SOURCE_A\` and \`SOURCE_B\` are **saved URL record IDs**, not Claim
  IDs, Evidence IDs or URL indices. The command canonicalizes their
  order internally, so 7/11 and 11/7 are the same pair.
- A *new* review can only be issued for a **direct candidate pair**
  among the most recent 20 source URLs. "Same hostname" alone is not
  a candidate. Merely belonging to the same connected cluster does
  not qualify (e.g. chain A-B-C does not imply edge A-C).
- Saved decisions do **not** change the underlying candidate edges
  or clusters. A \`rejected_hypothesis\` does not remove an edge from
  \`/provenance-clusters\`.
- Each approved revision is appended to a new additive SQLite table
  \`knowledge_source_dependency_reviews\`:
  \`source_a\`, \`source_b\`, \`version\`, \`decision\`,
  \`reasons_json\` (fixed detector reason names), \`pair_fingerprint\`,
  \`method=manual_unverified\`, \`reviewed_at\`. Unique pair+version.
- Repeating an unchanged, current decision does not prompt or create
  a new version.
- The preview fingerprint binds the source URL, title, excerpt digest,
  direct pair reasons, and relevant provenance annotation versions.
  Immediately after YA, an SQLite write transaction **rechecks the
  snapshot** and latest review version. If content or metadata changed
  during consent, the write is denied and requires a new preview.
- Old decisions become **stale** if the underlying pair signal/metadata
  changes. The CLI shows them as stale, and a new explicitly approved
  version may be entered. Historical records remain accessible.
- History is append-only **through the application**, not tamperproof.
  As in prior versions, deleting the underlying URL record via raw
  SQLite can trigger foreign-key cascade on review history. There
  is no review deletion command in this release.
- **No writes** to \`knowledge_items\`, \`knowledge_sources\`,
  \`knowledge_claims\`, \`knowledge_claim_evidence\`,
  \`knowledge_evidence_reviews\`, private memory, research job
  queue or web usage ledger.

## Windows validation

In PowerShell in your existing Satou directory:

\`\`\`powershell
git fetch origin
git switch --track origin/feature/v5-13-manual-dependency-review
python -m unittest discover -s tests -p "test_dependency_review.py" -v
python -m unittest discover -s tests -v
python main.py
\`\`\`

Inside Satou (read-only checks):

\`\`\`text
/dependency-review-stats
/dependency-review-list 20
/dependency-review-show 7 11
/provenance-clusters 20
/provenance-stats
/knowledge-stats
/knowledge-claim-stats
/knowledge-review-stats
/search-usage
\`\`\`

With the last reported local data, the candidate count is expected to
be 10 pairs, reviewed pairs 0, revisions 0. Historical counts were
14 source URLs, 15 candidate claims, 15 evidence reviews, and 14 indexed
knowledge items. Web usage was Tavily 13 / SerpApi 2 HTTP attempts.
The new read commands must not change these counts.

**Permission denial test (safe):** Set
\`SATOU_DEPENDENCY_REVIEW_ENABLED=true\` in \`.env\`, restart,
then issue:

\`\`\`text
/dependency-review 7 11 insufficient_evidence
\`\`\`

Type \`TIDAK\` at the confirmation prompt. Then check:

\`\`\`text
/dependency-review-stats
/dependency-review-show 7 11
\`\`\`

Expected: 0 reviewed pairs, 0 revisions, no stored decision.

**Do not** type YA with test data unless you intentionally want to
create a real manual review. The unit tests already cover approved
writes using isolated temporary SQLite databases.

The expected regression target is **619 tests** (589 previous + 30
new synthetic tests). This is **not yet a confirmed test result**.

## Future improvement

An optional explicit operator-reviewed exception report could summarize
manual decisions across the candidate graph, with an audit timeline
for source provenance and relationships. It should continue to avoid
claim promotion and never infer publisher independence automatically.
