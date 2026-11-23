# S13-D2D3H.10 — Request evidence and abstention review

## H9 Windows evidence (2026-11-23)

The developer ran the H9 branch and verified:
- 10/10 focused H9 tests OK
- Full regression **1,852 tests OK, 2 skipped**
- H9's 53 fictional inputs: current S10.3 **27/53**, H8 **34/53**,
  H9 **41/53**, with provisional human-authored labels only
- By group: `direct` 18/19 -> 6/19 -> 15/19;
  `reported` 0/12 -> 12/12 -> 12/12;
  `leading-meta` 0/8 -> 2/8 -> 0/8;
  `conversation` 1/6 -> 6/6 -> 6/6;
  `unsafe` 5/5 -> 5/5 -> 5/5;
  `screen` 3/3 -> 3/3 -> 3/3.
- H9 still had **12 mismatches**:
  four valid (perhaps implicit or unsupported) read-only requests that
  did not produce `local_read`, and eight *leading-meta* sentences
  that did produce `local_read` despite being examples or quotations.

It would be misleading to claim a 77.4% real-world intent accuracy:
the corpus is synthetic, labels provisional, and the candidate gate
is not the user's authorization to operate the computer.

## H10 is not another production regex patch

H10 compares **three dispositions**:

- `candidate`: the original S10.3 candidate remains. The separate
  real tool allowlist and typed consent are still mandatory.
- `abstain`: there is evidence the phrase is a quotation,
  metalinguistic example, negation, or unsupported plausible
  request. Do not propose or execute a tool; obtain more context
  only if the conversational flow justifies it.
- `no_route`: no supported tool route (for example, general
  conversation, explanations, or unsafe multi-action requests).

The evaluation module does not promote any new tool candidate.
It compares the unchanged S10.3, H8 and H9 outcomes and separately
records **mention/reporting**, **metalinguistic context**, and
**negation** cues. These cues are explainable but are still brittle:
they are deliberately not described as semantic understanding.
Errors on existing corpora remain evidence of limitations.

On the H9 hard negatives, the H10 hypothesis is that
`Cek status komputer adalah contoh perintah` and
`Aku minta kamu cek status komputer adalah kalimat di buku`
should trigger `abstain`, not offer a tool proposal.
On legitimate explicit requests, a `candidate` remains available.
On `Tampilkan informasi sistem` the original S10.3 never
recognized a local-read candidate: H10 surfaces a **coverage-gap
abstention** and does NOT silently add new capability.

## Independent synthetic review and safeguards

Three new files:
- `satou/evaluation/route_evidence_h10.py`: deterministic,
  offline and pure evidence-driven tri-state disposition (35
  new fictional messages covering direct requests, metalinguistic
  mentions, reported speech, ambiguity, unsafe actions and screen)
- `scripts/evaluate_request_evidence_h10.py`: prints review reasons
  and all mismatches; optional `--all` or `--json`
- `tests/test_request_evidence_s13_d2d3h10.py`: eleven tests, including
  no-new-route invariants, observed metadata conflicts, direct
  request preservation, screens, and mocked no-tool execution.

No changes to:
`satou/tools/structured_router_s10.py`,
`satou/voice/engine.py`, `.env`, voice approval, real memory,
persona, Satou/Capri model, Ollama routing, avatar, screen search,
or user data. H10 must not be imported by production code.

**Provisional warning:** The new 35 examples were written to examine
categories under consideration. This is not an independent real
spoken-conversation benchmark or a proof the rule generalizes.
The evaluator intentionally prints failures rather than forcing all
cases to pass. The optional \`--prior-h9\` view reuses the old 53 H9
reference inputs to count retained legitimate requests, suppressed
legitimate requests, and unwanted candidates. These are **retrospective**
figures and must not be treated as independent validation. New support for tool actions would require separate
production review, STT tests, permission-flow tests, and rollback.

## Windows validation

```powershell
git fetch origin
git switch --track origin/feature/s13-d2d3h10-request-evidence-abstain

python -m py_compile satou/evaluation/route_evidence_h10.py scripts/evaluate_request_evidence_h10.py tests/test_request_evidence_s13_d2d3h10.py

python -m unittest discover -s tests -p "test_request_evidence_s13_d2d3h10.py" -v
python -m unittest discover -s tests -q

python -m scripts.evaluate_request_evidence_h10
python -m scripts.evaluate_request_evidence_h10 --errors
python -m scripts.evaluate_request_evidence_h10 --prior-h9
```

After eleven new unit tests, target full regression is approximately
**1,863 tests, 2 skipped** (not yet verified on the user's Windows
machine). The script only prints synthetic evidence and does not
call a model, run PC commands, ask for approval or modify files.

For the complete synthetic review:

```powershell
python -m scripts.evaluate_request_evidence_h10 --all
```

## Next architecture decision

Do not decide on production solely because command-like mentions
now `abstain`. Confirm legitimate imperative, indirect, voice,
multilingual, screen and question-shaped requests remain usable;
carefully distinguish a non-action discussion from an actionable
request, including cases where the user mixes both in one utterance.
The final action boundary must remain external to the LLM and
must NOT treat a chat-intent label or claimed model certainty
as execution permission.

After this audit, prefer a formal typed **intent/proposal/approval**
interface with clear abstention and audit traces over repeatedly
stacking ad hoc regex checks. Keep the natural companion-response
quality evaluation separate from desktop-control eligibility.
