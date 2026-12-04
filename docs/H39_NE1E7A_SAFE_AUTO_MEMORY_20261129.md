# H39-NE1E.7A — Safe Automatic Memory Approval (explicit user facts only)

Date: 2026-11-29  
Branch: `feature/h39-ne1e7a-safe-auto-memory`  
Base: `feature/h39-ne1e6b-one-shot-qa-fix`  
Status: **Windows automated QA ACCEPTED (owner log `Pasted text(20261128-171336).txt`); manual synthetic-profile behavior QA still pending. Feature OFF by default.**

## Why this milestone is narrow

Owner direction: Satou/Capri should eventually manage local memories automatically, with the user as editor/reviewer. Natural follow-up when a topic recurs and infrequent idle-initiated conversation are desired; questions should not become repetitive. Qwen local may propose semantics in a *later* guarded phase, but its confidence cannot authorize writes. Explicit user evidence, privacy veto and correction provenance remain controlling.

H39-NE1E.6B currently has 34 focused / 817 H39 / 5,270 full Python tests accepted on owner Windows (2026-11-28), and a successful .NET build, but **manual WinForms Memory Correction QA on a synthetic profile remains pending**. No NE1E.6C correction supremacy/retrieval change is attempted here. The current correction ledger remains preview/audit only.

This first automatic-management milestone intentionally reuses the existing strict, user-only `extract_suggestion` and transactional `MemorySuggestions.approve` rather than requesting new Ollama/Groq generations, raising latency or allowing model-written SQL. A small whitelist of explicit first-person preference/project/game statements can be *automatically approved* into shared `managed_memory` after a completed ordinary local turn. Ambiguous, conflicting, sensitive or duplicate candidates never overwrite existing memories.

## Configuration (all opt-in)

Set these in your local `.env` **only on a disposable synthetic profile for initial QA**:

```dotenv
SATOU_MEMORY_SUGGEST_ENABLED=true
SATOU_MEMORY_SAFE_AUTO_APPROVE_ENABLED=true
SATOU_COMPANION_AUTO_CAPTURE=false
```

The new variable defaults to `false`. The existing `SATOU_MEMORY_AUTO_SAVE_ENABLED` is **separate**: it controls the narrow conversational game auto-save flow and is not needed for this feature. `SATOU_MEMORY_CONVERSATIONAL_ENABLED` also stays separate. No UI toggle has yet been added for this new flag.

The legacy `SATOU_COMPANION_AUTO_CAPTURE=true` excludes the new auto-approval branch, avoiding simultaneous writes to incompatible fact stores; it may still enqueue suggestions for manual review.

## Implementation

- `satou/settings.py`: new default-OFF `memory_safe_auto_approve_enabled`.
- `satou/memory/safe_auto_approve_h39ne1e7a.py`: checks a **new suggestion ID**, character, exact source-derived candidate type/category/content and currently pending snapshot. Delegates the actual transaction to existing `MemorySuggestions.approve`. It has no LLM, network, SQL-write, delete/edit, historic-batch or tool API. It performs one bounded read-only same-subject legacy lookup; matching subjects remain pending instead of affecting existing direct-recall precedence.
- `satou/core/assistant.py`: integrates one opt-in promotion after a completed ordinary local `reply` or `reply_stream`. Includes deterministic direct replies; excludes explicit cloud/fast overrides, cloud fallback override, private/no-memory turns and cancelled streams. With the feature OFF, existing call contracts remain unchanged.
- `tests/test_h39ne1e7a_safe_auto_memory.py`: **25 added synthetic test methods** covering temporary SQLite, human-review conflicts, no-retention directives, idempotency, direct/stream lifecycle and cancellation. The tests are committed but **not executed/accepted on Windows yet**. No model, avatar, network or personal profile is used.

**Actual policy:** normal local user utterance -> `extract_suggestion` -> new pending fingerprint/ID -> `approve_fresh_explicit_user_fact` -> `MemorySuggestions.approve` (checks same title/content, legacy subject conflicts, curated quota) -> `managed_memory`. A duplicate previously approved/dismissed fingerprint cannot be re-enqueued, including after its curated entry was manually deleted. Conflicts remain pending for the human to review. Automatic approval never deletes or replaces legacy/curated source rows.

**Scope limitation:** fingerprint tombstones cover candidates seen via Memory Suggestions, not arbitrary historic user-authored managed-memory items that have never gone through that pipeline. A comprehensive deletion/forget-suppression ledger is still a later milestone. Human edits are supported by existing Memory Library; this first phase does not auto-update past facts or auto-resolve contradictions. Qwen semantic extraction, local memory-follow-up planner, infrequent proactive idle messages and any UI change to approve/deny new flags are separate future milestones.

