# H36-C6B — Privacy-reviewed Real User Intent, Proposal-Only Shadow (2026-11-30)

## Status and parent

**Owner Windows live test (2026-11-30), scope: `system` intent ONLY.** The owner confirmed **28/28 local Python PASS** and WinForms build PASS (one preexisting CS0649 warning). The CLI preview accepted `Capri, tolong cek status komputer?` as `intent=system` and showed the exact canonical sentence without network. After independently enabling both shadow flags, restarting the CLI and typing `KIRIM INTENT AMAN` at the one-time confirmation prompt, the real network shadow flow returned:

```text
[H36-C6B] intent=system; outcome=suggested; tool=system_status; reason=reviewed_shadow_only; raw_user_uploaded=false; executed=false; desktop_read=false; ui_uploaded=false
```

**Acceptance:** one real Groq-reviewed `system` tool proposal after local exact-grammar review and explicit cloud consent; **no execution**. This log demonstrates the provider response was parsed and reduced to a proposal, not that `system_status` was run. The implementation only sends a source-controlled canonical sentence; the terminal receipt itself is not a packet capture. The `agent`, `notepad` and `pc_settings` reviewed live cases, explicit denial and malicious native cases, and C5 F9/F8/Gesture GUI acceptance remain **NOT TESTED**. Do not mark the entire reviewed planner or voice tools fully accepted.


Stacked on H36-C6A: the owner verified one *actual Groq Function Calling* response for the **source-owned synthetic `system` fixture** (`system_status`, `executed=false`), with a separate checkout/QA checkpoint. That does **not** constitute live acceptance for `agent`, `notepad` or `pc_settings`.

**H36-C5 remains NOT TESTED natively**: actual F9/F8, microphone/Whisper, GUI approval, and STOP/Gesture owner tests have not occurred. Earlier C5 unit/smoke PASS is not owner GUI acceptance. H36-C3B.1 happy-path Notepad focus passed but separate STOP/restart/Gesture edge cases remain pending. Keep previous PRs Draft.

This C6B milestone does **not** change any of those permissions or the H36-C6A synthetic fixture workflow.

## What C6B actually does

A human types a *short and simple task sentence* in the trusted Capri terminal. A deterministic local review checks the **entire string** against a closed, source-controlled grammar. Typical accepted examples:

- `Capri, tolong cek status komputer?` (system)
- `cek status agent desktop` (agent readiness)
- `hitung elemen ui notepad` (Notepad UI element count, never document text)
- `buka pengaturan pc control` (Settings navigation request only)

The review may accept a few predefined alternate/polite phrasings, but **is not a general free-form NLP interface**. Unknown natural language, paths, emails, numbers, secrets, multiple actions, instructions embedded in document text, arbitrary tool or window names, or non-ASCII input fail closed. **This exact-match grammar is not a general-purpose privacy filter.** It is a way to allow only a few public intents by design.

For accepted text, Capri selects the corresponding **fixed English sentence stored in source code**, displays it, and *never* passes the user's literal sentence into a provider request. For example, the OS intent becomes: `A person asked to check local operating system and Python version status. Suggest a relevant local tool only; do not execute.`

When enabled with separate permissions and a new per-request confirmation, Groq receives **only** the source-owned canonical sentence and a single locally authorized tool ID in a Function Calling schema. It may propose that one ID, decline, or fail. Model output goes through the existing C6A strict function-call parser and an additional **intent mismatch check**. The resulting terminal receipt includes only fixed enum labels and `raw_user_uploaded=false; executed=false; desktop_read=false; ui_uploaded=false`. No actual desktop tool runs.

**Explicit limitations:** the model is not interpreting arbitrary raw user language at the cloud endpoint; *Capri first maps closed user phrases to a canonical task*. This is C6B, a privacy-aware bridge from selected real typed intentions to model proposals. A future stage would need a wholly separate review of any broader natural-language cloud input.

## Consent

1. `SATOU_CAPRI_GROQ_PLANNER_SHADOW=true` (existing H36-C6A synthetic planner setting, default OFF).
2. `SATOU_CAPRI_GROQ_REVIEWED_SHADOW=true` (new independent H36-C6B setting, **default OFF**, under Settings → AI Models).
3. Typed terminal `/capri-review shadow KALIMAT` must match the strict local allowlist and a tool available in the live local read-only registry; otherwise **NO request**.
4. A new, explicit terminal response `KIRIM INTENT AMAN` is required for each one-shot Groq request. The canonical sentence is shown *before* consent.
5. The owner-side code checks both flags and local tool availability **again** immediately after consent. If revoked, **NO request**.

