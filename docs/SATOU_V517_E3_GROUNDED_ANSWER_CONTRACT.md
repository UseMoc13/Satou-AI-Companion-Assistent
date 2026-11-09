# Satou v5.17-E3 — Deterministic Grounded Answer Contract (opt-in pilot)

**Status:** new implementation on branch
`feature/v5-17-e3-grounded-answer-contract`, stacked on E2 Draft PR #27.
**Windows regression accepted after test-only clock-fixture patch: 44/44 focused, full 1327 run / 1322 passed + 5 expected skips, zero failures/errors. All PRs remain Draft/unmerged**.
No normal conversation, voice, source, cloud, or model defaults changed.

## Why this milestone

E2 passed **36/36 focused** and **1283 full**
(**1278 passed + five Windows symlink-permission skips**).
The user's real SQLite read-only smoke verified
`/evidence-ledger-status`, `/evidence-ledger-history 1 1`
and `/evidence-ledger-inspect 1 1`.
The sample quote about Arknights was present in a locally
saved `id.wikipedia.org` excerpt with **one linked URL**,
but **zero E2 human decisions**. Neither quote presence,
a single domain, nor a model `insufficient` rating proves
that the real-world claim is true.

The prior E1 three-arm benchmark also showed that
Qwen3.5:2b can invent release dates and other details even
when retrieval succeeds; a curated reference improved
one answer but did not eliminate unsupported extrapolation.

**E3 uses a narrow deterministic contract first.**
It is not a universal truth-checker, not an unrestricted
LLM summarizer, and not yet a normal-chat/voice replacement.

## New commands

```text
/grounded-status
/grounded-answer CLAIM_ID EVIDENCE_ID PERTANYAAN
```

Both commands are separate from `Assistant.reply()`,
`reply_stream()`, voice, Cloud and task history.

**Default OFF**:

```dotenv
SATOU_GROUNDED_ANSWER_ENABLED=false
```

Enabling E3's reader does **not** enable E2 writes:
`SATOU_EVIDENCE_LEDGER_WRITE_ENABLED=false`
remains independent and should stay OFF for normal use.

The command requires an explicit **existing** positive
Claim ID + linked Evidence ID and user question.
It never chooses a source implicitly; it does not fetch
online evidence, call Ollama, or store conversation turns.

## Grounded answer contract

A deterministic one-claim response is permitted **only**
when ALL conditions pass in the SAME SQLite read transaction:

1. The user explicitly enabled the E3 reader and Knowledge.
   The database already exists and is opened via
   SQLite `mode=ro` + `PRAGMA query_only=ON`
   with explicit connection closure.
2. Selected claim + evidence pair exists, with an
   E2 human ledger revision. The **LATEST** decision
   for that pair is **`supports_quote`**, its
   fingerprint matches the *current* claim,
   quote, excerpt and all linked source metadata.
   The reviewer previously typed exact `YA` with
   the separate E2 write gate, or the test uses
   a synthetic temporary SQLite fixture.
3. The stored quote is literally in the current
   excerpt, at least one linked source URL exists,
   and its basic transport host is valid HTTPS.
   **HTTPS is not an independent credibility score**.
4. The selected knowledge excerpt has **not expired**.
   The original claim is a `candidate` or
   `supported` (this older status alone has
   NO authority to bypass the human review).
5. No **other current** E2 review linked to the same
   claim says `contradicts_quote`. If there are too
   many reviewed links to check safely, E3 abstains.
   Historical/stale opposing reviews are not treated
   as current.
6. The candidate is short, one sentence, and safe
   for bounded local display. Obvious secret strings,
   control/bidirectional characters and fake
   `[E3:...]` citations cannot be repeated.
7. The question contains **at least two** meaningful
   tokens that are all literal tokens in the selected
   claim. Unmatched words (such as `dirilis`,
   `2019` or `gratis` when absent from the claim)
   cause abstention. This lexical relevance rule is
   **deliberately conservative** and can reject
   legitimate paraphrases (e.g. mixing English
   and Indonesian terms). It is **not** semantic NLI.

If every gate passes, E3 emits only the
previously saved candidate wording, framed as
a single **human-reviewed quote relationship**,
plus one locally derived citation:

```text
[E3:CLAIM_ID:EVIDENCE_ID:CURRENT_FINGERPRINT_PREFIX]
```

The citation is generated **only in Python** from
actual SQLite IDs and the current SHA-256 fingerprint;
it is **NOT** a URL, publisher endorsement,
external citation, guarantee of world truth,
or token provided by a model.
Use `/evidence-ledger-inspect CLAIM_ID EVIDENCE_ID`
to view the underlying local quote separately.
The response always states that it is **not
independently verified**.

