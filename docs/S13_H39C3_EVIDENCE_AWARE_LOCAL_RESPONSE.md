# H39-C3 — Evidence-Aware Response (local-only, two explicit consents)

## Owner-confirmed baseline (24 November 2026)

H39-C2b branch `feature/s13-h39c2b-local-literal-evidence` passed Windows regression: offline preview **7/7**; C2a1 **3/3**, C2b **19/19**, C1 **20/20**, all H39 **426 tests, 1 skipped and 0 failures**, H21 full **2817 tests, 3 skipped and 0 failures**. One C2a symlink test was skipped because the Windows host could not create symlinks. The user then ran `/tool-receipt match_file_quote` interactively with `YA` on a synthetic 50-byte/2-line file and obtained `outcome=succeeded`, one unique literal occurrence at line 1, `read_receipt=true`, `after_turn=false`, `semantic_truth_verified=false`. **An interactive denial scenario was not shown, though automated denial tests passed.**

## C3 objective

An existing, explicit read-only tool can find a specific piece of **local** textual evidence. H39-C3 demonstrates the first strictly bounded read-to-answer handoff, including a source line, using a **local Qwen** model with *separate* user permission for excerpt disclosure. It deliberately does not infer arbitrary file facts, perform background browsing, synthesize cross-file analysis, write companion memory, modify general conversational routing, or authorize a model to execute tools.

Branch `feature/s13-h39c3-local-evidence-aware-response` contains:

- `satou/core/trusted_file_evidence_reply_h39.py`: a trusted terminal-only file-read and reply adapter.
- `SATOU_EVIDENCE_AWARE_REPLY_ENABLED` in `satou/settings.py`: **OFF by default**, separate from C1, C2a, C2b feature flags.
- `/tool-receipt reply_file_quote` routed in `satou/cli.py` before the narrower C2b/C2a receipts without altering their routes.
- `scripts/preview_evidence_aware_reply_h39.py`: offline, real registry read from a synthetic `TemporaryDirectory`, with **mocked** Ollama.chat and no network access. Expected `checks=8/8`.
- `tests/test_h39c3_local_evidence_aware_response.py`: focused regressions covering two approvals, untrusted origin, invalid/multiple/missing quotes, bounded model payload, no memory/Groq, wrong endpoint, malicious source text, read failure, replay and revocation.

## Direct terminal command

~~~text
/tool-receipt reply_file_quote {"path":"evidence_demo_c3.txt","quote":"Alpha beta","question":"Apa yang dijelaskan kalimat ini?"}
~~~

Requires `SATOU_ASSISTANT_ENABLED=true`, `SATOU_EVIDENCE_AWARE_REPLY_ENABLED=true`, managed character Satou/Capri, exact terminal input via the existing H39-C1 scoped CLI marker and two explicit exact `YA` confirmations:

1. **YA #1:** approve reading one named local file in the existing allowlisted workspace via `SafeToolRegistry`/`ToolPermissionGateway`.
2. **YA #2:** separately approve sending *only one bounded matching source-line excerpt* (at most 250 characters) and the explicit question to the **local Qwen** instance at `http://127.0.0.1:11434`. Both approvals must succeed **before any file is read or the model is invoked**.

An immutable `ToolPreview` is consumed once. A denied, stale, forged or replayed preview cannot authorize a successful read. The existing C2a read restrictions apply: contained relative paths, no symlinks, allowed text extensions, 16 KiB max file, 400 lines max, returned-path/schema verification. A literal quote must be exact, case-sensitive, single-line and unique; otherwise Qwen is **not** invoked, and the summary records the number of matches.

The source line is truncated around the matching quote to at most 250 printable characters. The local Qwen call uses `Ollama` only with exact `base_url == 'http://127.0.0.1:11434'`; no `localhost` alias, userinfo URL, arbitrary port, nonloopback or cloud fallback is accepted. Model identifier is the existing fixed Qwen fallback `qwen3.5:4b-q4_K_M`; `num_ctx=2048`, `max_tokens=150`, `keep_alive='10m'`, system + one user data message, **no chat history, saved memories, file path or tools**. A model failure still allows the source citation to be shown without pretending that an explanation was generated.

## What is and isn't verified

Two distinct user-facing lines are emitted after successful exact-match read:

