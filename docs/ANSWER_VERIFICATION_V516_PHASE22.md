# Satou v5.16 Fase 2.2 — Atomic Claim Quality Guard

**Status:** implemented in stacked draft branch; Windows validation pending.

**Last user-confirmed baseline:** v5.16 Fase 2.1 ran **938 tests**,
**934 passed, 4 skipped**, no failure/error. This branch adds **45**
offline/synthetic regressions; target **983 total**, potentially
four Windows symlink skips. New targets **have not been run** on Windows.

## Motivation — concrete model failure

Qwen3.5:2b previously responded:

> Hollow Knight adalah sebuah game platformer yang dikembangkan oleh
> Team Cherry pada tahun 1995.

Phase 2.1 extracted this as **one** UNVERIFIED candidate. That mixes
three different attributes: genre, named developer, and development
year. One source referring to "Hollow Knight" and "Team Cherry" must
NOT be interpreted as supporting an invented development year.

Phase 2.2 isolates the **developer** and **year** facets:

1. \`Hollow Knight dikembangkan oleh Team Cherry\` — **UNVERIFIED**,
   identity of developer. No invented release date or classification.
2. \`Hollow Knight dikembangkan pada tahun 1995\` — **UNVERIFIED**,
   year attributed to *development*, not publication or release.

The genre/classification "game platformer" is **withheld**, because
there is no supported atomic factual anchor under current conservative
rules. Nothing is automatically marked true, false or independently
corroborated.

This is intentionally NOT a new general-purpose grammar/NER model.
The guard only recognizes tightly bounded Indonesian structures
\`<Title> [adalah/merupakan] [sebuah] game [genre] yang
dikembangkan oleh <Team/Studio Name> pada tahun <YYYY>\`
or \`<Title> dikembangkan oleh <Team/Studio Name> pada tahun <YYYY>\`.
Unknown relative-clause forms, hedges and compound attribute
relations are withheld rather than guessed or silently promoted.
It does **not** silently split all "yang"/"dan" constructions.

## Implementation

- New \`satou/research/atomic_claim_quality.py\`: applies the guard
  to **already validated Phase 2.1 grounded** candidates.
  Returns up to five bounded candidate facets with only summary
  counts of split/withheld attributes; no raw withheld text is retained.
- \`satou/research/answer_candidates.py\`: optional metadata
  \`atomic_guard_mode\`, \`atomic_splits\`, \`atomic_withheld\`.
  Adds opt-in \`allow_atomic_developer_identity\` solely for the
  strict form \`<Named Title> dikembangkan oleh <Team/Studio Name>\`;
  that form has no year but must still pass the same whole-candidate
  privacy, control-character, question, and opinion filters.
  The *legacy* extractor behavior is unchanged by default.
- \`satou/research/answer_local_worker.py\`: a local read-only
  diagnostic can now handle a strict, explicit maker identity without
  requiring a year. A separate year facet requires the year to appear
  in the **same stored evidence excerpt**; a year only in the source
  title or another source does not satisfy it. Developer and year
  are now **separately queued** and **separately reported**, bounded
  by the previous max-3 concurrent job queue (one worker thread).
- \`satou/core/assistant.py\`: optional atomic guard after complete
  answers; canceled voice stream still commits no candidates.
- \`satou/settings.py\` and \`.env.example\` have a **new default-OFF**
  flag. **No actual .env, web grant, persistent knowledge claim or
  conversation history has been altered by this branch.**
- \`tests/test_atomic_claim_quality.py\` adds **45** regressions for
  the specific Hollow Knight case, direct developer-year statements,
  vague/ambiguous relations, subject spoofing, bounded output,
  privacy, independent maker/year local evidence statuses,
  no database changes, manual CLI, reset, autorun and stream cancel.

## Flag and commands (OPTIONAL; OFF by default)

The three preview flags are independent; Phase 2.2 is effective only
when both earlier gates are intentionally enabled:

\`\`\`dotenv
SATOU_ANSWER_CANDIDATES_ENABLED=true
SATOU_ANSWER_GROUNDING_ENABLED=true
SATOU_ANSWER_ATOMIC_GUARD_ENABLED=true
\`\`\`

The local worker additionally requires the already-existing flags,
if you want to test it:

\`\`\`dotenv
SATOU_KNOWLEDGE_ENABLED=true
SATOU_ANSWER_LOCAL_VERIFY_ENABLED=true
SATOU_ANSWER_LOCAL_VERIFY_AUTORUN=false
\`\`\`

These snippets are *examples only*. The repository changes do not
enable any flag on the actual user's computer.

From \`python main.py\`:

\`\`\`text
Kamu > !local Jelaskan sejarah Hollow Knight dengan tahun dan pengembangnya
Satou [chat] > (whatever Qwen actually says)

Kamu > /answer-candidates 5
[Satou] ... Atomic Quality Guard ...
  1. [UNVERIFIED] Hollow Knight dikembangkan oleh Team Cherry
  2. [UNVERIFIED] Hollow Knight dikembangkan pada tahun 1995

Kamu > /answer-verify-local
[Satou] 2 kandidat dijadwalkan ...

Kamu > /answer-verify-status
[Satou] Kandidat 1: POTENTIAL_LOCAL_MATCH_UNVERIFIED
[Satou] Kandidat 2: SCOPE_MISMATCH_NEEDS_REVIEW
\`\`\`

The output above is **an illustrative synthetic example**: actual
results depend on the *exact* Qwen wording and *actual existing*
Knowledge Store excerpts. \`POTENTIAL_LOCAL_MATCH_UNVERIFIED\` is
lexical co-occurrence only, NOT a correct factual verdict.
\`SCOPE_MISMATCH_NEEDS_REVIEW\` does NOT prove falsehood; it only means
available local snippets do not cover the requested scope.

## Trust limits

- No model call, Gemini, Tavily, SerpApi, Brave, HTTP, browser,
  memory write, SQLite insert/update, automatic correction, source
  independence certification, "truth" score or auto-granted permission.
- Output may still be WRONG if a source contains the same error;
  exact token overlap is not semantic entailment.
- Only the completed model answer provides candidate text. The model
  response itself NEVER becomes a Knowledge Store evidence source.
- Data privacy is checked on the entire answer in the inherited Phase
  1/2.1 stages and on each new facet in Phase 2.2 before queueing.
- No generalized person-name or arbitrary-developer extraction:
  Team/Studio syntax is deliberate for this experimental case.
- The category/genre phrase is not independently verified by this
  guard. Future phases can add typed atomic facets when supported by
  a robust evidence audit, rather than risking invented attributes.
- Existing optional conversation logging behavior remains unchanged.
  Candidate facets and worker jobs remain session-only, bounded and
  canceled/reset with the existing lifecycle.

## Windows validation

\`\`\`powershell
git fetch origin
git switch --track origin/feature/v5-16-atomic-claim-quality-guard

python -m unittest discover -s tests -p "test_atomic_claim_quality.py" -v
python -m unittest discover -s tests -v
\`\`\`

**Target:** 45 new tests and 983 total. Up to four symlink tests
may be skipped on the known Windows environment. **Do not claim
pass until logs verify it.**

Manual voice-device testing remains postponed; the automated voice
stream complete and cancel behavior is included in the regressions.

## Roadmap after validation

Proceed to **v5.16 Phase 3 — Standing Online Consent & Budget Engine**.
Online auto-bounded search needs explicit provider-scope grants,
privacy filtering, atomic reservations, hard per-answer/day/month
limits, expiry, revocation, and no automatic fallback. No grant can be
inferred from this local quality guard.
