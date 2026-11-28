# H39-NE1E.7J.2 — Local Terminal Consent Prototype (Synthetic-Only)

Date: 2026-11-29
Branch: `feature/h39-ne1e7j2-terminal-consent-prototype`
Base: `feature/h39-ne1e7j1-review-required-shadow`
Status: OWNER WINDOWS FOCUSED QA PASSED (24/24) AND TERMINAL UX ACCEPTED; NOT PRODUCTION

## Owner Windows checkpoint — J1

From the owner PowerShell output:

- `feature/h39-ne1e7j1-review-required-shadow` checked out correctly.
- **18/18** new `test_h39ne1e7j1_review_required_shadow.py` PASS.
- Offline 60-case baseline unmodified and no cloud calls.
- One fixed synthetic `n01` Groq request: `GROQ_KEY_SOURCE=local_env_loaded`, `reason=untrusted_proposal`, `kind=project`, `subject_relation=exact`, strict_correct=1; no provider errors.
- `REVIEW_CASE n01 status=review_required reason=needs_explicit_user_confirmation approved=false`.
- `REVIEW_SHADOW review_required=1 blocked=0 no_candidate=0 memory_writes=0 approvals=0`.
- Earlier `n01` run in 7I.3 was `overextended`; this discrepancy is a measured model-output variation, not a new Groq fix.
- J1 is accepted as a scoped synthetic review checkpoint, **not** a real personal memory management feature.

## J2 implemented, precisely scoped

New `satou/memory/local_consent_prototype_h39ne1e7j2.py`: **in-RAM, isolated synthetic consent lifecycle** built on top of J1's `review_required` gate. It cannot accept arbitrary real user text: the only evidence is fixed H39-7H synthetic case IDs and validated source-bound Groq verdicts.

- `open_review`: create an unpredictable per-review token and digest binding **exact previewed category, source sentence, subject, case ID**. A digest alone is not authentication.
- `amend`: manual change to another literal source substring, with explicit `UBAH` action. Rotates token and digest, requiring an additional `SIMPAN` confirmation to prevent stale-preview approval.
- `save_local`: requires an exact matching token, digest and independent exact `SIMPAN` action. Holds an immutable synthetic record **in this Python process's RAM only**; NO SQLite.
- `reject`: `TOLAK`, consume pending token and tombstone the synthetic case for this controller lifetime.
- `grant_cloud`: **separate** exact `BAGIKAN KE GROQ` confirmation, bound to the already-confirmed local record and source fingerprint, default OFF. The result is ONLY an in-RAM consent flag, **not an actual request or transferable cloud authorization**.
- `revoke_cloud`: `CABUT IZIN`; `delete_local`: `HAPUS`; `invalidate_session` clears ephemeral pending+saved state and invalidates handles.
- Duplicate pending reviews, replayed tokens, forged source, mismatched previews, invalid edits, deleted records, unknown IDs and provider errors cannot silently become confirmations.
- Never print unpredictable tokens, fingerprints or raw real user conversations to reports.

New `scripts/demo_local_memory_confirmation_h39ne1e7j2.py`: a hands-on **LOCAL KEYBOARD** simulated UX restricted to `n01` and `a01`, both pre-existing fake examples. `--interactive` is mandatory for any keyboard input; without it the command does nothing. The demo uses a fixed, pre-validated synthetic proposal, NOT an actual Groq call and NOT a claim of Groq accuracy.

- Displays exact synthetic source and candidate before prompting.
- Human can `SIMPAN`, `UBAH`, or `TOLAK`.
- After `SIMPAN`, an additional local prompt asks `BAGIKAN KE GROQ` separately. The default is NO.
- An optional third prompt allows `CABUT IZIN` or `HAPUS`.
- Ending the Python process discards every simulated record/consent.
- This is NOT an authenticated desktop event. An untrusted model or app extension must never be given a method to call the state machine directly. Real desktop host user-action provenance and IPC owner binding require separate work.

