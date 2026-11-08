# Satou v5.16 Fase 2.1 — Claim Grounding & Decomposition

**Status:** implemented in a stacked draft branch, **Windows tests pending**.
Validated baseline (v5.16 Fase 2): **887 tests, 883 passed, 4 skipped
(Windows symlink), 0 failures**. This branch adds **51 tests**;
target **938 total**, not yet confirmed.

## Why Phase 2.1 came before online budgets

The real Qwen 2B run produced model-only statements about Hollow
Knight which mixed invented developer names with a release statement:
one sentence used the generic referent "Permainan" and combined an
exact Windows date with an approximate macOS/Linux period. The old
heuristic sometimes omitted all factual candidates or returned
one compound candidate that the local worker described as a
potentially matching local source.

Phase 2.1 **does not certify any claim or repair Qwen hallucinations**.
It improves the *candidate boundary* so multiple assertions are not
silently treated as one whole, and the worker does not treat one
source's matching year as proof of all platforms, exact date or maker.

## Code

- \`satou/research/claim_grounding.py\`:
  - Works only on a fully completed response that passes the Phase 1
    **whole-answer privacy filter** and bounded size checks.
  - Finds at most one explicitly named title-case subject in the
    same answer, and may resolve a generic "Permainan"/"game ini"
    reference ONLY when its declaration is immediately before the
    sentence or in the same compound sentence.
  - Never uses past chat, personal memory, user question, web search,
    model-generated suggested IDs, or hidden similarity guesses.
  - Splits at a conservative allowlist of **new factual predicates**
    ("dan dirilis", "dan juga tersedia", ...), not every "dan".
    No more than three pieces from one statement.
  - Tests each new clause AGAIN using the existing Phase 1 factual
    predicate/date-number filter, with no model inference.
  - Withholds unresolved, approximate ("sekitar"), speculative,
    incomplete or invalid clauses. It does not auto-complete facts.
  - Maximum five eligible candidate sentences per answer; counts
    of split/grounded/withheld clauses are metadata only.

- \`satou/research/answer_candidates.py\`:
  \`CandidatePreview\` has four backward-compatible optional metadata
  fields (grounding_mode, held, resolved, decomposed).
  When the flag is enabled, the ephemeral \`AnswerCandidateSession\`
  uses the new extractor. \`/answer-candidates\` displays grounded
  candidate strings and summary COUNTS only; withheld text is not
  retained or displayed.

- \`satou/research/answer_local_worker.py\`:
  scope comparison now requires **within a single source excerpt**:
  all requested platforms, any full day-month-year anchor,
  the release/development predicate, and an explicitly mentioned
  developer/studio name (where grammatically recognizable).
  Failure results in \`SCOPE_MISMATCH_NEEDS_REVIEW\`, **NOT
  \`CONTRADICTS\` or \`FALSE\`**. Existing stored Knowledge is read
  via SQLite mode=ro, and no review/claim status is changed.

- \`satou/core/assistant.py\`: passes optional setting only after a
  completed chat/voice/web answer; cancelled stream still commits none.
- \`satou/settings.py\`, \`.env.example\`: one separate default-OFF
  flag, **no changes to the real .env**.

## Configuration — OFF by default

Example only, after choosing to test it locally:

\`\`\`dotenv
SATOU_ANSWER_CANDIDATES_ENABLED=true
SATOU_ANSWER_GROUNDING_ENABLED=true
SATOU_KNOWLEDGE_ENABLED=true
SATOU_ANSWER_LOCAL_VERIFY_ENABLED=true
SATOU_ANSWER_LOCAL_VERIFY_AUTORUN=false
\`\`\`

The flag \`SATOU_ANSWER_GROUNDING_ENABLED\` is independent of the
worker. You can inspect decomposed preview WITHOUT any worker or
Knowledge Store by enabling only the first two flags.

After \`python main.py\`:

\`\`\`text
Kamu > !local Jelaskan sejarah Hollow Knight dan tahun rilisnya.
Satou [chat] > (whatever the local model actually says)

Kamu > /answer-candidates 5
[Satou] Kandidat klaim dari jawaban LLM terakhir ...
  Grounding konservatif: ... kalimat dipisah, ... referen ...
  1. [UNVERIFIED] ... single public fact clause ...

Kamu > /answer-verify-local
[Satou] 1 kandidat dijadwalkan ...  (only if worker opted in)

Kamu > /answer-verify-status
[Satou] ... SCOPE_MISMATCH_NEEDS_REVIEW / NO_LOCAL_EVIDENCE /
  POTENTIAL_LOCAL_MATCH_UNVERIFIED ...
\`\`\`

## Deterministic example of the previous failure

This answer is intentionally **not a trustworthy factual source**:

\`\`\`text
Hollow Knight adalah game indie platformer dari Studio Hyacinth.
Permainan telah dirilis secara resmi untuk Microsoft Windows pada
24 Februari 2017 dan juga tersedia untuk macOS serta Linux sekitar
satu bulan kemudian (sekitar awal April 2017).
\`\`\`

With this new experimental flag:
- The single explicit "Hollow Knight" named subject is copied
  into the Windows release candidate (still UNVERIFIED).
- The approximate second clause about macOS and Linux is
  **withheld**, NOT silently converted to an exact fact.
- "Studio Hyacinth" in the unrelated, unanchored intro is **not**
  copied into the release candidate or counted as evidence.
- If the candidate asks for an exact day and Windows, a source
  that mentions only 2017 or another platform must produce a
  **scope mismatch warning** rather than a potential full match.
- If the model response has two distinct named subjects,
  does not contain an immediately preceding explicit subject,
  or includes detected private data, there is no guessing.

## Important remaining limitations

- No semantic entailment or authoritative fact-check; a verb,
  person/studio name or exact date can still be false.
- Conservative title-case grammar is not comprehensive Indonesian
  coreference resolution or full named-entity recognition.
  More false negatives are acceptable in this phase.
- Matching several tokens inside a source excerpt is still
  *lexical co-occurrence*, not independent corroboration or proof.
- Some nuanced multiple-claim sentences may be withheld entirely
  rather than split.
- No automated second response, truth label, source correction,
  source-independence verification, auto web search or paid requests.
- Existing optional \`SATOU_CONVERSATION_LOG\` is unchanged.
  Phase 2.1 only stores bounded public candidate strings in RAM.
- All opt-in gates, 5-minute session TTL, one worker and max-three
  checks per answer are inherited from Fase 1/2.

## Windows tests

\`\`\`powershell
git fetch origin
git switch --track origin/feature/v5-16-claim-grounding-decomposition
python -m unittest discover -s tests -p "test_claim_grounding.py" -v
python -m unittest discover -s tests -v
\`\`\`

Expected **51 new tests** and **938 tests overall**, possibly **4
symlink skips** on this Windows configuration. Those numbers are
acceptance targets, **not yet verified results**.

Manual voice input can still be delayed; synthetic streaming-cancel
tests inherit the existing voice harness.

## Next

When Phase 2.1 tests and public-text manual preview are validated,
proceed to **v5.16 Fase 3 — Standing Online Consent & Budget** with
explicit provider-specific, time-limited grants, atomic per-answer/day/
month reservations and revocation. Never infer an online grant from
the local worker or the model response.
