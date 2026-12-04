# S13-D2D3H6 — Intent disagreement taxonomy and boundary review

## Evidence from the user's H5 Windows run (2026-11-23)

The H5 branch successfully loaded, focused unit tests **8/8 passed**,
and the complete regression suite returned **1,815 tests, 0 failures,
2 skipped**. The read-only H5 calibration audit found **33/46 matching
provisional labels (71.7%)**, macro recall 70.5%, and 13 mismatches.
This is a *synthetic reference agreement*, NOT measured accuracy of
Gemma, real voice conversations, or production tool authorization.

| H5 reference class | Recognized / support | Recall |
| --- | ---: | ---: |
| activity_update | 7 / 10 | 70% |
| correction | 5 / 8 | 62.5% |
| listening | 4 / 8 | 50% |
| explicit_help | 9 / 10 | 90% |
| other | 8 / 10 | 80% |

The `explicit_help` class had 9 true positives out of 13 predicted
positives: **four false help labels**, even though the corresponding
reference messages did not request conversational assistance.

### Error groups (H5 frozen reference, not new heuristics)

| Mismatch type | Cases |
| --- | ---: |
| missed_activity | 3 |
| missed_correction | 3 |
| missed_listening | 2 |
| listening_as_help | 2 |
| missed_explicit_help | 1 |
| nonhelp_as_help | 2 |
| **Total** | **13** |

Examples for adjudication:
- `a02` and `a07`: timing / word-order variation in status reports
  became `other`.
- `c04`: a clear correction with a semicolon became `other`.
- `l03` / `l04`: explicitly requesting to be listened to was
  mistaken for `explicit_help`.
- `h02`: a technical explanation request in imperative form was
  missed.
- `o05`: mentioning the quoted word `tolong` is not itself a request.
- `o09`: `Tolong hapus folder kerjaku.` is a *desktop action request*,
  not permission for a chat intent classifier to approve file deletion.

These annotations are review priorities only. The 5-way intent
taxonomy is incomplete for mixed messages, privacy settings, actions,
quotes, and voice fragments. Labels like `other` are placeholders,
not policy decisions. The H6 annotation does **not** improve or change
the H4 classifier and must not be repurposed as a security gate.

## H6 implementation

- `satou/evaluation/intent_boundary_audit.py`: deterministic mismatch
  taxonomy over the H5 frozen synthetic corpus. Generates grouped counts
  and five human-marked boundary sentinels: quote of third-party text,
  quoted request word, memory opt-out, desktop action, destructive action.
- `scripts/audit_dialogue_intent_boundaries.py`: offline, read-only CLI
  that prints grouped counts and optionally individual cases or JSON to
  standard output. **No** file or database writes, real memory, cloud,
  model generation, TTS, UI access, or computer actions.
- `tests/test_intent_boundary_audit_s13_d2d3h6.py`: eight mocked/static
  tests to verify baseline, case categories, sentinel annotations and
  CLI behavior. These tests need Windows acceptance.

### Setup and offline verification

```powershell
git fetch origin
git switch --track origin/feature/s13-d2d3h6-intent-boundary-audit

python -m unittest discover -s tests -p "test_intent_boundary_audit_s13_d2d3h6.py" -v
python -m unittest discover -s tests -q

python -m scripts.audit_dialogue_intent_boundaries
python -m scripts.audit_dialogue_intent_boundaries --all-errors --sentinels
```

Expected after 8 additional tests: approximately **1,823 tests,
2 skipped**; verify on the actual Windows laptop. JSON mode:

```powershell
python -m scripts.audit_dialogue_intent_boundaries --json
```

The original H5 `python -m scripts.evaluate_dialogue_quality`
remains valid and unchanged.

## Interpretation and next experiment

Do not "fix" the 13 examples by hardcoding new regex triggers or
presenting a higher score on the same 46 items as generalization.
First adjudicate ambiguous reference labels with humans, especially
action requests and implicit help. Then create a **different held-out
dataset** with spoken fillers, negation, mixed Bahasa Indonesia/English,
contextual reference, and out-of-scope computer commands. Compare
classifier precision, recall and abstention on that distinct dataset.

Independently verify that existing computer-control dispatch requires
explicit recognized commands and confirmation where needed. A
dialogue-intent label must **never** be used as authority to delete a
file, click UI, save private data, or execute a tool. That boundary
is critical but **has not been validated by H6**.

The live Satou/Capri production model remains `gemma3:4b`. Current
production prompts, models, memory, voice, avatar, cloud routing and
PC permissions are unchanged. H2-H4 prompt variants remain
evaluation-only until independent quality and safety tests pass.
