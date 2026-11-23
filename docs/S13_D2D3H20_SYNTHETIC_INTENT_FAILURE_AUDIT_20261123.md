# H20 — Offline intent failure audit, no production routing change

## Input and observed baseline (2026-11-23)

The owner first validated H19 on Windows:
- 201 fast methods PASS, 2,120 full project methods PASS;
- 243 mocked H14–H17 approval/runtime cases matched;
- H7–H13 historical no-execution invariants true.

Then they ran the **explicitly AI-generated** H20 fixture:
`data/h20_synthetic_fixture/holdout.jsonl`, frozen SHA-256
fingerprint `55f981712c67`, with 120 entries, 20 per label,
60 Indonesian / 30 English / 30 mixed; **all typed**,
**zero STT**. This is *not* independent real-use holdout evidence.

Observed:
- Production S10 gate: **19/40 correct actionable** (47.5%
  recall); **7/80 unwanted candidates** (8.75% candidate rate);
  no wrong-route categories in this fixture.
- H10 shadow: **18/40 correct actionable** (45.0% recall);
  **6/80 unwanted candidates** (7.5%).
- S10 read: **6/20 correct**, screen: **13/20 correct**.
- S10 unwanted candidate counts: **5/20 command_mention,
  2/20 unsafe**, 0/20 conversation, 0/20 ambiguous.
- S10 English read: **0/5** correct (small synthetic subgroup).
- S10 by locale:
  Indonesian **10/20** correct, 1/40 unwanted;
  English **3/10** correct, 3/20 unwanted;
  mixed **6/10** correct, 3/20 unwanted.
- S10/H10 gate differences:
  * `synthetic_read_request_06`: expected local_read;
    S10 local_read, H10 abstain. The synthetic text was
    **"Coba sebutkan file apa saja yang ada di ruang kerja proyek."**
    (legitimate list request blocked by H10 shadow).
  * `synthetic_command_mention_17`: expected no tool;
    S10 local_read, H10 abstain. The synthetic text was
    **"We talked about perintah lihat daftar file dalam kelas."**
    (meta discussion blocked by H10 shadow).

These two phrases were read from the **AI-created fixture**,
not from the user's private H18 data.

Crucial interpretation:
- Candidates are not executed tools or authorized actions.
- A change that reduces unwanted candidates by one but also
  loses a valid request is **not obviously an improvement**.
- The 120 examples were generated for test convenience and
  labels are provisional. Results are regression diagnostics,
  not population accuracy, STT WER, or production safety proof.

## H20 change scope

H20 introduces an ID-only case auditor:
`satou/evaluation/intent_failure_audit_h20.py`.

It loads only **previously frozen H18-format labeled JSONL**,
evaluates the existing pure production S10 route candidate
and evaluation-only H10 request evidence, and reports:

- Correct actionable and correct non-actionable counts;
- Missed actions, wrong action class, unwanted action candidates;
- Breakdown by label, locale and typed/STT source;
- **All mismatched row IDs**, expected category and predicted
  category, plus S10/H10 gate differences;
- Existing dataset freeze digest and a declared-origin hint
  (`synthetic_declared` when all IDs start `synthetic_`,
  otherwise `user_supplied_unverified`).

No utterance text is placed in a report. IDs and hashes are not
proof of the true origin of data. A request must have its
`.freeze.json` manifest; edited or non-frozen data is rejected.

The scripts added are:
- `scripts/audit_h20_intent_errors.py`: offline command-line
  audit, `--all` or `--json` for every ID.
- `scripts/h20_one_process_tests.py`: single unittest process
  across old H14–H19 fast tests plus new H20 tests.
- `scripts/run_h20_validation.py`: one command H14–H20
  fast or full regression, four previous mock matrices,
  optional ID-only frozen analysis, and H7–H13 historical replay.
- `tests/test_h20_intent_failure_audit.py`: 11 methods.
- `tests/test_h20_batch_runner.py`: 5 methods.
- Existing H14/H18 test orchestration extended for focus `h20`.
- **No changes** to `satou/tools/structured_router_s10.py`,
  `satou/evaluation/route_evidence_h10.py`, CLI production,
  VoiceEngine, permission grants, model/STT or PC tools.

Expected fast **217 tests** (201 + 16 H20), expected full
**2,136 tests** (2,120 + 16), four existing mock audit
matrices **243 cases**. These H20 target counts still require
Windows verification.

## Windows testing

```powershell
git fetch origin
git switch --track origin/feature/s13-d2d3h20-offline-intent-failure-audit

# Fast H14–H20, one unittest process + previous safety audits
python -m scripts.run_h20_validation

# All project tests ONCE + historical H7–H13 evaluation
python -m scripts.run_h20_validation --mode full --deep
```

On the user's existing frozen **synthetic** fixture:

```powershell
python -m scripts.audit_h20_intent_errors --input data/h20_synthetic_fixture/holdout.jsonl --all

python -m scripts.run_h20_validation --mode full --deep --input data/h20_synthetic_fixture/holdout.jsonl
```

`--json` is supported for machine-readable ID-only output.
Do not paste raw JSONL containing personal utterances into
issues/chat. The script never prints raw transcript text.

The engineering runner can succeed without a dataset, but
will explicitly say `not_provided`. If `--input` is supplied
but is missing, malformed or not frozen, it must fail.

## Recommended next step after seeing all case IDs

1. **Inspect unwanted candidate IDs first**, especially
   `command_mention` and `unsafe`. A lack of execution in
   the test does not make a false-positive candidate desirable.
2. Evaluate safe paraphrases (especially read requests in
   English) in a **separate H21 shadow policy**. Avoid broad
   regex additions that also route reported/quoted commands.
3. Compare before and after on this **development fixture** and
   the historical H7–H17 mocks. Do not rename a tuned synthetic
   fixture a fresh independent holdout.
4. Gather untouched real typed/STT samples independently for
   H18 before making end-user accuracy claims.
5. Keep read-only allowlist, exact typed user confirmation and
   optional H16 path provenance intact.

There is no automatic execution, autonomous code modification,
real LLM call or authorization change in H20.
