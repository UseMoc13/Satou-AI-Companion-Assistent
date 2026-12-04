# H39-NE1E.6B — Local Desktop Memory Correction UI

Date: 2026-11-28  
Branch: `feature/h39-ne1e6b-one-shot-qa-fix` (QA fix based on `feature/h39-ne1e6b-desktop-memory-correction-ui`)  
Base: `feature/h39-ne1e6a-trusted-terminal-correction-ledger`  
Status: **Windows automated QA ACCEPTED on 2026-11-28 (post-hotfix); manual WinForms interaction review on synthetic profile remains pending.**

## Incoming QA / accepted checkpoint

From the owner Windows QA in `Pasted text(20261128-161715).txt`:

- NE1E.6A focused **36/36 OK**.
- H39 regressions **783 tests, 1 skipped, OK**.
- Entire Python **5,236 tests, 6 skipped, OK**.
- .NET desktop build **succeeded** with one unrelated warning `CS0649` (`SettingsForm.receiveFacts` was never assigned).

The original NE1E.6B Windows run executed **32 focused / 815 H39 / 5,268 full Python** with one shared failing test. The owner hotfix re-test `Pasted text(20261128-163902).txt` VERIFIED **34/34 focused OK; 817 H39 OK (1 skipped); 5,270 full Python OK (6 skipped); .NET desktop build succeeded (one pre-existing `CS0649` warning)**. No other unit-test failures remain in that run. The visible UI behavior has not yet been manually accepted.

## Implementation scope

This is a local UI continuation of NE1E.6A. In Settings → **Memory Library**, the **Memory Correction** section lets a human manually:

1. Load existing user `companion_facts` project/likes rows, and SHARED curated `managed_memory` project/preference rows (20/24 bounded).
2. Select one old legacy fact, one new curated fact, and type a **complete matching subject**.
3. Review the two actual source statements locally. The Python owner generates a fresh one-shot challenge, 120-second expiry and opaque token. The person types the challenge *again* in a local modal WinForms dialog.
4. If the actual records remain byte-for-byte identical to the reviewed snapshots, the owner process appends a decision receipt through NE1E.6A's ledger. No source row changes.
5. Load bounded append-only correction history and select a currently active confirmation for a separate, newly challenged revocation.

Settings UI never opens SQLite or creates a second voice/cloud pipeline; all requests go to the existing managed avatar→`VisualVoiceFeed`→`VoiceEngine` owner loop. The reader only parses and enqueues and does not authorize anything. The owner rechecks strict packet schema, current character, voice idle, no live workers and matching registered child feed. On voice/chat/tool interruption, character switch, close/quit or invalid challenge, pending approval is invalidated; pending approval is also lost on process restart and expires even if the window cannot send Cancel.

- **No automatic memory supremacy**: confirmation does NOT change retrieval, direct recall, prompts, or answer content.
- No cloud/Groq/Ollama, screen, camera, operating system tool or model API calls. No model/voice/gesture command route creates a correction request.
- Only specifically user-owned legacy facts and shared curated records are eligible; character experiences are not replaceable. Complete proper-name matching and NE1E.3a status conflict constraints are still enforced.
- IPC results containing actual memory text are sent ONLY to the managed local desktop over inherited local stdio; no raw text or receipt is written to general diagnostics logs. Since the SQLite file and local process are not encrypted, do not treat this as protection from other local processes or administrators.
- Duplicate JSON fields are rejected, including in nested request payloads.
- The user's manually confirmed `CONFIRM` / `REVOKE` string is a meaningful UI barrier, **not cryptographic OS/user attestation**. Another local process controlling the desktop child or Python process could attempt forgery; do not expose this protocol remotely or grant it to a model.
- Source hashes bind source values and metadata, but cannot detect ABA edit→revert to exact old fields. True per-row monotonic revision counters, code signing and OS-backed provenance are separate future milestones.
- The button text must not claim that a decision changes facts. This is intentionally a *review and audit* workflow only.

## Added and updated files

