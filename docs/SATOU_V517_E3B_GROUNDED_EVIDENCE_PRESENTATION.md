# Satou v5.17-E3b — Read-only Grounded Evidence Presentation

**Branch:** `feature/v5-17-e3b-grounded-evidence-presentation`, stacked on E3 Draft PR #28.
**Status:** Windows automated acceptance **PASS** (43 focused; full 1370 with 5 expected skips), and live default-OFF CLI smoke **PASS**. The opt-in ON real-ledger path remains untested and is not required for this gate.
**All stacked PRs remain Draft and unmerged. Both E3 and E3b are OFF by default.**

## Why this layer, and what it does NOT do

E3 passed the user's Windows **44/44 focused** and
**1327 full (1322 passed, five expected symlink skips,
zero errors/failures)**. E3 proves a narrow rule:
one existing claim can be accompanied by a database-backed
local citation **only if** the E2 human review of the exact quote
says `supports_quote`, its fingerprint is current, its
source has not expired, and the question is strictly relevant.
The real E2 ledger is still **empty**, so a live Arknights
claim must abstain, not manufacture a citation.

**E3b makes that strictly scoped output more readable.**
It adds (1) fixed Indonesian framing around **the unchanged
stored candidate claim**, and (2) an optional explicit local
evidence panel containing a short stored quote and hostname(s).

**Important: there is NO LLM paraphrase or model-generated answer
in E3b.** An LLM paraphrase can easily add unsupported dates,
roles, platforms or causal statements. E3b intentionally
ships a bounded, deterministic template first. Investigating
model paraphrases belongs to a separate benchmarked
experiment, not the production chat/voice answer path.
E3b is *not* a general automated fact checker, external citation
authority, independent source verifier, source registry upgrade,
or normal-chat/voice override.

## Commands and independent flags

```text
/grounded-presentation-status
/grounded-brief CLAIM_ID EVIDENCE_ID PERTANYAAN
/grounded-panel CLAIM_ID EVIDENCE_ID PERTANYAAN
```

Both existing E3 and E3b reader flags must be set **explicitly**
before the new answer commands can reveal any local knowledge:

```dotenv
SATOU_GROUNDED_ANSWER_ENABLED=false
SATOU_GROUNDED_PRESENTATION_ENABLED=false
SATOU_EVIDENCE_LEDGER_WRITE_ENABLED=false
```

Defaults are OFF. E3b ON alone **cannot turn E3 ON**.
Turning both read-only flags ON does **NOT** activate
E2 review writes. A real E2 manual review would still
need its own separate write flag and exact uppercase
`YA` confirmation. **Do not enable E2 writes merely
to obtain a positive E3b example.**

`/grounded-presentation-status` only prints allowlisted
feature state. No SQLite, local LLM, web/browser, cloud,
GPU sensor, research queue, filesystem writes or TaskFrame
history access occurs on status.

## How the E3b guard works

1. E3b checks its own flag **and** the older E3 flag
   and Knowledge flag before opening a database.
2. E3b runs the **existing E3 eligibility contract** on
   exactly the selected Claim ID, Evidence ID and question
   with one captured time. E3 enforces human
   `supports_quote`, current SHA-256 fingerprint,
   fresh quote in excerpt, HTTPS host metadata,
   candidate status, no current conflicting review,
   one safe atomic claim and conservative word-level
   relevance.
3. After E3 returns eligible, E3b opens a fresh
   SQLite `mode=ro`, `PRAGMA query_only=ON`
   transaction and **rechecks** current claim,
   quote, source metadata, latest human decision,
   expiry, question relevance and contradictory
   reviews. It compares the **exact local ID+fingerprint
   citation** E3 approved with the current snapshot.
   Any intervening change fails closed.
4. If any gate refuses, E3b displays **no claim text,
   no source excerpt, no hostname and no citation**.
   The refusal returns only a fixed bounded message.
5. Successful `/grounded-brief` uses a *static
   Indonesian phrase template* with the original
   stored candidate claim **unchanged**, one
   program-generated `[E3:CLAIM:EVIDENCE:HASH]`
   identifier, and an explicit warning that truth
   and source independence remain unverified.
6. Successful `/grounded-panel` shows the
   same exact claim and ID, plus a **bounded
   (max 220 characters) stored quote**, safe hostname
   listing (max three displayed), and URL-link count.
   Full source URLs, query tokens, raw source titles,
   entire excerpts, model prompts, personal memory
   and claim-to-source lookup keys **are not printed**.
   Obvious sensitive strings, multiline/ANSI/bidi
   controls, spoofed evidence tags or oversized
   quotes cause a refusal instead of leaking a
   partial redacted quote.

The displayed hostname is **only metadata**.
Several URLs or hosts in a single knowledge item
do **not** prove independent corroboration; HTTPS
transport is **not a trust certificate**. The
E2 `supports_quote` label confirms only a human
judgment on that stored quote's relevance, not the
truth of the candidate in the real world. The
`[E3:...]` token is a **local internal reference,
not a public web citation**. To view more local context,
a user can separately invoke the existing explicit
`/evidence-ledger-inspect` command.

## Security and performance boundaries

- **No Ollama calls** and no `qwen3.5:2b` or any
  other model loaded by new commands, so E3b
  makes no additional inference/VRAM demands.
- No STT/TTS, GPU sensor, cloud, web, browser,
  file operations or network requests.
- Does not touch normal `Assistant.reply`,
  `reply_stream`, voice, `!local`, `!fast`,
  `!cloud`, model routing or TaskFrames.
- Read-only existing SQLite, no schema
  initialization/migration, source changes,
  claim promotion, human review writes,
  audit log or personal memory writes.