New `tests/test_h39ne1e7j2_terminal_consent_prototype.py` adds **24 focused unit tests**, all offline with synthetic fixtures and mocked keyboard input. No changes to original cloud provider, Qwen, Satou tools, camera, screen, Groq chat, production memory, existing auto-save or desktop application.

## Windows QA

In PowerShell from the repository root:

```powershell
git fetch origin
git switch --track origin/feature/h39-ne1e7j2-terminal-consent-prototype

# Focused J2 lifecycle tests: target 24/24.
python -m unittest discover -s tests -p "test_h39ne1e7j2_terminal_consent_prototype.py" -v

# Regression suites from J1/I3/I: target 18 + 11 + 29.
python -m unittest discover -s tests -p "test_h39ne1e7j1_review_required_shadow.py" -v
python -m unittest discover -s tests -p "test_h39ne1e7i3_subject_span_diagnostics.py" -v
python -m unittest discover -s tests -p "test_h39ne1e7i_groq_memory_shadow.py" -v

# Offline fixed 60-case baseline remains unchanged:
python -m scripts.evaluate_groq_memory_shadow_h39ne1e7i --diagnostics --review-shadow
```

To manually simulate the *local* approval experience **without any cloud calls or persistent writes**:

```powershell
python -m scripts.demo_local_memory_confirmation_h39ne1e7j2 --case n01 --interactive
```

Recommended try: at first prompt type `UBAH`, enter `Rainfall` as amended subject; then `SIMPAN`; press Enter to decline the independent cloud sharing permission; finally `HAPUS` to delete the simulated record. Observe `database_writes=0` and `cloud_requests=0`.

For an ambiguous roleplay example, run:

```powershell
python -m scripts.demo_local_memory_confirmation_h39ne1e7j2 --case a01 --interactive
```

Try `TOLAK`. Output only shows synthetic fake text; NO actual private input is allowed.

The demo does NOT verify whether Groq is reachable or whether ZDR is enabled. There is no production memory sharing or saving in this milestone.

## Owner Windows acceptance — 2026-11-29

The owner confirmed **24/24 tests PASS** and successfully exercised the J2 interactive terminal path on fixed synthetic n01: `UBAH` subject to `Rainfall`, `SIMPAN` locally, deny Groq sharing by Enter, then `HAPUS`. Final counters `pending=0 local_confirmed=0 groq_share_opted_in=0 tombstones=1 database_writes=0 cloud_requests=0`. This is scoped terminal-demo acceptance only. No real Capri memories, cloud requests, or production database writes occurred.

The next completed code milestone is J3, documented in `docs/H39_NE1E7J3_SYNTHETIC_SQLITE_CONSENT_LEDGER_20261129.md`. It adds an isolated **fixed-synthetic SQLite test ledger**, not production memory storage.

## Remaining gates (7J.3 → 7K)

1. **Trusted Desktop UX / IPC origin proof**: server-side, authenticated, owner/session-bound events from a direct user click only, nonce expiry, click-replay rejection, per-character consistency. Never infer consent from user model text, model-suggested commands, or cloud responses.
2. **Real consent ledger**: SQLite schema separately scoped to Capri and independent permission per fact. Local validation/edits/tombstones/correction/revocation; migrations and backups before changing production storage. No implicit access to Satou private memories.
3. **Restricted cloud outbound memory context**: allowlist, text preview, individual permission, minimal bounded payload and strict cloud adapter that cannot read files or query stores itself. Enforce ZDR policy as user-attested; don't claim cryptographic guarantee.
4. **Long-running QA**: negative + positive held-out Indonesian data, session reset/restart, fail-closed provider errors, cloud quota/cost caps, .NET UI regression, and explicit owner Windows acceptance.

Do not claim a working personalized Capri memory from the J2 demo. The reliable work accomplished in J2 is a **local confirmation contract and UX simulator**, not a production feature.
