# H39-NE1E.7L — Capri Natural Memory Manual Feature Closure / Audit Record

Date: 2026-11-29 (Asia/Jakarta)
Branch: `feature/h39-ne1e7-roadmap-closure-qa`
Scope: Capri Natural Memory J.4 (trusted native review), K.1–K.2 (local manual consent + opt-in cloud context), L (independent QA and release decision)

## Owner Windows end-to-end evidence — ACCEPTED MANUAL MEMORY PATH

The owner pulled the branch up to `bb255513`, then started `.\Start-Capri-Full.cmd`. Voice, avatar, Python and .NET desktop all launched and built. The user reported success and provided these exact relevant action sequences:

```text
action=list           stage=list      result=accepted ack=queued
action=prepare_add    stage=review    result=accepted ack=queued
action=confirm        stage=recorded  result=accepted ack=queued
action=list           stage=list      result=accepted ack=queued
action=prepare_share  stage=review    result=accepted ack=queued
action=cancel         stage=cancelled result=accepted ack=queued
action=prepare_share  stage=review    result=accepted ack=queued
action=confirm        stage=recorded  result=accepted ack=queued
action=list           stage=list      result=accepted ack=queued
action=prepare_revoke stage=review    result=accepted ack=queued
action=confirm        stage=recorded  result=accepted ack=queued
action=list           stage=list      result=accepted ack=queued
action=prepare_delete stage=review    result=accepted ack=queued
action=confirm        stage=recorded  result=accepted ack=queued
action=list           stage=list      result=accepted ack=queued
```

This demonstrates **native Capri Memory** review for one harmless synthetic entry: add, reject share, accept share, revoke share, delete, and refresh list. A preceding owner Windows test also confirmed the two-button native `Konfirmasi/Batal` dialog. The record is explicit about the evidence: an ACK means the Python handler accepted the action; the owner's manual "sudah berhasil" supports the observed list/status behavior. The test did **not** enable global Groq sharing or inspect a real outgoing Groq HTTP payload.

Desktop build showed one non-fatal `CS0649` warning for an unrelated legacy `SettingsForm.receiveFacts` field. The Python `RequestsDependencyWarning` from a locally mismatched requests/urllib3 stack is not a Capri Memory state-machine failure.

## Privacy / consent policy accepted for MANUAL memory

- No automatic extraction or auto-save from real chats, voice, screen, camera, tools, files or Satou assistant memory.
- The owner types an individual short fact and confirms a preview by deliberate native `Konfirmasi` click; default local-only.
- Cloud sharing needs a separate per-fact confirmation **and** globally enabled Groq memory-context switch; default global OFF.
- All Groq memory retrieval uses a **separate SQLite read-only** connection with `mode=ro`, `query_only=ON`, no file creation or schema changes, capped at 2 approved facts, with conservative subject + privacy checks.
- A change in effective consent causes previous Groq conversation history to be cleared before constructing the next payload, since older replies can echo a now-revoked memory. Consent is checked again before transport.
- Revoke/delete is effective for **future** sends only; content already transmitted to Groq cannot be recalled. The cloud provider's storage/retention terms are not certified by these local tests.
- SQLite at rest is not encrypted. Avoid real secrets, workplace data, personal identifiers, health data, passwords and private documents. Pattern filters are imperfect; this is explicitly disclosed by the desktop UI.
- The CLI, model output and tool calls cannot directly authorize a local consent action. Owner's native GUI event and single-use Python token/nonce remain required.

## Quality / 7L objective status

Held-out evaluation: `satou/evaluation/heldout_capri_memory_h39ne1e7l.py`, `scripts/evaluate_capri_memory_heldout_h39ne1e7l.py` includes 32 **new fixed synthetic Indonesian** cases: 16 positives, 16 negative/hypothetical/roleplay/quote/negation cases. Offline test mode and unit tests establish fixture/schema, input isolation, scoring and safety gates. They **do not measure actual live Groq accuracy**.

Prior fixed-synthetic Groq audit exposed false positive candidate proposals on negative contexts and subject-boundary errors on novel positives. Thus **NO-GO for automatic natural memory extraction from real chat** remains the conservative release decision. This must NOT be described as completing automatic natural memory.

## QA evidence and current automated gate