- Explicit `/grounded-panel` may show
  **local knowledge text in the user's terminal**.
  Secret screening is best effort; inspect
  any displayed local material before posting
  terminal logs or screenshots publicly.
- Two-phase rechecks reduce but cannot
  eliminate all concurrent-change windows
  *after* the read snapshot; a citation
  identifies the previously observed version
  rather than promising that a future DB state
  is immutable.

## Windows acceptance protocol

Pull the separate E3b Draft branch:

```bat
cd C:\Users\William\Desktop\Satou-AI-Companion-Assistent
git fetch origin
git switch --track origin/feature/v5-17-e3b-grounded-evidence-presentation
git pull --ff-only

REM E3b newly authored synthetic tests, no model calls or personal DB writes:
python -m unittest discover -s tests -p "test_v517_e3b_grounded_evidence_presentation.py" -v

REM Full test suite, including all E3, E2 and previous stages:
python -m unittest discover -s tests -v
```

**Confirmed Windows results:** E3b focused **43/43 PASS** in **1.256s**; full suite **1370 run, 1365 passed, five expected Windows symlink skips, zero failures/errors** in **30.808s**.

### Safe live CLI smoke (both reader flags remain OFF)

```bat
python main.py
```

```text
/grounded-presentation-status
/grounded-brief 1 1 Apakah Arknights permainan video seluler pertahanan menara?
/grounded-panel 1 1 Apakah Arknights permainan video seluler pertahanan menara?
/evidence-ledger-status
/exit
```

**Expected:** E3b status OFF and both brief/panel refuse
without revealing data, followed by E2 ledger
status **Write OFF** and likely zero reviews
if the user's stored knowledge has not changed.

The optional read-only E3b-ON smoke would require
setting **both E3 and E3b reader flags ON** and
restarting Satou, **without enabling the E2
write flag**. With the previously observed real
E2 ledger empty, even the ON case must say
**insufficient review**, not invent a positive answer.
**There is no need to perform this optional smoke
for initial acceptance.** The positive path uses
synthetic temporary SQLite and manually approved
synthetic review rows in unit tests.

## New 43-test offline acceptance matrix

- [x] 43/43 focused E3b tests PASS on Windows (1.256s)
- [x] Full 1370 regression OK (1365 passed, 5 symlink skips, 0 failures/errors); E3 44 and E2 36 cases included
- [x] E3 and E3b independently OFF; no model or DB read while disabled in synthetic tests
- [x] Real pair 1/1 declined while E3b OFF; no excerpt/hostname/citation (ON denial not yet run)
- [x] Correct synthetic E2 revision + E3 eligibility -> identical local citation
- [x] Brief uses original candidate text, no generative paraphrase
- [x] Panel quote is bounded and hostnames only in synthetic tests
- [x] Raw URLs, query tokens, untrusted source titles hidden in synthetic tests
- [x] Tests reject common email/key/ANSI/bidi/fake citation strings as source quote (best-effort, not comprehensive DLP)
- [x] Changed source/review/current contradiction between E3 and E3b checks aborts in synthetic tests
- [x] Expired source, topical mismatch, E2 contradiction -> refusal in synthetic tests
- [x] No DB mutation, legacy chat history/voice/TaskFrame or cloud side effects in tested scenarios
- [x] All PRs remain Draft/unmerged and defaults OFF

**Next:** Separate quality evaluation is required before any
LLM paraphrase experiment. E4 will benchmark candidate specialist
models on the existing 60 public cases plus source-grounding tasks,
latency, VRAM and answer fidelity. Do not automatically
enable a model rewrite based solely on an E3b test pass.


## E3b Windows acceptance — 2026-11-09

The user fetched and tracked branch
`feature/v5-17-e3b-grounded-evidence-presentation`,
then `git pull --ff-only` reported **Already up to date**.
The following results are from the user's real Windows terminal,
not from GitHub CI:

| Test command | Ran | Passed | Skipped | Failures | Errors | Duration |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Focused E3b (`test_v517_e3b_grounded_evidence_presentation.py`) | **43** | **43** | 0 | 0 | 0 | **1.256s** |
| Full `unittest discover -s tests -v` | **1370** | **1365** | **5** | 0 | 0 | **30.808s** |

The five skipped full-suite cases were explicitly marked
for missing Windows symbolic-link permissions; they match
known earlier environment skips, not newly failing behavior.
All 44 E3 and 36 E2 cases appearing within the full
suite completed `ok`. The simulated negative CLI argparse
errors printed within passing tests are expected test output.

Real `python main.py` CLI, with **flags unchanged**:

- `/grounded-presentation-status` → **E3b OFF**.
- `/grounded-brief 1 1 Apakah Arknights ...?` →
  generic insufficient-evidence refusal **without citation**.
- `/grounded-panel 1 1 Apakah Arknights ...?` →
  same refusal **without quote or source details**.
- `/evidence-ledger-status` → **0 manual review
  revisions, 0 reviewed pairs, 0 stale, Write OFF**.
- `/exit` → normal shutdown.

**Decision: E3b automated Windows gate PASS and
real default-OFF CLI smoke PASS.** No real E2
human review, live ON positive or ON-denial
smoke was executed; those are *not* implied
by synthetic tests. The sample stored claim's
factual truth and source independence remain
unverified. No real knowledge-store write,
model inference, model download, cloud grant
or PR merge was required.

**Next engineering milestone (E4):** controlled
multi-model quality benchmarking against the
existing 60 public cases and bounded evidence-
grounding cases, including latency, resource
profiles and context isolation. New model pulls
or live GPU tests must not occur automatically;
get explicit consent for each proposed run.
