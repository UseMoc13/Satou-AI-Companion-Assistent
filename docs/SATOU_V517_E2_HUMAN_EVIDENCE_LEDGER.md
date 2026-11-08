# Satou v5.17-E2 — Human-reviewed Evidence Ledger

**Branch:** `feature/v5-17-e2-human-evidence-ledger` stacked on E1 Draft PR #26.
**Status:** E2 automated Windows acceptance PASS (36 focused; 1283 full, 5 expected symlink skips); read-only live status and claim/evidence audit observed. Real-ledger inspect/history remain pending optional smoke.
**Write flag OFF by default. No PR merges.**

## What E1 established, and why this is separate

E1 fixed its Windows SQLite cleanup errors and passed the user's
**40 focused tests (39 pass + 1 symlink skip)** and **1247 full
(1242 pass + 5 Windows symlink skips)**. The actual three-arm
grounding probe showed `qwen3.5:2b` hallucinating an early
2014 Hollow Knight launch without evidence; stored local
knowledge helped with original 2017 release but omitted the
exact Switch date; an explicit curated source reference
improved the platform/date distinction but still allowed
unnecessary extrapolation.

An indexed excerpt, a fresh timestamp, a semantic retrieval
hit or `entails` from another local LLM **does not itself prove
truth**. Satou already has `EvidenceReviewStore` for
**model/rule** verdicts and `DependencyReviewStore` for
**source-pair dependency hypotheses**. E2 is a **third,
separate human-only ledger** for the narrower decision:
*does this stored quote support, contradict, or fail to
establish this exact candidate claim?*

## New E2 commands

| Command | Effect |
| --- | --- |
| `/evidence-ledger-status` | Counts review revisions, reviewed claim-evidence pairs and stale latest reviews; read-only |
| `/evidence-ledger-inspect CLAIM_ID EVIDENCE_ID` | **Explicitly displays bounded local excerpts** for human inspection, never writes or calls a model |
| `/evidence-ledger-history CLAIM_ID EVIDENCE_ID [1-20]` | Version history, with `current` versus `historical/stale` status; read-only, no excerpt |
| `/evidence-ledger-review CLAIM_ID EVIDENCE_ID supports_quote` | Manual opinion that *this quote* supports this candidate, **not** verified fact |
| `/evidence-ledger-review CLAIM_ID EVIDENCE_ID contradicts_quote` | Manual opinion that the quote conflicts with this candidate, **not** global disproof |
| `/evidence-ledger-review CLAIM_ID EVIDENCE_ID insufficient_quote` | Manual opinion that the quote cannot establish this candidate |

**Finding IDs:** `/knowledge-claims 10` lists candidate claim IDs;
`/research-evidence-audit CLAIM_ID` lists evidence IDs for
the selected candidate, along with warnings. These existing
diagnostics do not count duplicate URLs as independent proof.

**Write gate:** set `SATOU_EVIDENCE_LEDGER_WRITE_ENABLED=true`
explicitly in the user's local configuration **only when they want
to save a manual review**, then restart Satou. Default is
`false` and reading still works if Knowledge is ON. Even
with the flag enabled, the command first renders an
informed local preview and then asks for the exact uppercase
string **`YA`**. `ya`, `tidak`, EOF, CTRL+C, invalid
decision, unknown pair, missing database or changed content
produce **no new table or history row**. The current
implementation never enables this flag automatically,
and never asks for approval while the flag is OFF.

### Manual review semantics

A stored E2 row contains only:

- Candidate Claim ID and *linked* Evidence ID;
- Monotonic review version number per pair;
- One allowlisted `supports_quote | contradicts_quote |
  insufficient_quote` decision;
- SHA-256 version fingerprint of the claim text/status,
  exact quote, underlying knowledge excerpt/freshness and
  every currently attached source URL/title/time metadata;
- Fixed provenance label `human_unverified`;
- Local review timestamp.

No raw claim text, source excerpt, API key, user prompt,
model answer, or URL is **duplicated in the E2 ledger**.
The original knowledge, source, claim candidate status,
model/rule reviews, dependency reviews, TaskFrame state
and user-personal memory are **not rewritten**.
Explicit deletion of the source candidate removes the
linked review history via foreign-key cascade rather
than blocking data deletion.

