# H39-NE1E Natural Memory Capri — Batched Roadmap Closure and QA Contract

Date: 2026-11-29
Branch: `feature/h39-ne1e7-roadmap-closure-qa`
Base: `feature/h39-ne1e7j3a-windows-sqlite-cleanup-fix`
Scope: Natural Memory **7I→7L**, not Satou assistant tools, avatar/gesture, or companion personality milestones.
Status: **MANUAL CAPRI MEMORY: OWNER WINDOWS ACCEPTED** (add / cancel-share / share / revoke / delete). **AUTO-EXTRACTION: NO-GO.** Full cross-project CI rerun after environment fixes pending verification. See `docs/H39_NE1E7L_MANUAL_MEMORY_CLOSEOUT_20261129.md`.


## Scope closure notice — 2026-11-29

The plan below is retained as historical implementation criteria. Manual Capri Memory (native click-review, local SQLite save/list, per-fact share/revoke/delete) was implemented and accepted on Windows by the owner. Cloud retrieval hardening uses a separate read-only SQLite connection, permission rechecks, and cloud history invalidation after revocation. Real cloud prompt capture has **not** been owner-accepted; global sharing remains OFF unless separately enabled. Automatic extraction from real chat is **NO-GO** based on prior negative candidate false-positive data; running held-out fixtures without Groq does not certify extraction quality. Final QA and next-roadmap handoff are recorded in the linked closeout file.

## Why the workflow changes now

The owner clarified that they do **not** want to run Windows PowerShell and deliver results after every tiny milestone. Instead, implement the entire current roadmap, use automated QA during development, and ask for one final Windows acceptance before switching to the next roadmap.

Therefore:
- Work on the remaining **7J.4 (trusted desktop confirmation), 7K (private persistent Capri memory + explicit cloud-per-memory retrieval), 7L (held-out independent safety/quality + full regression)** as one batched feature program.
- No claims of completing 7J.4–7L merely by creating scripts, passing synthetic tests, or writing this plan.
- Intermediate code and test failures should be fixed in the same working branch/program before asking the owner to retest.
- CI runs on every relevant push (Python 3.12 Windows and Ubuntu); **on H39 roadmap-closure branches**, CI also automatically runs all Python tests + offline benchmark + Windows .NET desktop build. A manual workflow dispatch can request the same full checks.
- The owner tests native desktop consent UI and privacy behavior **once at end** (unless a real platform blocker requires earlier manual evidence).
- The final QA report must explicitly identify the feature commit SHA tested, test totals, any skipped tests, provider configuration, security review findings and owner acceptance.

## Completed and owner-verified

- 7I Groq fixed-synthetic extraction, diagnostics and strict accuracy measurement; connected to Groq with local .env key; 21-case experiment exposed high negative false-positive rate and subject boundary issues. This is **NOT** permission for user memory to reach Groq.
- 7J.1 confirmation-required policy shadow: owner 18/18 focused tests PASS; one n01 live synthetic review reported approved=false, memory_writes=0.
- 7J.2 terminal-only consent controller: owner 24/24 focused tests PASS; edit/save (RAM), decline cloud consent and delete demonstrated.
- 7J.3A synthetic-only isolated SQLite ledger: owner 30/30 focused tests PASS, combined J 72/72 PASS, I 40/40 PASS, Windows WinError 32 fixed. The 30 J-focused tests are **included** in 72; 112 unique I+J tested, not 142. J3A was a synthetic demo, NOT production memory.
- The interactive J3 temp SQLite demo previously completed and removed the temporary DB with no production-memory writes and no cloud calls.
- Existing desktop production/UI behavior remains unchanged.

## Remaining implementation acceptance gates (all required)

### 7J.4 — Trusted native desktop confirmation
- Candidate card in Capri desktop with exact source, category and subject; editable, dismissible and confirmable.
- UI actions only from native trusted user gesture; no LLM/tool/chat/API-supplied consent events.
- Bound to Capri character, local session epoch, replay-resistant nonce, short expiry, and exact preview revision.
- Aborts on close, window switch (as appropriate), mode change, network/provider failure or cancellation.
- UI/IPC tests + real Windows click and keyboard manual acceptance.

### 7K — Real locally controlled Capri memory and cloud permission
- Separate audited production schema, backup/migration strategy, safe storage controls.
- Per-fact local save and independently scoped cloud permission default OFF; allow edit/delete/revoke and conflict handling.
- Groq prompt context only from explicitly opted-in records; bounded/minimized; privacy guard rechecks **on each send**.
- Satou tool output, screen, camera, files, raw logs, unknown memories and cross-character data cannot enter cloud.
- Local Qwen fallback on Groq errors, with no cloud data leak and explicit behavior when cloud permission withdrawn.
- Regression tests: permission revocation after restart, stale record replay, malicious model output, sensitivity, new profile corrections.

### 7L — Independent closure audit
- New blinded / held-out **synthetic** Indonesian evaluation, not the tuned 7H examples; measure false positives, subject exactness, abstention and false negatives separately.
- Negative contexts: roleplay, hypothetical, quote, historical statement, negation, multi-claim, ambiguity, private info, screen/tool injection.
- Repeated model runs to measure variability, privacy review, failure/no-retry behavior, cost/quota sanity; real-user data only with explicit separate opt-in, never in CI.
- Entire Python test suite (target current historical scale ~5,500 tests, actual count must be measured), .NET build and native desktop smoke test.
- One final owner Windows QA and explicit acceptance before declaring current roadmap done.

## One-command automation

Committed `scripts/run_h39_memory_roadmap_qa.py`:

```powershell
# Fast focused regression during development, includes every test named test_h39ne1e7*.py.
python -m scripts.run_h39_memory_roadmap_qa --mode quick

# Once after all features are implemented:
python -m scripts.run_h39_memory_roadmap_qa --mode final

# Inspect what would execute, without running anything:
python -m scripts.run_h39_memory_roadmap_qa --mode final --dry-run
```

The FINAL mode runs the complete Python test suite ONCE, a no-cloud offline Groq baseline, and the desktop .NET build. The runner intentionally cannot and does not call live Groq or write to production memory. Missing dotnet is a FAILURE, not a skipped success.

The GitHub Actions workflow `.github/workflows/h39-memory-roadmap-qa.yml` runs focused privacy/synthetic tests on Windows and Ubuntu and automatically executes the full Windows final QA job on pushes to `feature/h39-ne1e7-roadmap-closure*`; `workflow_dispatch` with `final_qa=true` also runs that job. CI requires the repository's GitHub Actions settings to permit workflows and runners; a committed workflow is **not evidence** that it actually ran.

## Release readiness rule

The project is NOT "done" until 7J.4 and 7K have actual integrated production implementations, 7L safety + quality measurements satisfy explicit criteria, and automated + manual tests pass. If the cost or privacy tradeoff makes cloud personal-context integration unacceptable, explicitly close the cloud experiment as NO-GO and keep Capri Groq companion stateless; do not silently lower privacy standards to force completion.

## Next working sequence

1. Audit existing Capri desktop dialog and API transport to design truly trusted UI event handling, then implement J4 and associated tests.
2. Implement 7K independent local permission store and strictly bounded cloud context with no model/database direct access; tests.
3. Implement 7L held-out metrics and one final QA; report feature readiness.
4. Owner performs one end-to-end Windows user acceptance, then move to the next roadmap.

No owner repetition of the successful J3A tests is requested; they are recorded as accepted evidence.
