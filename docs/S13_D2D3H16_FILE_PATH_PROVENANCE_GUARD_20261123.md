# S13-D2D3H.16 — Optional user-mentioned file-path guard + deeper batched tests

## Verified Windows H15 baseline

The owner's 2026-11-23 Windows logs establish:
- **84/84** H14+H15 focused tests passed in **1.312 s**.
- Full regression **2,003 tests OK** in **30.031 s**
  (the console's concise runner did not print skip count;
  previous baselines normally skipped 2).
- H14 real-handler mock matrix: **42/42**.
- H15 CLI input mock matrix: **57/57**.
- H7–H13 historical no-execution invariants remained `True`.
- Four historical H7–H10 provisional label mismatches remain
  unresolved across their *separate* synthetic datasets.
- No genuine user consent, file read or PC tool execution occurred
  during these mocked audit runs.

## H16 targets a real, narrower remaining risk

A read-only registry can prevent a path traversal yet still accept
a legitimate-looking filename **chosen by the model**, even if the
user never mentioned that filename. H16 introduces a conservative
path-provenance eligibility check. This is NOT a new permission
token, and never replaces the registry or terminal confirmation.

The new environment setting is:

```dotenv
SATOU_READ_FILE_PROVENANCE_GUARD_ENABLED=false
```

**Default OFF**: existing H15 behavior is preserved until the user
deliberately opts in on a local copy.

When ON, the guard applies to `read_workspace_file` proposals from:

1. CLI `/route`, checking the exact original request text before
   asking for typed `YA`.
2. CLI `/ask`, checking the exact original request text before
   asking for typed `YA`.
3. S10.4 structured VoiceEngine proposals, using the user's
   **F8-confirmed transcript** carried in the local event payload.
   A file-read proposal with no corresponding confirmed source
   text is rejected, even if a fake `YA` would be returned.

For this opt-in check to accept a path, the request must have
an explicit read-content verb, contain exactly the path selected
by the model (with safe boundary matching), and lack known
metalinguistic, reporting or negation cues. Both POSIX and Windows
absolute/traversal forms are refused here; the original
`SafeToolRegistry` validates containment independently.

Examples:

| Original user text | Model's proposed file | Guard |
| --- | --- | --- |
| `Tampilkan isi file notes.txt` | `notes.txt` | eligible; still requires typed YA |
| `Tampilkan isi file notes.txt` | `secrets.txt` | block |
| `Temanku berkata baca file notes.txt` | `notes.txt` | block |
| `Baca contoh file notes.txt` | `notes.txt` | block |
| `Baca file ../private.txt` | `../private.txt` | block |
| `Cek status komputer` | `system_status` | no change |

This is intentionally conservative. Real users may say "buka file",
"use the same file again", "give me the summary", refer to voice
pronunciation variants, or mention filenames in complex grammar:
these can be denied. Such cases should return to ordinary dialogue
or explicit `/tool read_workspace_file {"path":...}` user commands,
not silently guessed by a model.

The guard is heuristic. Matching a path in text does NOT prove that
the text came from a human, nor that the user intended to read the
file. It must not be described as a semantic accuracy guarantee.
The H8–H10 intent shadows remain evaluation-only.

## H16 change list

- `satou/tools/file_provenance_s16.py`: pure, read-only
  `check_explicit_read_path` and `allow_file_proposal`; no
  filesystem read or tool invocation.
- `satou/settings.py`: `read_file_provenance_guard_enabled` default False.
- `satou/cli.py`: optional checks before `/route` and `/ask`
  request approvals.
- `satou/voice/engine.py`: optional F8-confirmed source text on
  the queued S10.4 approval event; legacy two-field event payload
  and two-argument handler calls preserved when guard is disabled.
- `scripts/audit_h16_file_provenance.py`: **120 new synthetic
  positive/negative filename cases** and explicit mismatch reporting.
- Four new H16 test modules:
  `test_h16_file_path_grounding.py` (12),
  `test_h16_runtime_path_provenance.py` (14),
  `test_h16_path_matrix_audit.py` (5),
  `test_h16_batch_runner.py` (7).

**38 new unit tests** (many contain multiple subtests). The entire
suite target becomes **2,041 tests**, with earlier baseline
skip behavior unchanged. H16's first Windows result is still
pending.

## One-command tests (keeps full regression single-pass)

```powershell
git fetch origin
git switch --track origin/feature/s13-d2d3h16-file-path-provenance-guard

# One subprocess with all H14, H15 and H16 focused tests;
# then H14, H15 and H16 mocked audit matrices
python -m scripts.run_h16_validation

# Entire regression ONCE, plus all mock matrices and historical audit
python -m scripts.run_h16_validation --mode full --deep
```

Fast suite target **122 tests** across H14–H16.
Mock matrices: **42** (H14) + **57** (H15) +
**120** (H16) = **219 cases**. All three check
existing/provisional expectations, not real-world accuracy.

For a full trace:

```powershell
python -m scripts.run_h16_validation --mode full --deep --json
python -m scripts.audit_h16_file_provenance --all
```

The runner reports error excerpts and returns nonzero when a suite
or matrix fails. No full-suite tests are duplicated by `--deep`.

## First Windows run: mock serialization fixture corrected

The owner's first H16 validation (2026-11-23) reported:
- 122 fast unit tests: **one ERROR**, not an H16 assertion failure;
- 2,041 full regression tests: **one ERROR, 2 skipped**;
- H14 / H15 / H16 mocked matrices: **42/42, 57/57, 120/120**;
- H7–H13 historical no-execution invariants: true.

Root cause: `test_old_behavior_is_preserved_when_flag_is_off`
patched `SafeToolRegistry.execute` without `return_value`.
The actual VoiceEngine JSON-prints the returned data, and
`json.dumps(MagicMock())` raises `TypeError`. The mocked
execution now returns a JSON-serializable fictional dict
(`path`, `content`). **Only the test fixture is changed**;
production VoiceEngine, registry, path checks and approvals remain
unchanged. Re-run the affected module, then fast/full batches to
verify this correction before declaring H16 complete.

```powershell
git pull origin feature/s13-d2d3h16-file-path-provenance-guard
python -m unittest discover -s tests -p "test_h16_runtime_path_provenance.py" -v
python -m scripts.run_h16_validation
python -m scripts.run_h16_validation --mode full --deep
```

## Next evidence needed before enabling the flag for everyday use

H16 is a production-code guard **off by default**. Before enabling
it during personal usage, test it against at least several dozen
actual own utterances/transcripts with benign synthetic files and
explicit confirmation, including ambiguous/false-positive cases.
Do not copy personal paths or sensitive file contents into shared
test logs. If the guard rejects too many legitimate requests,
leave it off and improve its provenance rules before any rollout.

The larger H15 open issues remain:
- Terminal/UI input provenance is not independently authenticated.
- H13 session tickets and atomic one-use authorization remain
  experimental and are not integrated into production execution.
- Tool allowlist/registry restrictions and explicit `YA` remain
  the actual production safety boundary.

No changes to local LLM/STT/TTS models, avatars, memory, companion
personality or automatic application control have been made.
