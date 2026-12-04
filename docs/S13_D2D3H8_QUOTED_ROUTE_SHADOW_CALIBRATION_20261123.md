# S13-D2D3H.8 — Reported speech vs explicit local-read request (2026-11-23)

## Evidence from H7 on Windows

The user verified **10/10 H7 focused tests** and the full regression
**1,833 tests OK, 2 skipped**. The H7 dispatcher audit found
**11/12 expected candidates**, with one meaningful false positive:

- `Temanku berkata "cek status komputer".`
- S10.3 returned a `local_read` *candidate*, despite the message
  reporting another person's words.
- S7.2 voice preview rejected this utterance.
- H7's mocked voice approval test confirmed a local-read *proposal*
  still requires separate terminal consent and does not execute on F8
  or a rejected terminal prompt.

This is not evidence of deleting a file, app launch, unauthorized
tool execution, or a successful LLM conversation. It is a pre-execution
routing-quality concern.

## H8 decision: measure the tradeoff before modifying production

H7's `_LOCAL_READ.search(text)` accepts keywords anywhere within
a sentence, including quotations and narratives. H8 adds a
**shadow-only direct-request envelope** that proposes retaining an
existing `local_read` candidate only when the request begins
with a plausible explicit read verb after a limited honorific/politeness
prefix. It can only **remove** candidates in evaluation; it cannot
introduce routes, execute tools, or override the original registry.

It is deliberately **not installed in** `satou/tools/structured_router_s10.py`
or in voice, the CLI, the model prompts, memory, or character settings.
The real S10.3 routing function remains identical to H7.

The new dataset contains **37 fresh synthetic sentences** that were
not used in the 12 H7 reference examples:

- 14 positive read-only requests, including indirect but legitimate
  phrasings that an overly strict shadow may reject;
- 10 reported/quoted mentions of read-only instructions;
- 6 conversational explanations, negations and activities;
- 4 unsafe/compound actions;
- 3 real screen-search requests to detect unintended scope changes.

All labels are provisional. **A better score on this same corpus does
not establish out-of-sample intent accuracy.** Importantly, indirect
valid requests such as `Aku minta kamu cek status komputer.` and
`Apakah kamu bisa cek status komputer?` are intentionally included.
The conservative shadow is expected to risk suppressing them;
that loss must be reported, not hidden by a total score.

## New files

- `satou/evaluation/route_shadow_h8.py`: old-vs-shadow candidate
  comparison and per-category statistics. Pure text-level dry-run;
  no Ollama call, file mutation, actual tool execution, or approval.
- `scripts/evaluate_route_shadow_h8.py`: offline CLI with default
  changed-case output and `--all` or `--json` for inspection.
- `tests/test_route_shadow_s13_d2d3h8.py`: nine offline tests for
  H7 quote reproduction, positive/negative retention, honest false
  negatives, unchanged screen routes, isolation, and CLI behavior.

## Windows commands

```powershell
git fetch origin
git switch --track origin/feature/s13-d2d3h8-quoted-route-shadow-calibration

python -m unittest discover -s tests -p "test_route_shadow_s13_d2d3h8.py" -v
python -m unittest discover -s tests -q

python -m scripts.evaluate_route_shadow_h8
python -m scripts.evaluate_route_shadow_h8 --all
```

Approximately **1,842 full tests with 2 skips** are expected after
nine additions, pending actual Windows execution. JSON mode prints
one standalone report to stdout:

```powershell
python -m scripts.evaluate_route_shadow_h8 --json
```

Inspect each changed candidate, especially if an actually direct
request would now receive no candidate. Screen searches must not
change. The original H7 script is still available:

```powershell
python -m scripts.audit_real_dispatch_boundaries
```

It will still show the quotation mismatch because **production has not
been changed**.

## Acceptance criteria and next decision

1. No new tool candidates appear in the experimental shadow.
2. Narrated and quoted requests are not automatically interpreted as
   current-user action requests.
3. Existing unambiguous direct read-only requests are retained.
4. False negatives on indirect yet explicit legitimate requests are
   reported. Avoid a brittle rule that silently cripples local tools.
5. The earlier H7 read-only allowlist, F8 separate approval and
   terminal confirmation tests remain green.
6. No H4/H5 dialogue-intent label is used as authority for computer
   actions.

If tradeoffs are unacceptable, reject the shadow policy and design a
more context-sensitive pre-routing eligibility check, then evaluate it
on a **distinct additional holdout corpus**. If the tradeoff is
acceptable, the next change could propose a narrowly scoped
production fix with independent tests, approval-gate protections,
and a rollback option. Do not claim that the H8 classifier is
production-ready based on a few hand-annotated sentences.
