# H39-C3a — Windows UTF-8 BOM excerpt regression fix

## Owner Windows results (24 Nov 2026)

Branch `feature/s13-h39c3-local-evidence-aware-response` passed all **offline** validation:

- C3 mocked Ollama preview **8/8**, focused C3 **22/22**, C2b **19/19**, C2a1 **3/3**.
- All H39 **448 tests, 1 skipped, zero failed**.
- H21 full **2839 tests, 3 skipped, zero failed**; H14–H17 mock audits and H7–H13 no-execution invariants passed.
- A *manual* live C3 command with two exact `YA` permissions returned `status=failed; source_line=0; read_receipt=true; after_turn=false; model_local=false; semantic_truth_verified=false`. The file **was** read and a matching operation receipt issued, but source excerpt preparation failed before attempting Qwen.
- Immediately before that, `ollama list` reported `Error: timed out waiting for server to start`. This is a **separate service availability issue** and does not explain `status=failed` at the pre-model excerpt stage.

## Root-cause diagnosis

The user created the synthetic test file with PowerShell `Set-Content -Encoding UTF8`. On **Windows PowerShell 5.1**, this writes a UTF-8 byte order mark (`EF BB BF`) at the beginning of the file. The existing allowlisted reader uses `Path.read_text(encoding='utf-8')` and returns a decoded leading U+FEFF. C2a/C2b can match `Alpha beta` and successfully issue a file-read receipt. In C3, `_bounded_excerpt()` rejects any non-printable character, including U+FEFF, with `ValueError('unsafe excerpt')`; the caller then reports `status=failed` but retains `read_receipt=true`.

The exact bytes of the owner's file were not examined in the uploaded log, so this cause is **highly likely, not independently byte-confirmed**. You can confirm with:

~~~powershell
python -c "from pathlib import Path; print('utf8_bom=', Path('workspace/evidence_demo_c3.txt').read_bytes().startswith(bytes.fromhex('EF BB BF')))"
~~~

## Minimal change and safety posture

At the C3 excerpt boundary, **only when** (a) the literal was uniquely found on line 1, and (b) the full returned text **actually starts with** U+FEFF, remove exactly that first decoded BOM from the first source line *for excerpt display and local model payload*. Keep the existing file reading, UTF-8 byte count, quote matching, scope receipt, two exact terminal consents, local-only Qwen endpoint, 250-character snippet limit, and `isprintable()` validation unchanged.

BOM in another line or within a line **continues to fail closed** and must never be silently removed. An unrelated control character near the quote must continue to be rejected. This change does **not** whitelist arbitrary invisible symbols or weaken the source provenance check.

The existing offline C3 preview fixture is also updated to use a synthetic **UTF-8-BOM + CRLF** file, mirroring Windows PowerShell 5.1. The expected preview remains `checks=8/8` with a mocked local model. New 7 tests in `tests/test_h39c3a_windows_utf8_bom.py` cover BOM first line (through real local registry and CLI), normal text without BOM, later-line quote, forbidden midline BOM, and fallback with an unavailable Ollama model.

## Validate branch on Windows

~~~powershell
git fetch origin
git switch feature/s13-h39c3a-utf8-bom-excerpt-fix
git pull --ff-only origin feature/s13-h39c3a-utf8-bom-excerpt-fix

# Inspect whether the synthetic file actually has the Windows UTF-8 BOM
python -c "from pathlib import Path; print(Path('workspace/evidence_demo_c3.txt').read_bytes().startswith(bytes.fromhex('EF BB BF')))"

# Offline preview with BOM fixture, requires no running model
python -m scripts.preview_evidence_aware_reply_h39
python -m unittest discover -s tests -p "test_h39c3a*.py" -v
python -m unittest discover -s tests -p "test_h39c3*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m scripts.run_h21_validation --mode full --deep
~~~

Do not infer Windows pass from committing this patch; rerun and inspect the results.

## Retest source reading separately from Ollama availability

Because `ollama list` timed out on the original run, first check the server independently:

~~~powershell
ollama list
# Or inspect localhost directly (uses only local network):
curl.exe --max-time 5 http://127.0.0.1:11434/api/tags
~~~

If the Ollama app is not running, launch the Ollama desktop app or run `ollama serve` **only when no server is already bound to the port**. Confirm the model used by this experiment (`qwen3.5:4b-q4_K_M`) exists in `ollama list`. This model name is currently fixed in H39-C3 and must be available for `model_local=true`.

After regression tests, run the original direct terminal command with the same synthetic file and two exact `YA` confirmations. If Ollama is still unavailable, the expected result after this patch is **source displayed from line 1** with `status=succeeded`, `read_receipt=true`, `after_turn=false`, and `model_local=false`; that is a valid source-only fallback, not a model success. When Ollama is reachable and the model is available, an *unverified* local model interpretation may also appear with `model_local=true`.

Never upload private file content to Groq to work around an Ollama startup error. No memory, history, cloud routing, tool allowlist or permission requirements changed in this patch.