The independent Agent Desktop read-only opt-in `SATOU_CAPRI_AGENT_DESKTOP_TOOLS_ENABLED=true` is still required for the agent/notepad/PC Settings intents. `pc_control` remains **Settings navigation only**; it never requests, approves or performs Notepad focus.

Existing ordinary Groq chat and voice modes are unaffected. C6B is terminal-only: no ChatPanel button, slash picker, GUI/voice/STT event, user chat history, Agent Desktop action or automatic model call is attached. This also means the user is not yet able to say "Capri, cek ..." through F9 to invoke C6B.

## Commands in CLI

Run after you `git fetch` and switch to the C6B branch:

```powershell
python -m unittest discover -s tests -p "test_h36_c6b_reviewed_user_shadow.py" -v
dotnet build apps/satou-desktop/Satou.Desktop.csproj
python -m satou.cli --character capri
```

Type these *inside the CLI*, not in PowerShell:

```text
/capri-review status
/capri-review examples
/capri-review preview Capri, tolong cek status komputer?
```

These commands **do not require a Groq key and never access Groq**. The preview shows the reviewed intent and the exact canonical sentence but does not upload anything.

After explicitly enabling both shadow settings (or setting the two environment variables before launching Capri) and restarting, to run one real one-shot Function Calling proposal:

```text
/capri-review shadow Capri, tolong cek status komputer?
```

Confirm using `KIRIM INTENT AMAN` **only if you want to send the displayed canonical sentence to Groq**. A configured `GROQ_API_KEY` is also necessary. You will receive only a safe receipt. No tool is executed or previewed in GUI.

For agent/notepad intents, additionally enable the separate Agent Desktop read-only opt-in. The required native Windows cases are: recognized reviewed phrase, unknown/ambiguous phrase without any cloud request, local-only preview, decline confirmation, missing opt-in, revoke and retry, model rejection, and preservation of C5 separate testing status.

## Privacy and threat model

- **Provenance:** only `origin=terminal_typed` and a known closed grammar are supported, no GUI/voice/tool-result routing. Original user text is neither retained inside `ReviewedIntent` nor included in model input. The *terminal itself* may retain typed commands in shell/history depending on environment; this release does not promise no local terminal history.
- **Cloud content:** only a source-owned canonical sentence and a single enum schema; no dynamic window titles, file paths, screen text, clipboard, audio, memory, persistent conversation, or tool results.
- **ZDR:** whether the user's Groq account actually has Zero Data Retention enabled is **not attested** by Capri; ZDR does not prevent transmission or inference-time processing. Minimize data locally regardless.
- **Response handling:** reject unexpected function names, extra/duplicate args, multi-tool calls, mismatch, invalid finish reason or unavailable tool. No response contents, error body, or secrets printed. Never run `SafeToolRegistry.execute` or `focus_notepad` from this path.
- **Network:** fixed Groq HTTPS endpoint, fixed `openai/gpt-oss-20b` model, bounded request/response, 15-second timeout, no retries. No remote MCP, browser, code execution or automated chain.
- **Cancellation:** a request already transmitted to a provider cannot be retracted. The new consent applies only before that request. This is not an ongoing agent session.

## Synthetic QA and promotion gate

GitHub CI runs Python tests for C6B on both Ubuntu and Windows with **GROQ_API_KEY empty and both C6A and C6B opt-ins OFF**, plus existing C6A/C5/C4 and desktop regressions. Mock transports exercise the authorized path; CI makes no live cloud calls.

Do not label C6B live network tested until the owner actually confirms a `/capri-review shadow ...` Groq result. Do not label C5 native GUI/voice accepted without separate owner acceptance. Keep the C6B PR Draft.

**Next:** H36-C6C (model proposal → a **separate** GUI preview, with one-shot and independent consent) should only be considered after explicit native approval UX and shadow-only privacy/regression QA. Multi-app H36-D requires separate operation-level authorization, especially for UIA text exposure and gesture/mouse conflicts.