- The owner previously confirmed J3A 30/30, combined J 72/72 and I 40/40. The newer owner branch quick memory suite (444 tests) and .NET build also passed, before K.2.
- GitHub Actions targeted memory regression on Windows and Ubuntu completed SUCCESS on K.2 commit `0ee9e2c` (14 new simulated cloud privacy tests included). See https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46188262953.
- The full historical Python suite on that CI run had 5 Windows temporary-path alias assertion failures (8.3 short path vs long path) and 44 missing optional `numpy`/`Pillow` import errors; separate from targeted Capri memory. .NET build and offline Groq baseline passed.
- Follow-up commits updated these **five test assertions only** to compare file identity via `os.path.samefile`; the final CI workflow now installs `numpy` and `Pillow` for the full historical test suite. This is a QA-environment fix, not a runtime change. **Do not claim that full-suite rerun passed before checking its run conclusion.**
- Latest full and focused CI verification: https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/workflows/h39-memory-roadmap-qa.yml . Results must be checked against the current tested commit SHA.

## Closure decision and handoff

**ACCEPTED / ready for controlled, local use:** Capri MANUAL memory review, save/list, cloud-per-fact local flag, revoke/delete, native popup, and local-only default. The owner's Windows acceptance is recorded.

**SECURITY HARDENING IMPLEMENTED / automatic verification ongoing:** read-only outbound memory reader, historical cloud-response invalidation on consent changes, mock-provider payload tests, global permission check, full Python/desktop CI environment correction. The owner has not done a real network payload inspection; keep global Groq memory-context sharing OFF unless explicitly opting into a separate, bounded synthetic-only verification.

**NOT ACCEPTED / NO-GO:** automatic storage of extracted real-chat memories. A blind model benchmark, genuine local preview-only consent pipeline, and explicit privacy approval would be required before that feature is considered.

**Next roadmap:** another non-memory Capri milestone can be selected once remaining automated CI issues are separately documented. Do not conflate the scope of this accepted manual feature with autonomous long-term AI personality/recall.

All evidence here comes from owner Windows observations, recorded source changes, or tests with synthetic data. No private memories or live Groq secrets are copied into this document.


## Owner final Windows and Groq synthetic audit — received 2026-11-29

The owner ran the latest closure branch locally; exact results from PowerShell
\`Pasted text(20261129-022444).txt\` (the 32 test utterances are
synthetic; do not treat them as autobiographical facts):

| Gate | Observed |
| --- | --- |
| Focused \`test_h39ne1e7*.py\` | **475/475 OK**, 1.728 s |
| Full Python unit regression | **5,745 tests OK, 6 skipped**, 42.964 s |
| Offline H39-7I Python fixed baseline | 60 cases; cloud_calls=0; **not** Groq quality |
| Offline H39-7L held-out fixture audit | 32 defined (16 positive / 16 negative); cloud_calls=0 |
| .NET 10 desktop build | PASS; one nonfatal \`CS0649\` warning |
| Local bundled final runner | 3/3 steps PASS; cloud_calls=0 |
| **Explicit consented live Groq held-out 7L** | **32 calls** on **fixed synthetic text only**; see below |

Live held-out 7L counts (these are **observations**, not test-suite failure):
- Positive cases: **10 strict exact**, **6 wrong category/subject**, **0 missed**.
  Strict exact rate = **10/16 = 62.5%**.
- Negative cases: **10 correct abstentions**, **5 false positives**,
  **1 provider failure (unscored)**. On scored negatives, FPR =
  **5/15 = 33.3%**, or 5/16 if including the unscored failure only as a
  denominator (not a valid estimator). Never present provider failures
  as correct negative abstentions.
- Model outputs were not automatically persisted or granted user consent.
  The final message confirms NO REAL USER CONTEXT uploaded.

**Release decision:** Manual, locally confirmed Capri Memory is **GO** within
the documented local/plaintext limitations; Groq **automatic** long-term
memory extraction remains **NO-GO** due to false positives/subject errors
and absence of user-trusted real-chat review. The held-out audit strengthens
that boundary; it does not justify auto-save or global cloud opt-in. The
provider retention policy and outbound live context sharing were not
independently inspected in this run. This milestone is closed for the manual
feature only; do not suggest repeating the 5,745 unit tests without changes.
