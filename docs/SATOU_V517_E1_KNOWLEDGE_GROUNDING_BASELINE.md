# Satou v5.17-E1 — Knowledge Integrity Audit + Controlled Grounding Baseline

**Status:** Draft on `feature/v5-17-e1-knowledge-audit-grounding-probe`,
stacked on D3a Draft PR #25. **Windows post-fix acceptance PASS: 40 focused (39 passed, 1 symlink skip), 1247 full (1242 passed, 5 symlink skips), zero errors/failures**.
No new default ON, no cloud permission change and no merge.

## Root-cause hypothesis

The user's D3a test verified the automatic local embedding provider
was invoked with `keep_alive=0` (**1 attempt, 1 success, 0 failure**),
with **14/14 saved source records indexed** and no `embeddinggemma`
resident after the request. D3a focused **31/31** and full **1207**
regression tests passed (1203 passed, four expected Windows symlink skips).

Yet the final Qwen3.5:2b answer about Hollow Knight confused the
2017 original Windows launch with a later Switch port, inserted
unsupported geography, and ignored a request for a short answer.
An embedding success means a *vector was computed*. It does **not**
tell us the source was relevant, accurate, verified, recent enough,
or that the model faithfully used it.

**E1 does NOT assume the solution is more data, a larger model, or
automatic fact-checking by another small model.** We must distinguish:

1. Knowledge store **coverage and provenance metadata**;
2. Retrieval **relevance** to the exact user question;
3. Whether retrieved evidence **supports each atomic claim**;
4. Whether the generator **obeys the evidence and instructions**.

## Deliverable A: /knowledge-audit (read-only aggregate)

Text CLI command: `/knowledge-audit`.

Uses the existing `satou_knowledge.db` only if it exists, with
SQLite `mode=ro` and `PRAGMA query_only=ON`. It **does not create**
a SQLite store, migrate schema, index vectors, fetch a URL,
call a model, or write a result.

Displays **counts only**:

- Number of unique saved knowledge items and attached URLs;
- Fresh vs stale by previously stored deadline (not truth);
- Knowledge items without any attached source URL;
- Non-HTTPS basic transport anomalies (not a security audit);
- Indexed embedding rows for the configured model, if the
  table exists (not fact accuracy);
- Explicit labels that publisher credibility, source
  independence, claim support and final factuality
  **are not automatically assessed**.

No user prompt, file path, source title, URL, excerpt, original
web content, API key, model answer or personal fact is displayed.
Unavailable/corrupt database returns a generic message instead
of marking content valid, invalid or verified.

**Important limitation:** The existing saved source schema does
not contain a trustworthy manually audited truth decision.
E1 deliberately does **not invent a verified flag** or transform
`fresh=14` to `14 true facts`. A subsequent phase may define
a human-reviewed claim-source ledger, with explicit consent
and versioned claims; that is not part of E1.

## Deliverable B: public grounding reference baseline

`scripts/e1_grounding_probe.py` contains three small,
hand-curated **public** test questions:

| ID | Target failure | Public evidence reference |
| --- | --- | --- |
| `hk_release` | Original 2017 Windows vs later 2018 Nintendo Switch port | Team Cherry official blog (2017 initial platform and 2018 Switch launch); MobyGames Windows dated release |
| `sql_foreign_key` | False claim that a foreign key must be unique in the referencing table | PostgreSQL v18 official constraint documentation |
| `sql_primary_key` | Missing unique and NOT NULL behavior | PostgreSQL v18 official constraint documentation |

Public reference URLs:

- https://www.teamcherry.com.au/blog/2017-begins-with-a-switch
- https://www.teamcherry.com.au/blog/hollow-knight-launches-on-nintendo-switch-today
- https://www.mobygames.com/game/84194/hollow-knight/releases/windows/
- https://www.postgresql.org/docs/18/ddl-constraints.html

Reference summaries are intentionally **short paraphrases** with
visible links, not full copyrighted webpages or live web snapshots.
They are fixed benchmark anchors **only**, and are NOT a permanent
Satou truth database, a memory record, or a substitute for checking
the cited primary sources again.

### Three controlled evidence arms

For one selected public case and the same locally installed
Ollama model:

- **model_only:** no evidence attached. Measures what the model
  can produce from its own pretrained knowledge + fixed behavioral
  instruction (not a claim that this always represents its knowledge).
- **local_unverified (optional):** the *actual existing*
  Satou local knowledge context, fetched **only** with explicit
  `--with-local-knowledge`. May use the configured hybrid
  embedding and an Ollama request at `keep_alive=0`.
  If knowledge settings are OFF or no matching excerpt is found,
  the arm is **UNAVAILABLE**, never silently replaced by curated
  evidence. This is NOT a guarantee the retrieved source is
  relevant or true.
- **curated_public_reference:** one short public benchmark
  summary with its source URLs. Measures whether the same
  model can stay grounded given an independently prepared
  reference that directly addresses the question.