- New `satou/memory/desktop_correction_h39ne1e6b.py`: strict closed-schema message validation, bounded list, one-shot token/TTL/session, confirm and revoke ledger operations.
- New `tests/test_h39ne1e6b_desktop_correction_ui.py`: 34 synthetic tests for scope, exact preview, token replay, wrong or expired challenge, source modification, history and rollback.
- Updated `satou/desktop_bridge/voice_feed.py`: new correction callback, validated ingress and compact local result.
- Updated `satou/cli.py`: wire only the managed voice owner event queue.
- Updated `satou/voice/engine.py`: idle-only owner handling and invalidation on character switch or quit.
- Updated `apps/satou-desktop/AvatarForm.cs`: Settings callback and local correction result routing.
- Updated `apps/satou-desktop/SettingsForm.cs`: in-page review/confirm/revoke interface and modal challenge input.

## Windows QA (do not point manual demo at real memory until approved)

```powershell
# From repo root
# git fetch origin
# git switch --track origin/feature/h39-ne1e6b-one-shot-qa-fix
python -m unittest discover -s tests -p "test_h39ne1e6b_desktop_correction_ui.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m unittest discover -s tests -q
dotnet build apps/satou-desktop/Satou.Desktop.csproj
```

### Manual acceptance (ONLY on fake/test SQLite profile, after the above passes)

- Launch managed UI (`python -m satou.cli --voice --avatar --character capri` in an isolated test workspace if supported by installed setup), open **Settings → Memory Library → Memory Correction**. Note this does not create a new top-level Settings page.
- Load old/shared lists, select two synthetic Atlas statements with opposite current status, type subject `Atlas`, open preview, then Cancel: **no ledger event**.
- Repeat and type the exact fresh challenge: **one confirm** event; original two facts unchanged; direct recall still original.
- Try confirming two times, confirm after editing a source, and confirm after 120 seconds: all denied. Revoke one active decision with its *own* challenge; the event remains in history with revoked state.
- Switch Satou↔Capri while review is pending, hide/close Settings, or restart the desktop before completing review: old token cannot be used. UI should never continue a stale challenge.
- Voice recording, tool activity and assistant response processing must block correction writes. Chat or model-generated `CONFIRM` must never create decisions.
- .NET build warning CS0649 is previously observed unrelated legacy code, not a pass/fail for the new UI.

## 2026-11-28 Windows QA finding and fail-closed test correction

Owner run `Pasted text(20261128-163437).txt` on the original NE1E.6B branch:

- Focused: **32 executed, 1 error** (`test_preview_new_selection_invalidates_old`).
- H39: **815 executed, 1 error, 1 skipped**.
- All Python: **5,268 executed, 1 error, 6 skipped**.
- .NET desktop: **build succeeded** with existing `CS0649` warning on `SettingsForm.receiveFacts`.
- All three Python errors are the **same failing test**, not three independent defects.

Root cause: the test first opened preview A, then preview B, then tried to confirm **stale A** and expected B to remain valid. The owner-side `DesktopCorrectionController.handle` deliberately consumes **any** pending approval immediately before it validates token and challenge. Thus the rejected stale A attempt ALSO revokes B. This is consistent with the existing `test_wrong_token_consumes_pending`, and makes retries require a newly reviewed challenge.

Fix branch: `feature/h39-ne1e6b-one-shot-qa-fix`. **No production controller, memory store, UI or cloud code changed**. The contradictory test is updated to assert fail-closed behavior; two positive/recovery tests ensure B works if A was not attempted and a fresh C can be approved after the invalid attempt. There are now **34 focused tests**, with **817 H39** (1 skipped) and **5,270 full Python** (6 skipped). All of these counts were VERIFIED by the owner Windows run `Pasted text(20261128-163902).txt`.

**Do not weaken production logic to make a test green**. An invalid/stale challenge must not leave another challenge valid. A manual UI test is still required on a synthetic profile; a .NET build alone does not verify WinForms interaction.

## Risks and follow-up (NE1E.6C)

The first desktop interface lives inside the existing Memory Library page to avoid a second navigation lifecycle. Once owner QA approves behavior, consider a separate top-level Memory Correction page and an OS-trusted identity boundary, plus monotonic source revisions and user-controlled export/deletion. Deliberately do NOT change actual direct-recall precedence until that later milestone has robust provenance tests and explicit opt-in.