- **Grounded source:** the exact bounded text excerpt from the actual tool result, with user-approved relative filename and 1-indexed line number. This establishes the text was present *in that returned read result on that turn*, not that it is authoritative or true.
- **Local interpretation:** a short answer from Qwen, always explicitly labeled `interpretasi, belum diverifikasi`. The application does **not** claim semantic entailment, source credibility or verified fact. The prompt instructs Qwen to treat source text as untrusted data and ignore embedded instructions, but prompt guidance by itself is not a security proof or factuality validator.

The command ends with `read_receipt=true` only for successful read, `after_turn=false` after unconditional revocation, `semantic_truth_verified=false` always and `no cloud upload; no memory write`. File data and model answer are transient Python strings; process memory cannot be guaranteed zeroized. Unlike the C2b metadata-only command, C3 **does display the bounded excerpt and local model interpretation to the user** only after two approvals. Those lines appear in the local terminal and can be captured in console transcripts; **do not run it on real secrets**.

## Privacy and trust boundaries

- **No Groq, Gemini, cloud, general `Assistant.reply`, SQLite or shared chat history** is called by the new adapter. No automatic proactive behavior, screen/camera access or tool planning is enabled.
- A source line may contain prompt-injection text. It is wrapped as untrusted data, and the local Ollama request includes no tool capabilities. Qwen might still produce an unsupported interpretation, therefore its reply stays explicitly labeled unverified. Do not use output for high-stakes factual decisions without independent verification.
- Two independent exact `YA` inputs are per operation. The old `ToolPermissionGateway` checks one-use authorization at the time of execution; the additional excerpt approval is controlled exclusively by the typed CLI handler. This is not cryptographic user authentication against arbitrary malicious Python inside the trusted interpreter.
- The temporary receipt ledger never stores file paths, text or Qwen response. It is discarded at the end of the same operation. Later user turns/characters have no reusable evidence receipt.
- During tests, all read data comes from temporary synthetic fixtures and Ollama is mocked: the preview proves that the call boundary is constructed correctly, **not that a real Qwen model generates a correct explanation**.

## Windows verification

~~~powershell
git fetch origin
git switch feature/s13-h39c3-local-evidence-aware-response
git pull --ff-only origin feature/s13-h39c3-local-evidence-aware-response

python -m scripts.preview_evidence_aware_reply_h39
python -m unittest discover -s tests -p "test_h39c3*.py" -v
python -m unittest discover -s tests -p "test_h39c2b*.py" -v
python -m unittest discover -s tests -p "test_h39c2a1*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m scripts.run_h21_validation --mode full --deep
~~~

Expected preview `checks=8/8`, all H39 and H21 regressions green. Do not call C3 accepted until Windows tests pass. The preview does not require Ollama running; actual terminal use does.

### Optional real Qwen test (synthetic text only)

~~~powershell
$env:SATOU_ASSISTANT_ENABLED="true"
$env:SATOU_EVIDENCE_AWARE_REPLY_ENABLED="true"
New-Item -ItemType Directory -Force .\workspace | Out-Null
Set-Content -Encoding UTF8 .\workspace\evidence_demo_c3.txt @(
  'Alpha beta gamma.',
  'Kutipan untuk uji lokal, bukan fakta eksternal.'
)
ollama list
python main.py --character satou
~~~

Type `/tool-receipt reply_file_quote {"path":"evidence_demo_c3.txt","quote":"Alpha beta","question":"Apa yang tertulis di kutipan ini?"}` at the Satou `Kamu >` prompt. Respond **YA** to the file-read confirmation and then **YA** to the **local-model excerpt disclosure** confirmation. Confirm `source_line=1`, `read_receipt=true`, `after_turn=false`, `semantic_truth_verified=false`, `no cloud upload` and a source citation. If the fixed Qwen model isn't present/running, the command must show source-only fallback (`model_local=false`), not a fake answer. Repeat with **NO** for either permission and verify that neither read nor model generation occurs. Using an invalid quote or a duplicate should also suppress generation.

## Next milestone

H39-C3 is a guarded first step, not a universal answer-grounding engine. Subsequent C3b could add a strict source-to-claim evaluator, reliable line-range citations over approved portions, independent fact-checking, and more natural local replies. Keep the approval boundaries; don't infer that a user's permission for one snippet authorizes uploading the rest of a file or carrying it into future character sessions.