Every arm uses the **same basic behavioral instruction**,
one fresh prompt and **no conversation history imported**.
The evidence content naturally has different formatting
(e.g., local retrieval includes untrusted source labels),
so this is a diagnostic **comparison**, not a strict randomized
experiment proving unique causality.

The optional local knowledge arm uses a **read-only SQLite store** that bypasses production KnowledgeStore schema initialization. Existing FTS and embedding indexes may be queried in SQLite `mode=ro`; missing index/schema cannot be created by this experiment.\n\nA test runs **at most three local chat requests for one case**,
with `num_ctx=4096`, `max_tokens=128`,
`keep_alive=30s`; the optional retrieval arm may also
make one local embedding call. No model pulls, force stops,
GPU stress, web requests, tool executions, cloud traffic,
SQLite writes or implicit permissions.

**Results:** arm label, completion state, time and answer
length; `accuracy_score=None` and
`human_review_required=True` always.
The script **does not** automatically say an answer is true.
By default generated text is **not printed or stored**;
`--show-answers` explicitly opts into displaying
the generated text locally so the user can assess it.
When local evidence is used, model output might include
a stored excerpt; never copy those contents to a public PR.

### E1 diagnostic matrix

| Observed pattern | Plausible issue | What cannot be concluded |
| --- | --- | --- |
| model_only wrong, local wrong, curated correct | Local retrieval coverage/quality or absence of suitable reference | Not proof local sources are false without inspecting them |
| model_only wrong, local correct, curated correct | RAG probably provides useful factual context | Not independent verification of every claim |
| model_only wrong, local wrong, curated wrong | Generator may ignore even clear evidence, or benchmark instruction is inadequate | Not proof a larger model is the only solution |
| model_only correct, local wrong | Retrieved context may distract or contradict | Not proof embeddings are broken |
| all correct | This particular case is handled | Not a general factuality guarantee |

Only manually inspecting **each answer's atomic claims against
the source excerpt** can establish a case-level judgment.

## Windows acceptance — offline first

In **CMD** (do not mix with PowerShell syntax):

```bat
cd C:\Users\William\Desktop\Satou-AI-Companion-Assistent
git fetch origin
git switch --track origin/feature/v5-17-e1-knowledge-audit-grounding-probe
git pull --ff-only

REM 40 E1 offline tests after Windows SQLite handle-closure regression additions, no Ollama provider or GPU actions
python -m unittest discover -s tests -p "test_v517_e1_knowledge_grounding_baseline.py" -v

REM Existing D3a/D3 regressions
python -m unittest discover -s tests -p "test_v517_d3a_embedding_diagnostics.py" -v
python -m unittest discover -s tests -p "test_v517_d3_resource_profiles.py" -v

REM Full regression
python -m unittest discover -s tests -v
```

Last D3a Windows total **1207** with four known symlink skips,
so expected E1 full inventory **1247** (=1207 +40) *if
no other tests change*. **Windows validation completed after patch:** user ran focused E1 and full suite on 2026-11-09; **40 focused tests: OK (skipped=1)** and **1247 full tests: OK (skipped=5)**. The skipped cases require Windows symlink privileges; no failures/errors.

## Light manual CLI and optional model probe

After the offline tests pass:

```bat
python main.py
```

Inside Satou, run:

```text
/knowledge-stats
/knowledge-audit
/exit
```

**Expected:** The user currently has 14 knowledge items
and 14 indexed embeddings, so the audit *may* show 14
entries, but the figures depend on the actual current
SQLite store. It will NOT say `14/14 valid`.

The probe without any Ollama call:

```bat
python -m scripts.e1_grounding_probe --case-id hk_release
```

Then, **optionally**, explicitly test the same existing
model with public and local evidence (maximum three
short chat requests, plus optional hybrid embedding):

```bat
python -m scripts.e1_grounding_probe --run --model qwen3.5:2b --case-id hk_release --with-local-knowledge --show-answers
```

For the SQL case use `--case-id sql_foreign_key`.
**Keep this terminal output private** when local
knowledge is included; generated answers may repeat
private/local excerpts even though the benchmark
itself does not store or upload them.

If memory headroom is low, skip `--with-local-knowledge`
and perform the 2-arm public test, or skip model
testing entirely and provide only the audit output.
The optional probe is not a long or thermal stress test.

## Follow-up development — NOT in E1

- **E2:** source/claim eligibility ledger with
  explicit human-confirmed reference decisions
  and source-version handling; unsupported
  claims stay unverified, and multiple
  syndicated links do not become independent proof.
- **E3:** opt-in *grounded answer contract* with
  explicit source support per claim and refusal
  or abstention when no source backs a factual assertion;
  do not trust model-generated citations without
  deterministic reference-ID checks.
- **E4:** paired model evaluation using the
  existing 60-case A3 benchmark suite and
  new E1 source-grounding cases, with
  quality, context preservation, latency,
  GPU residency and human review all measured.

