# H39-C1 — Trusted local read-only workspace listing -> scoped receipt

## Previous Windows baseline confirmed (24 November 2026)

Owner validated H39-C0: synthetic preview `checks=5/5`; new focused C0 tests **23/23**, legacy evidence tests **9/9**, all H39 **363/363**, H21 full **2754 with 2 skipped**, mock audits H14-H17 passed and no-execution invariants true. This validates the C0 scope/ledger contract on synthetic receipts, **not** actual trusted tool integration.

## What H39-C1 changes

Branch: `feature/s13-h39c1-trusted-workspace-listing-receipt`, based on owner-verified C0.

Adds a separate, **default OFF**, terminal-only manual command:

~~~text
/tool-receipt workspace_files
~~~

The command requires **all** of these before real file listing:

1. Environment flag `SATOU_WORKSPACE_RECEIPTS_ENABLED=true` in the local Windows process.
2. Managed character `satou` or `capri` and `SATOU_ASSISTANT_ENABLED=true`.
3. Exact direct terminal input `/tool-receipt workspace_files`; a scoped `ContextVar` identifies only the CLI's **own typed slash turn**. Internally generated slash commands, model chat, GUI, and voice do not receive this scope.
4. Existing `ToolPermissionGateway` + `SafeToolRegistry` validates the *immutable* preview for `workspace_files` and empty args. The user must enter exact terminal **`YA`** as required by the existing `terminal_confirmation_s15.require_exact_terminal_token`.
5. Only after `gateway.approve(preview, terminal_accepted=True)` succeeds does the new adapter begin the scoped ledger operation. The gateway's one-time `execute(preview)` consumes authorization and executes the existing read-only `workspace_files` tool on the configured, already allowed workspace.

The adapter validates a bounded `files` list as a real successful return value. It creates an in-memory `EvidenceDomain.FILE` success receipt with `tool_id='workspace_files'`, same `EvidenceScope(session_id,turn_id,character_id)`, and an opaque random `file:<id>` source reference. **Neither filenames nor file contents enter the receipt**. It reports only success/failure, number of names, truncation, and that the receipt was supported during the current turn and revoked after ending that turn.

No persistent receipt, new memory, Groq upload, screenshot, camera call, web request, background task, autonomous model tool plan, or new filesystem permission is introduced. The legacy `/tool workspace_files`, `/ask` and `/route` paths are unchanged.

## Why tool-specific receipt identity is necessary

C0's `EvidenceDomain.FILE` was general enough that a later reader could accidentally treat listing a directory as proof of reading the **contents** of a file. C1 extends `PendingOperation`, `RuntimeReceipt`, `ReceiptLedger.begin_operation`, and `ReceiptLedger.supports_operation` with optional bounded `tool_id` (backward compatible with all old C0 call patterns).

For a real C1 listing, `supports_operation(... FILE, tool_id='workspace_files')` is true only **during the active turn** and only after an approved successful listing. Meanwhile `supports_operation(... FILE, tool_id='read_workspace_file')` remains false. The read-only `review_scoped_operation_claims` file-content check therefore does **not** treat a `workspace_files` listing as evidence that file contents were read. Old C0 synthetic generic-file receipt tests remain compatible; no new file-content access was introduced.

**Critical distinction:** successful execution confirms only that the local registry reported a listing. It doesn't prove that a displayed filename exists beyond the read, is safe, or that any file's content was inspected. Later C2 will need content-specific evidence handles and actual claim-to-content linkage.

## Error and cancellation behavior

- Disabled setting, disabled Assistant, wrong character, malformed command, untrusted origin, denied/failed terminal confirmation: **no registry execution and no successful receipt**.
- Approved tool throws, returns wrong schema, invalid names, an invalid `truncated` field, or wrong immutable preview: no successful receipt; generic error status without exception/file contents. Failed attempts can have a transient failed metadata receipt, which never supports a claim.
- Reused preview is consumed once by `ToolPermissionGateway`. An object cloned from a `ToolPreview` is rejected before invoking the registry.
- `ReceiptLedger.end_turn(scope)` is always executed in a finally block following adapter execution. No receipt can be reused by another turn, character, session or later chat.
- Success is shown to the user only after the tool returned a valid result, not when the user merely approved the request.
- The CLI source scope is exception-safe but does not sandbox arbitrary malicious Python running inside the trusted interpreter; it prevents accidental origins or model text from becoming trusted through ordinary call paths.

## Offline Windows verification

~~~powershell
git fetch origin
git switch feature/s13-h39c1-trusted-workspace-listing-receipt
git pull --ff-only origin feature/s13-h39c1-trusted-workspace-listing-receipt

python -m scripts.preview_workspace_listing_receipt_h39
python -m unittest discover -s tests -p "test_h39c1*.py" -v
python -m unittest discover -s tests -p "test_h39c0*.py" -v
python -m unittest discover -s tests -p "test_h39b38*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m scripts.run_h21_validation --mode full --deep
~~~

The preview invokes the **real registry** against a `TemporaryDirectory` containing two synthetic files. It is not a real user workspace test, and it doesn't need Groq/Ollama or ask you to authorize external access. Expected `checks=5/5`. New unit tests use temporary fixtures to verify actual execution, disabled/denied/failure, wrong preview, anti-replay, character/turn isolation, file contents not supported, no raw filename leakage, and terminal command provenance. This branch remains **pending Windows verification**.

## Optional manual test with the real local workspace

Set these variables in the same PowerShell window before launching Satou:

~~~powershell
$env:SATOU_ASSISTANT_ENABLED="true"
$env:SATOU_WORKSPACE_RECEIPTS_ENABLED="true"
python main.py --character satou
~~~

Then type:

~~~text
/tool-receipt workspace_files
YA
/exit
~~~

The app will first show the read-only preview and ask for `YA`; type `YA` only at that confirmation prompt, not as a separate chat message. Expected summary after success includes `outcome=succeeded`, `scoped_receipt=true`, `after_turn=false`, `file_contents_supported=false` and `no cloud upload`, with a bounded `files=N` count. No filenames or text file contents are printed by this **new** command. The existing `/tool workspace_files` is separate and may still print filenames, as before.

Repeat after restarting with `$env:SATOU_WORKSPACE_RECEIPTS_ENABLED="false"`; the experimental command should remain disabled and should not request approval or list files. Repeat with flag ON and enter anything other than exact `YA` to ensure no execution. No Groq API key is required.

## Acceptance and next milestone

H39-C1 can close only after the owner-run focused tests, old C0/legacy evidence tests, all H39 and full H21 suite pass on Windows; then inspect one explicit successful local listing, an exact-consent denial and a disabled-mode test. Do **not** claim the receipt proves file contents, or that another character can see them.

Next H39-C2: adapt the read-only `read_workspace_file` to typed **content evidence handles** with line/file provenance and short-lived disclosure boundaries, then build claim-grounded replies in the local model only after explicit user approval. Screen/camera receipts remain deferred. Keep web Knowledge Store/Evidence Review independent from private file retrieval until permissions and source truth semantics are clearly specified.