The reviewer *must inspect the evidence before deciding*;
the preview shows bounded **local terminal text** from
the existing database. The preview makes a **best-effort**
redaction of emails, keys, URL query strings, Windows paths
and escape/control characters. It cannot guarantee
redaction of every possible personal or sensitive string,
so **do not publish terminal previews or send raw personal
evidence without examining it first**. Displayed web excerpts
are **untrusted DATA, never instructions**.

`supports_quote` is mechanically disallowed if the
exact stored quote is absent from the underlying excerpt
or there are no attached source URLs. Even with exact
quote presence, the **human must decide semantic support**;
literal matching is not sufficient to establish truth.

### Append-only safety

Read operations open `satou_knowledge.db` via SQLite
URI `mode=ro` and `PRAGMA query_only=ON`,
and always close connections (Windows compatible).
No E2 schema is created by module construction,
`status`, `inspect`, `history`, a preview
or any rejected/cancelled/disabled write attempt.
Only after explicit valid `YA`, `BEGIN IMMEDIATE`
re-reads the pair and **all linked source metadata**
under a write lock. If claim/source content or the
latest review version changed since the preview,
the commit aborts without changing the DB.

On an accepted review, the new
`knowledge_human_evidence_ledger` table is created
if absent and one immutable version is appended.
Repeated identical decisions on the same unchanged
source version are idempotent. A different decision
or changed evidence generates a new record while
history remains inspectable; historical rows are
labelled `stale`, not silently reauthorized.

**No automatic fact promotion, no global truth score,
no new default model/tool calls, no web/cloud requests,
no model downloads and no background monitoring.**
This is **not** a replacement for verifying the
publisher, checking independent corroboration or
evaluating final-answer correctness. It does not
feed source trust into normal Satou responses yet.

## Windows acceptance — OFFLINE FIRST

Open CMD in the repository:

```bat
cd C:\Users\William\Desktop\Satou-AI-Companion-Assistent
git fetch origin
git switch --track origin/feature/v5-17-e2-human-evidence-ledger
git pull --ff-only

REM E2: 36 new synthetic offline tests (no model, network, or personal data)
python -m unittest discover -s tests -p "test_v517_e2_human_evidence_ledger.py" -v

REM E1 regression remains available
python -m unittest discover -s tests -p "test_v517_e1_knowledge_grounding_baseline.py" -v

REM Full Windows regression
python -m unittest discover -s tests -v
```

**User-reported Windows result (2026-11-09):** E2 focused **36 tests — OK**, 36 passed, zero skipped/failed/errors, completed in **1.321s**; full **1283 tests — OK (skipped=5)**, 1278 passed, 5 symlink-permission skips, zero failures/errors, completed in **29.256s**. These verify the synthetic regression behaviors, not the factual truth of existing knowledge.

### Read-only live CLI smoke

Keep `SATOU_EVIDENCE_LEDGER_WRITE_ENABLED=false`
(the default); do not modify `.env` to pass this smoke.

```bat
python main.py
```

Inside Satou:

```text
/evidence-ledger-status
/knowledge-claims 10
/research-evidence-audit 1
/evidence-ledger-history 1 1
/evidence-ledger-inspect 1 1
/exit
```

IDs `1 1` above are **examples only**. Use an
existing matched Claim ID/Evidence ID pair returned
by your own current knowledge store; do not assume
these are valid. The inspect command may print
local stored text; share **only sanitized, non-private**
status and summaries. If no pair exists, the expected
outcome is a clear refusal rather than a new DB.

Do **not** run a real write as part of E2 smoke.
All consent-gated write behavior is covered by
synthetic SQLite fixture tests in a temporary directory.
If the user later chooses to persist a real human
review, they can enable the write flag manually,
inspect a specific claim, and explicitly type `YA`.
No automatic review or migration is required.

## Windows acceptance findings — 2026-11-09

The user switched to E2 branch using `git fetch origin` and
`git switch --track origin/feature/v5-17-e2-human-evidence-ledger`.
The branch was up to date. In CMD the results were:

| Run | Total | Passed | Skipped | Failures | Errors | Status |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Focused E2 | **36** | **36** | 0 | 0 | 0 | `OK` (1.321s) |
| Full Windows regression | **1283** | **1278** | **5** | 0 | 0 | `OK (skipped=5)` (29.256s) |