Every failed gate returns a bounded Indonesian
*insufficient evidence* message with **no citation**
and no stored knowledge excerpt. This is especially
important when E2 has zero human reviews:
**the real current Arknights pair will abstain,
which is expected behavior, not an E3 failure.**

### Example with the user's existing read-only pair

1. Without modifying any flags, run `/grounded-status`
   and `/grounded-answer 1 1 Apakah Arknights permainan
   video seluler pertahanan menara?`. The result
   should explain **E3 OFF**, without loading a model.
2. Only **if you want to evaluate opt-in denial**,
   explicitly set `SATOU_GROUNDED_ANSWER_ENABLED=true`
   in your own local `.env` and restart Satou.
   Leave E2 write disabled. Repeat the same question:
   a **`no_review`/belum cukup bukti** response is
   correct because **zero manual E2 judgments exist**.
3. Do **NOT** create or approve a real human review
   merely to force a positive answer. The **positive
   flow is fully exercised on synthetic fixture data**
   in the new offline tests, with no personal DB writes.

### Security boundaries

- E3 does **not** call `Assistant.reply`,
  `reply_stream`, a local LLM, Ollama embed,
  Gemini, browser, search provider, GPU sensor,
  scheduled task or file operations.
- E3 never updates the knowledge or human-ledger
  database, model review, TaskFrames,
  conversation history or personal memory.
  It is a **read-only CLI pilot**, not voice mode.
- All source excerpts and model-generated claim
  text are untrusted data. A human manual review
  is **not** a verification of publisher authority,
  independence, historical correctness, or
  all other claims that might appear in an answer.
- Plain text local terminal output is **best-effort
  redacted**, not guaranteed safe to publish.
  Review any logs before sharing them.
- The E3 command does not implement live
  prompt-injection filtering of external documents,
  broad sentence-by-sentence verification,
  or multimedia grounding. Do not overclaim.

## Windows acceptance (CMD; focused first)

```bat
cd C:\Users\William\Desktop\Satou-AI-Companion-Assistent
git fetch origin
git switch --track origin/feature/v5-17-e3-grounded-answer-contract
git pull --ff-only

REM E3: 44 synthetic offline tests after one regression addition
python -m unittest discover -s tests -p "test_v517_e3_grounded_answer_contract.py" -v

REM E2 compatibility
python -m unittest discover -s tests -p "test_v517_e2_human_evidence_ledger.py" -v

REM Full suite
python -m unittest discover -s tests -v
```

**Expected post-fix full inventory: 1327** (previous E2 1283 + E3 44).
The existing Windows environment may skip 5 symbolic-link
permission cases. **Confirmed on the user's Windows machine:** 44/44 focused, full 1327 run / 1322 passed + 5 expected symlink-permission skips; zero failures/errors.

Read-only smoke with the new code, **no flags or writes**:

```bat
python main.py
```

Inside Satou:

```text
/grounded-status
/grounded-answer 1 1 Apakah Arknights permainan video seluler pertahanan menara?
/evidence-ledger-status
/exit
```

After user opt-in to E3 read-only flag ONLY,
the same question should refuse because there is
still no E2 human `supports_quote` decision.
E2 `/evidence-ledger-status` should stay
at **0** real stored reviews after these queries.

### Acceptance checklist

- [x] E3 **44/44 post-fix** focused offline tests pass on Windows (1.214s)
- [x] E2 **36** included in full **1327 post-fix** tests: 1322 passed, 5 skips, 0 failures/errors (26.956s)
- [x] E3 status and command OFF by default; zero provider calls (unit tests and prior manual CLI OFF smoke)
- [x] E3 reader ON does **not** activate E2 write (synthetic test)
- [x] Missing manual review -> explicit abstention/no citation (synthetic test)
- [x] Current manual support + fresh source -> deterministic ID citation (synthetic)
- [x] Stale review, expired source, contradictory current review -> abstention (synthetic tests)
- [x] Unmatched question -> abstention without extra detail (synthetic tests)
- [x] No source, status or SQLite mutation; no memory/TaskFrame pollution in synthetic tests
- [ ] Optional E3 ON read-only denial not performed on real local DB; real E3 OFF smoke passed previously, no live E2 writes
- [x] Draft/unmerged; no default changes to normal chat or voice (full regression passes)

## Follow-on after E3

**E3b** may experimentally test human-readable
source panels, relevance classification and short
LLM paraphrases with **deterministic atomic-claim
validation** prior to returning any generated claim.
This will require additional conservative acceptance
and negative tests; do not silently replace E3's
deterministic response with unrestricted generation.

**E4** should compare candidate specialist models
against the existing 60 public benchmark cases,
factuality, instruction following, latency,
VRAM, voice UX and TaskFrame context, without
assuming a single local small model can
self-certify facts.