## Privacy and acceptance gates

- Never derive durable facts from assistant replies, model confidence, model-generated memory, retrieved web text, screen/camera OCR or tools.
- Current opt-out phrases (e.g. "jangan simpan") skip suggestions and writes for that turn.
- Current first-person deterministic extractor rejects hypothetical/negated/multi-clause/sensitive/private-looking text. No raw personal text is logged by this new module.
- Satou/Capri share only the existing shared curated store; this does not modify private per-character experience memories.
- No cloud provider is called for auto-memory, even when Capri's chat provider is Groq. Explicit cloud turns do not trigger auto-approval.
- Accepted candidate does not need the user's popup confirmation; user can edit/delete through the existing Memory Library. Complex conflicts still require human review.

## Accepted Windows QA evidence (owner, 2026-11-28)

The owner fetched and switched to `feature/h39-ne1e7a-safe-auto-memory` and ran all four prescribed commands. Result summary extracted from `Pasted text(20261128-171336).txt`:

- Focused `test_h39ne1e7a_safe_auto_memory.py`: **25 / 25 OK** (0.613 s).
- `test_h39*.py`: **842 tests, OK (1 skipped)** (6.118 s).
- Full `python -m unittest discover -s tests -q`: **5,295 tests, OK (6 skipped)** (59.563 s).
- `dotnet build apps/satou-desktop/Satou.Desktop.csproj`: **Build succeeded** with **1 existing `CS0649`** warning at `SettingsForm.cs:89`, never-assigned `receiveFacts`.

The CLI echo, intentional `Denied`/argparse errors, virtual camera, TTS and interrupted-avatar messages inside the full-suite output belong to negative-path fixtures. Do not count them as failing tests when all three unittest final summaries say OK. Existing skip counts are unchanged. **This validates automated tests only**: no live human WinForms Memory Correction 6B confirmation or 7A synthetic-profile interactive trial is shown. Leave all optional writes disabled on real profiles until separate review.

## Windows synthetic QA commands

```powershell
git fetch origin
git switch --track origin/feature/h39-ne1e7a-safe-auto-memory
python -m unittest discover -s tests -p "test_h39ne1e7a_safe_auto_memory.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m unittest discover -s tests -q
dotnet build apps/satou-desktop/Satou.Desktop.csproj
```

Owner automated QA is now accepted as recorded above. Re-run these commands after future modifications or when investigating regressions. No .NET source was changed for this phase; build remains a regression check. Manual UI acceptance for 6B is still needed independently.

### Recommended manual tests (synthetic data only)

1. With both feature toggles OFF, ordinary chat must not write new shared memories. With suggestions ON / auto approval OFF, it must only queue suggestions.
2. With both ON, legacy auto-capture OFF, "Saya sedang mengerjakan proyek Atlas." should create one shared curated memory after the successful response, without another popup.
3. Repeating the same statement must not make a duplicate; deletion of that auto-created memory must not cause the same fingerprint to be saved again.
4. "Sepertinya ...", "Dulu ...", "Saya tidak suka ...", "jangan simpan", cloud prompts, user statements with URLs/secrets, and cancelled streams must not auto-save.
5. Existing conflicting curated entries and legacy same-subject facts must remain unchanged; new candidates stay in the review queue. Check that legacy `AtlasII` does not falsely match the different whole-word subject `Atlas`.
6. Switch Satou/Capri and verify shared memory visibility and no cross-character private experience writes.
7. Keep synthetic correction UI smoke tests for NE1E.6B separate. This milestone does **not** apply ledger corrections to direct recall.

## Planned continuation after QA

- Finish the overdue **NE1E.6B manual Windows UI acceptance** before implementing or enabling **NE1E.6C correction retrieval precedence**.
- **NE1E.7B**: optional local Qwen **proposal-only/shadow** extraction with source quoting, independent deterministic validation, false-positive measurements and no writes.
- **NE1E.7C**: guarded semantic auto-approval based on measured accuracy, versioned edits, human override/tombstones and restoration.
- **NE1E.8**: grounded natural memory-follow-ups with cooldown and anti-interrogation rules, and a separate opt-in idle-conversation scheduler (never cloud personal-memory leakage).
- Unified review UI with change history, undo, search and user-controlled retention/deletion.

This is a *safe, useful subset* of automatic memory management, not a claim that free-form Qwen-managed memory or proactive self-initiated chat is already complete.
