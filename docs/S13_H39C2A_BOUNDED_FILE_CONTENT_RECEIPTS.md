# H39-C2a — Bounded local file-content receipt; no disclosure to a model

## Owner-verified H39-C1 baseline (24 Nov 2026)

Windows preview checks **5/5**, H39-C1 focused **20/20**, H39-C0 **23/23**, all H39 **383/383**, H21 full **2774 tests, 2 skipped** — all passed. Direct `/tool-receipt workspace_files` on the owner's Satou terminal, approved with exact `YA`, returned `outcome=succeeded; files=1; truncated=false; scoped_receipt=true; after_turn=false; file_contents_supported=false; no cloud upload`. This verified a local listing operation, **not a read of contents**.

## C2a scope

This branch adds **one separate, disabled-by-default, consent-gated** local text-reading command:

~~~text
/tool-receipt read_workspace_file {"path":"notes.txt"}
~~~

Use `SATOU_FILE_CONTENT_RECEIPTS_ENABLED=true`, `SATOU_ASSISTANT_ENABLED=true`, and the same managed Satou/Capri terminal entrypoint. It requires the *directly typed CLI slash command* under H39-C1's scoped `trusted_receipt_terminal_turn`, the exact `ToolPermissionGateway` `read_workspace_file` preview, and a **separate exact `YA` approval on each request**. The app displays the JSON-escaped relative target path before asking for approval; if the path is private, do not post your terminal log publicly.

After approval the adapter calls the existing `SafeToolRegistry.execute('read_workspace_file', {'path': ...})` through the one-use `ToolPermissionGateway`. Existing filename/path validation and local-workspace containment remain authoritative. New stricter checks apply to this **experimental receipt path only**:

- Bounded command and JSON object with exactly one `path` key; reject duplicates, control characters, unexpected fields, absolute or traversal paths.
- No symbolic links, unsupported file suffixes, missing or nonregular files, or paths escaping workspace. The existing registry and read function independently validate confinement.
- Before execution, reject file sizes greater than **16 KiB**. After execution, reject actual returned UTF-8 content over **16 KiB**, more than **400 lines**, unexpected result schema, mismatched returned relative path, or NUL-containing text.
- Error or denial: **no successful receipt**; never print file contents or exception text. No automatic retries.
- Successful operation: one ephemeral, opaque `file:<random>` source reference in the existing `ReceiptLedger`, `EvidenceDomain.FILE`, `tool_id='read_workspace_file'`, and a new random same-turn Satou/Capri scope. It records status and referential metadata **only**. The `result['content']` string is consumed *inside the approved local adapter*, measured, and is not copied into a reply, receipt, memory, log, screenshot, or cloud payload.
- On completion, the turn ledger is revoked immediately (`after_turn=false`), even on failure. The status displays bytes, lines, and whether a **read action** had successful evidence during that turn. `semantic_contents_verified=false` always: an operation receipt cannot establish the truth of any statement found in the file.

**C2a is not an AI content-analysis feature**: nothing from the file is sent to Qwen or Groq and no grounded summary or quotation is generated. Even the source path is NOT placed in the receipt; it appears only in the explicit local terminal approval preview. C2b can design short-lived content evidence handles tied to ranges and user-authorized local model disclosure, with a separate consent.

### Threat model and honest limitations

1. Trusted code must not expose a receipt-issuing helper as a model/GUI/voice tool. The `ContextVar` guards the public CLI handler; tests can directly call trusted executor functions only with a real `ToolPermissionGateway` object.
2. `approval_id` is correlation metadata, not cryptographic proof of user approval. `gateway.execute(preview)` rechecks and consumes existing one-time approval; a forged preview or unapproved gateway must fail.
3. The preflight uses filesystem metadata and the existing reader rechecks path containment. Concurrent malicious filesystem mutation between checks is not completely prevented by this design; the CLI is not a filesystem security sandbox.
4. A file read may temporarily allocate content inside the Python process, and Python does not guarantee zeroization of that memory. The stage avoids *deliberate* retention or transmission, not all process-memory exposure.
5. Source receipts show a real executed read operation, not verified meaning, authorship, factual truth, or permission to disclose the text. Do not rely on a claim-review label as a factuality score.
6. Other legacy commands (such as `/tool read_workspace_file` and `/ask`) retain their existing independent behavior. These routes may still display content locally; C2a does not modify them or give them a new cloud right.

## Windows verification

~~~powershell
git fetch origin
git switch feature/s13-h39c2a-bounded-file-content-receipts
git pull --ff-only origin feature/s13-h39c2a-bounded-file-content-receipts

python -m scripts.preview_file_content_receipt_h39
python -m unittest discover -s tests -p "test_h39c2a*.py" -v
python -m unittest discover -s tests -p "test_h39c1*.py" -v
python -m unittest discover -s tests -p "test_h39c0*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m scripts.run_h21_validation --mode full --deep
~~~

Expected preview: `checks=6/6`; it reads a **real synthetic text file in a temporary workspace** via the actual allowlisted tool, but does not open the owner's real files or use any model or cloud provider. New C2a tests exercise direct CLI consent, nontrusted origin, disabled feature, wrong character, missing files, symlinks, traversal, large files, invalid content, wrong tool preview, no history/memory writes, and immediate revocation.

## Optional direct local test (only non-sensitive sample text)

Before launching, create a small synthetic `notes.txt` inside the existing configured `workspace/` folder; do not use sensitive, private or real academic documents for an early test:

~~~powershell
$env:SATOU_ASSISTANT_ENABLED="true"
$env:SATOU_FILE_CONTENT_RECEIPTS_ENABLED="true"
New-Item -ItemType Directory -Force .\workspace | Out-Null
Set-Content -Encoding utf8 .\workspace\notes.txt "Contoh file untuk menguji bukti pembacaan Satou."
python main.py --character satou
~~~

Within Satou, type:

~~~text
/tool-receipt read_workspace_file {"path":"notes.txt"}
~~~

At the prompt **`Setujui read_workspace_file ... ketik YA:`**, type `YA`. Expect `outcome=succeeded`, nonzero `bytes`/`lines`, `scoped_receipt=true`, `after_turn=false`, `read_action_supported=true`, and critically **`semantic_contents_verified=false`**. Content should not appear in status or Qwen/Groq. With the flag off or with any answer other than exact `YA`, there should be no read.

## Acceptance and follow-on

H39-C2a currently has code, tests and documentation in GitHub, but **no owner Windows tests have been run yet**, so this branch is not marked passed. After focused and full regressions, H39-C2b can design a genuinely bounded, explicit, local-only *content-to-claim* path rather than inferring support merely because an entire file was read. Then move toward H39-C3 evidence-aware response phrasing for Satou and Capri while preserving personality and privacy boundaries.