## First Windows run, diagnosed fixture-clock bug, and correction — 2026-11-09

The user's Windows CMD run successfully fetched/switched to
`feature/v5-17-e3-grounded-answer-contract` and fast-forward status
was already up to date. Before this patch:

| Test scope | Ran | Pass | Failure | Skip | Summary |
| --- | ---: | ---: | ---: | ---: | --- |
| E3 focused | 43 | 42 | 1 | 0 | `FAILED (failures=1)`, 0.858s |
| Full regression | 1326 | 1320 | 1 | 5 | `FAILED (failures=1, skipped=5)`, 21.732s |

There was **one distinct failing case in both runs**:
`GroundedCliTests.test_real_command_after_synthetic_human_review`.
Its fixture created knowledge with `add_sources(..., now=1000,
fresh_days=30)`; the direct contract tests correctly use
`_respond(now=2000)` to stay within that synthetic date range.
However, the **CLI** calls production `grounded_answer()`
without a clock override, so it read the actual Windows wall clock
in November 2026 and correctly refused the 1970-era source as expired.
The assertion expected an `[E3:...]` citation, but the output
was a safe `source_expired` abstention. This is a **unit-test
fixture clock mismatch**, NOT evidence the real knowledge DB was
corrupted, and NOT a reason to remove source freshness verification.

**Test-only correction (commit `fe83b42`):**
`test_real_command_after_synthetic_human_review` now patches
`satou.research.grounded_answer_contract.time.time` to `2000`
during the synthetic CLI invocation, consistently with the other
fixture tests. A new
`test_cli_real_clock_expired_source_abstains` uses simulated
clock `1000+31*86400` and asserts that a reviewed but expired
source still **does not generate a citation** and never calls
Ollama or cloud. The production contract, freshness gate,
claim validation and normal CLI **were not weakened or changed**.

**New inventory confirmed in the subsequent Windows retest:** E3 focused **44/44 PASS**; full **1327 run / 1322 passed + five Windows symlink skips / zero failures/errors**. This acceptance is based on uploaded Windows terminal output, not on commit alone.

The real manual CLI smoke in the same first run **passed**:
- `/grounded-status` showed E3 OFF (default);
- `/grounded-answer 1 1 ...` abstained without citation or
  database/model access while E3 OFF;
- `/evidence-ledger-status` showed **0 human decisions**,
  **0 reviewed pairs**, **0 stale**, write OFF;
- `/exit` was normal.

Five full-suite Windows symlink skips were consistent with earlier
runs. The logged `argparse: error` lines inside negative tests
finished `ok` and are **not** separate test errors.

**Retest:** `git pull --ff-only` on the E3 branch, then rerun
the 44-case E3 focused suite and full suite. No model downloads,
internet research, E2 human review, E3 enablement, personal
knowledge write or merge is required.


## E3 Windows regression acceptance — 2026-11-09

After `git pull --ff-only`, the user's actual Windows CMD
checked out E3 code at branch head `7fcca84` and completed:

| Scope | Total | Passed | Skipped | Failure/Error | Duration |
| --- | ---: | ---: | ---: | ---: | ---: |
| E3 focused (`test_v517_e3_grounded_answer_contract.py`) | 44 | 44 | 0 | 0 | 1.214s |
| Full `python -m unittest discover -s tests -v` | 1327 | 1322 | 5 | 0 | 26.956s |

The formerly failing
`test_real_command_after_synthetic_human_review`
**passed**, and the new
`test_cli_real_clock_expired_source_abstains`
also **passed**. All **36 E2 tests** were present within
the full suite and passed. The five skipped tests are
expected Windows symlink-permission tests; no test errors
or failures were recorded. Any lines beginning `usage:`
or `python.exe ... error:` occurred within deliberate
negative argument-parsing tests that **finished `ok`**;
they are not failures in the unittest result.

**Disposition: E3 automated Windows regression PASS.**
The previous real CLI OFF smoke passed before this retest;
the current uploaded retest did not separately exercise
the **opt-in E3 ON real-database denial**. This remains
optional and unobserved. The user's real E2 human ledger
was previously **zero reviewed pairs**; synthetic positive
tests do NOT mean any real candidate claim has been
independently verified or human-approved.

E3 remains a **narrow, one-claim deterministic read-only
pilot, default OFF**. It is not wired into ordinary
local/streaming/voice answer generation. No model pull,
cloud permission, real review, DB write, enablement or
PR merge is necessary as part of E3 automated acceptance.

**Next milestone candidate:** E3b design/evaluation of
claim-bounded human-readable evidence panels, with
optional generation only if deterministic validation can
prevent unsupported additions. Maintain independent
abstention rules and test VRAM/latency on a separate
opt-in branch; keep prior PRs Draft/unmerged.