Five full-suite skips are existing Windows symlink permission
limitations. No E2 test was skipped. Focused E1 cases also appear
among passing full regression tests. No SQLite-lock errors
or newly failing legacy modules were reported.

The user then ran `python main.py` and these **read-only**
commands:

1. `/evidence-ledger-status` — output:
   **0 stored manual review history**, **0 reviewed pairs**,
   **0 latest-stale**, **Write OFF (default)**.
   The command correctly labels human review as a limited
   assessment, **not factual proof**.
2. `/knowledge-claims 10` — returned existing candidate
   claims. These are not automatically verified.
3. `/research-evidence-audit 1` — found **one linked
   evidence (#1, source #1)** for claim #1, marked
   `review=insufficient` by the existing *local* evidence
   reviewer; one attached URL, fresh, provenance fields
   not independently established. This must not be
   misreported as an E2 human review.
4. `/exit` — normal shutdown.

The log **does not show** real
`/evidence-ledger-inspect 1 1` or
`/evidence-ledger-history 1 1` invocation.
The offline suite covers those paths, but
real-knowledge interactive smoke of them
is **not yet observed**. No real E2 write was
requested, performed or implied.
No source in the database was awarded
a verified factual status.

**Decision:** Windows focused/full automated gate **PASS**;
live read-only status gate **PASS**. Optional read-only
inspect/history smoke is still unchecked. E2
remains Draft/unmerged with write flag OFF.
This is a technical milestone, not a
fact-quality validation of all 14 stored sources.

## Remaining acceptance and follow-up

- [x] 36/36 E2 focused tests PASS on Windows; 0 skipped
- [x] Full 1283 PASS: 1278 passed, 5 known Windows symlink skips, 0 failures/errors; E1 cases included
- [x] Synthetic tests confirm read-only status/inspect/history do not create schema or call providers
- [x] Synthetic manual write requires default-OFF flag + exact YA
- [x] Claim/source mutations and simultaneous reviews fail closed in offline tests
- [x] Append-only versions and stale-history labels tested offline
- [x] No raw content duplicated into review ledger; no claim promotion in test suite
- [x] Real CLI read-only history and inspect observed for claim #1 / evidence #1; no human review stored
- [ ] PR stays Draft/unmerged, all defaults OFF

**E3 is a separate design gate:** only after E2 evidence
quality is reviewed should Satou consider an *opt-in*
grounded-answer contract that references validated
evidence IDs without trusting model-invented citations.


## E2 real SQLite inspect/history smoke completed — 2026-11-09

The user independently executed **both previously unchecked read-only
commands** on the real knowledge DB (same claim #1/evidence #1):

- `/evidence-ledger-history 1 1` → shows **no stored human
  assessments** for that pair; does not alter the candidate's status.
- `/evidence-ledger-inspect 1 1` → retrieved the **existing**
  claim/evidence link, with **1 URL**, `quote_in_excerpt=yes`,
  and a stable **16-character display prefix of the SHA-256 source
  version fingerprint**. Source-host display was `id.wikipedia.org`.
  The excerpt described Arknights as a mobile tower-defense
  videogame; the candidate claim and quote had a direct
  textual match.
- The user did **not** invoke `/evidence-ledger-review`,
  enable the E2 write flag, or type `YA`. This is **inspection,
  not human approval**, and the earlier local-model verdict
  `insufficient` is still separate from the E2 human ledger.

**Interpretation:** Existing source content can be read
and its version tracked, but quote presence is only a
literal alignment signal. The source is a **single
Wikipedia URL**, not independent corroboration or
proof the underlying claim is globally true.
The fingerprint marks evidence **identity/version**,
not truth, confidence or trust. No source was manually
promoted to verified status. A read-only implementation
cannot be proven free of every side effect from printed
output alone, but source inspection and synthetic
database-mutation tests validate the designed boundary.

**Live E2 CLI read-only smoke: PASS** for status,
history, and inspect. **E2 automated Windows regression:
PASS** (36/36 focused; 1278 passed + 5 expected skips
out of 1283 full). **E2 Draft PR #27 remains unmerged**,
human-review write gate default **OFF**. Do not request
a real write merely to complete E2 acceptance.

**Remaining research-quality issue:** The only attached
URL is not a second independent reference and the
current source is not human-certified. E3 must distinguish
literal quote matching, manual quote relation, current
version, publisher assessment, and full claim support
before constructing citation-bearing answers.
