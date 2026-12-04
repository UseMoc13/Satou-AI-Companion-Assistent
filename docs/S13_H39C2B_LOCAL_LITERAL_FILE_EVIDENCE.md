# H39-C2b — Explicit, local-only literal span evidence

## Verified C2a baseline (Windows, 2026-11-24)

Owner reran tests after a **local** C2a1 dispatch change and reported **C1 20/20**, **C2a 20 passed and 1 skipped**, **all H39 404 tests, 1 skipped, zero failed**, and **H21 full 2795 tests, 3 skipped, zero failed**. Mock audit H14–H17 and no-execution invariants passed. The skipped C2a test requires symlink privileges unavailable on that Windows host. A previous direct terminal read of synthetic `notes.txt` returned `outcome=succeeded; bytes=52; lines=1; scoped_receipt=true; after_turn=false; semantic_contents_verified=false`.

Crucially, the owner's C2a1 CLI adjustment had not been committed to GitHub. Branch `feature/s13-h39c2a1-cli-compatibility` captures the exact fix for the bare `/tool-receipt read_workspace_file` command, and adds regression tests. **C2b is based on this new GitHub fix branch, not the stale original C2a branch.** Windows validation of both new branches is pending.

## What is new

Branch: `feature/s13-h39c2b-local-literal-evidence`.

New, OFF-by-default feature flag: `SATOU_LITERAL_FILE_EVIDENCE_ENABLED=true`. With Assistant enabled, type this exact command in Satou/Capri's terminal:

~~~text
/tool-receipt match_file_quote {"path":"notes.txt","quote":"Contoh file"}
~~~

The path must be a relative, allowed text file in the configured workspace, under the existing `SafeToolRegistry` and one-use `ToolPermissionGateway`. The new command requires a separate explicit terminal `YA` for every read. It is neither a model tool nor available from the voice, GUI, a web page, or model-produced text. A terminal-origin context scoped to the CLI's direct slash turn remains required.

The program reads the file only after approval and checks whether the **exact, case-sensitive, single-line literal** appears in the returned file content. The same hard limits from C2a apply: **16 KiB max** content, **400 lines max**, allowed file types, workspace confinement, no symlinks, safe result schema, and matching returned relative path. Input quote limit: **120 Unicode characters and 240 UTF-8 bytes**; a duplicate JSON key, unknown field, control characters, oversized command, or malformed quoted text is rejected.

The result displays only:

- `outcome` (`succeeded`/`failed`), bytes and lines read
- `literal_occurrences` (count of exact matches), `first_matching_line` (1-indexed, 0 if absent)
- `exact_unique_span=true` only for a successful approved read where the quote appeared **exactly once**
- `read_receipt=true` only during the matching operation's active turn, then `after_turn=false`
- `semantic_truth_verified=false` always, and `no cloud upload`

No file content or searched quote is printed in the result, copied into a receipt, added to history/SQLite, or sent to Qwen/Groq. The local permission preview prints only the explicit target relative path, not the quoted text. As with C2a, Python may hold short-lived in-process copies; no absolute memory-zeroization guarantee is made.

## Evidence semantics

**Success means that the authorized tool returned a bounded valid file result.** A literal being found means those exact text characters appeared in its returned content in the specified turn. It does **not** establish the correctness, authorship or relevance of that text, that the user has seen it, that the file has not changed, or that a model may cite it later. Multiple occurrences are ambiguous: `literal_occurrences>1` but `exact_unique_span=false`. A missing literal returns zero without pretending the read itself failed.

All scope and receipt metadata is revoked immediately after reporting. The output is a diagnostic of the completed command, **not a transferable citation token for a future chat**. H39-C3 can later design explicit same-turn read-to-answer handoff with user-approved local disclosure, verified line ranges and a clear expiry boundary.

## Important trust limits

1. An `approval_id`, a fake `RuntimeReceipt` object or a user-typed quote cannot authorize reading a file. The real one-use permission gateway must consume an approved exact `ToolPreview`.
2. The existing trusted Python process and filesystem are within the local host trust boundary. Between stat and read a malicious local process might swap a file, so this prototype is not a filesystem sandbox against hostile local code.
3. The check is strict string matching, not general information retrieval, entailment, paraphrase understanding, semantic verification, or a truth rating. Do not automatically turn `exact_unique_span` into a verified factual assertion.
4. Even with a successful literal match, no local or cloud model is invoked by the command and no companion memory is written. The ordinary opt-in Groq chat privacy path is unchanged and receives no file evidence.
5. Raw private content can be embedded in the terminal command you type. Avoid using real secrets in early tests or sharing terminal logs containing a sensitive quote.

## Windows verification

~~~powershell
git fetch origin
git switch feature/s13-h39c2b-local-literal-evidence
git pull --ff-only origin feature/s13-h39c2b-local-literal-evidence

python -m scripts.preview_literal_file_evidence_h39
python -m unittest discover -s tests -p "test_h39c2a1*.py" -v
python -m unittest discover -s tests -p "test_h39c2b*.py" -v
python -m unittest discover -s tests -p "test_h39c1*.py" -v
python -m unittest discover -s tests -p "test_h39c2a*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m scripts.run_h21_validation --mode full --deep
~~~

Expected offline preview: **`checks=7/7`** using only a temporary synthetic `demo.txt` via the actual local reader. Both the C2a1 CLI fix and C2b matcher remain **pending Windows verification**.

## Optional live test using only synthetic content

Run at the repo root; this overwrites the synthetic `workspace/notes.txt` used for the previous test. Use another test filename if you have since placed real data there.

~~~powershell
$env:SATOU_ASSISTANT_ENABLED="true"
$env:SATOU_LITERAL_FILE_EVIDENCE_ENABLED="true"
New-Item -ItemType Directory -Force .\workspace | Out-Null
Set-Content -Encoding utf8 .\workspace\evidence_demo.txt @('Alpha beta gamma.', 'Baris kedua untuk testing.')
python main.py --character satou
~~~

At the `Kamu >` prompt:

~~~text
/tool-receipt match_file_quote {"path":"evidence_demo.txt","quote":"Alpha beta"}
~~~

Enter `YA` only at the confirmation prompt. Expected `literal_occurrences=1; first_matching_line=1; exact_unique_span=true; read_receipt=true; after_turn=false; semantic_truth_verified=false`. Then test a missing literal, a duplicate literal in a synthetic file, and refusal to type `YA`. None should create an unauthorized successful receipt. No Groq API key or Ollama model is needed.