**Keep PR Draft/unmerged.** This E1 stage is a
non-destructive diagnostic baseline, not a
production answer correctness guarantee.


## Windows failure diagnosis and handle-closure patch (2026-11-09)

The user ran E1 on Python 3.12 / Windows, including the full suite and
one explicit local grounding probe. **Before the patch**, the results were:

| Run | Count | Result |
| --- | ---: | --- |
| E1 focused (38 existing cases) | 38 | **26 passed, 11 ERROR, 1 symlink skip**, 0 assertion failures |
| Full regression | 1245 | **1229 passed, 11 ERROR, 5 symlink skips**, 0 assertion failures |

All 11 E1 errors were from `TemporaryDirectory.cleanup()` on a still-open
`satou_knowledge.db` with Windows **`PermissionError: [WinError 32]`**.
The original E1 `knowledge_integrity_audit()` read-only query used
`with sqlite3.connect(...) as db:`. In Python's SQLite API this manages
a transaction but **does NOT automatically close the SQLite connection**;
Windows does not permit immediate unlink of such a file. This was a bug
introduced in E1, **not** an Ollama, GPU, knowledge-index or source-truth
failure. The real existing `/knowledge-audit` command did report 14 items,
14 links, 14 fresh, 0 stale, 0 orphan, 0 invalid transport links and
14 indexed embeddings, while **explicitly not calling them verified**.

**Fix on the same E1 branch:**
- `knowledge_integrity_audit()` uses `contextlib.closing(sqlite3.connect(...))`
  so its read-only DB handle is explicitly closed on success, early returns,
  or SQL exceptions.
- All E1 fixture-level `sqlite3.connect` context managers now also use
  `contextlib.closing` for reliable Windows cleanup.
- Two new focused tests assert that the audit connection was closed on
  **success, invalid-schema early return, and corrupt-database exception**.
- Test inventory increases from E1 **38 to 40**, full **1245 to 1247**.

**Status:** code/fixture patch committed; **corrected branch not yet rerun
on the user's Windows machine**, so there is no new green test claim.
Re-run the focused E1 file and full regression after `git pull --ff-only`.

### Live three-arm example (no code exception)

The user ran one local `hk_release` case with the current knowledge arm:

| Arm | What the Qwen3.5:2b answer showed | Reported duration |
| --- | --- | ---: |
| `model_only` | Incorrect initial release year `2014` and numerous unsupported platforms; rambling/incomplete text | **10.358s** |
| `local_unverified` | Original game in `2017`, later Switch port, but could not establish the Switch date | **2.054s** |
| `curated_public_reference` | Correct broad Windows **February 2017** vs Switch **June 2018**, but added an awkward unsupported inference about company launch strategy | **1.657s** |

These numbers are **single-request timings in sequential order**, NOT a
controlled latency comparison (first call may be cold). The difference
between evidence arms is informative but does not prove what caused each
error. The results support prioritizing evidence quality and model grounding;
they do not justify a blanket assertion that all local knowledge is false
or that an explicit public reference prevents hallucinations completely.
No automatic truth score, model upgrade, cloud permission or source mutation.


## E1 Windows acceptance completed — 2026-11-09

After `git pull --ff-only` fast-forwarded `405c9ac..41ed84d`,
the user re-ran **both** requested test commands in Windows CMD
(Python 3.12) on branch `feature/v5-17-e1-knowledge-audit-grounding-probe`:

| Execution | Total | Passed | Skipped | Failed | Errors | Output |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Focused `test_v517_e1_knowledge_grounding_baseline.py` | 40 | 39 | 1 | 0 | 0 | `Ran 40 tests in 0.245s; OK (skipped=1)` |
| Full `python -m unittest discover -s tests -v` | 1247 | 1242 | 5 | 0 | 0 | `Ran 1247 tests in 41.951s; OK (skipped=5)` |

The two new explicit connection-close regression tests both passed,
as did the previously affected `test_audit_does_not_mutate_sqlite_database`
and `test_cli_knowledge_audit_does_not_call_model_web_or_sensor`.
No `WinError 32` remains in the reported run. Each skipped test involves
symlink creation permissions on this Windows setup (expected environment
constraint rather than a regression). The `argparse: error:` strings
in certain negative tests are *intentional* input validation checks and
finish `ok`; they are **not failed tests**.

**Acceptance decision:** E1 implementation/Windows regression gate **PASS**.
Prior pilot outcome, three-arm qualitative case and its limitations remain
unchanged. This does **not** demonstrate that the 14 local knowledge records
are true, that claims have been independently verified, or that every LLM
answer is grounded. No production changes to routing, voice, cloud consent,
resource policy, model selection or personal-memory storage.

**Release management:** E1 remains in stacked **Draft PR #26**, not merged.
Proceed to **E2 design** (human-reviewed claim-source eligibility with
versioned decisions and source independence) only as separate work with
explicit approvals for any source/memory writes or PR merging.
