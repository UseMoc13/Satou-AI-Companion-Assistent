# H36-C4 — Inline Chat Slash Catalog & Groq Planner Boundary (2026-11-30)

## Scope

**Base:** owner-accepted (happy path) H36-C3B.1 Windows focus branch, with 18/18 focused Python tests and 66/66 PC smoke tests. This milestone makes `/` a **client-only, inline, type-to-filter local tool catalog** inside the Capri Chat input. It intentionally does **not** connect Groq, Qwen, voice, chat model text, or the slash search itself to Agent Desktop actions.

**Manual PC focus remains a separate native Settings flow.** The search result `pc_control` navigates to Settings → PC Control; it never acts as a `SafeToolRegistry` tool and cannot grant permission to `focus_notepad`. The existing H36-C3B.1 action gateway, session lease, STOP/PAUSE, one-time user approval, target validation and bounded status remain the only focus path.

## Chat UX

1. Open Capri Chat, type `/`: inline, scrollable Night City list appears **above the composer**, without hiding/replacing the draft or shifting focus out of the textbox.
2. Type `/agent`, `/notepad`, `/workspace` or another matching identifier/description to narrow the visible list locally as you type.
3. Use **↑ / ↓** to navigate, **Enter** or mouse click to select, and **Esc** to dismiss and clear the slash query. An unknown match shows a non-actionable "Tidak ada tool yang cocok" row.
4. For an actual `local_read` tool returned by the existing validated catalog, selecting runs the **existing** `submitTool → ToolPermissionGateway → GUI preview → user approval` flow; selecting does **not** automatically approve or execute. File-path tools still ask for a workspace-relative path before preparing the tool.
5. For `pc_control` (Settings navigation only), selecting opens the PC Control page without requesting or approving any PC mutation.
6. Existing `/tools` and `/tools --json` commands retain their established separate local catalog behavior; a slash anywhere other than the beginning of a bare slash query remains ordinary user text (e.g. `x/y`).
7. Other malformed or unknown slash text is **not** forwarded to chat/Groq as a fallback. Chat quick-composer cannot trigger a tool by submitting a slash string, preventing an indirect action from a non-chat UI.

The initial `/` control button and radial Tool Palette remain compatible, retaining their existing explicit click-driven selection flow.

## Security invariants

- The filter receives **only a list of validated `local_read` catalog entries provided by Python** plus one locally hardcoded Settings navigation choice.
- No `cmd`, shell arguments, user-selected window identifiers, clipboard, screenshot, raw UI tree, memory, file content, credentials, private window title or network call is introduced.
- The selected result is cross-checked against a fresh copy of the displayed **local allowlist** before calling the already existing GUI tool request. No guessed tool names or arbitrary strings can bypass that route.
- `pc_control` selection routes to Settings only; the Agent Desktop focus permission boundary is unchanged.
- Pure `CapriSlashCatalog` filtering has a 65-character search syntax bound, ten-result cap, exact accepted token characters, and rejects unknown, duplicate or malformed non-search syntaxes. Direct chat transport still rejects arbitrary slash/! commands.
- No expansion of Groq cloud routing, tool result return, model-chosen action execution, Gesture permissions, or owner mouse-takeover exceptions.

## Future Groq × Agent Desktop (separate milestones, not enabled by H36-C4)

The user chose Groq with enabled ZDR as a potential **planner**, while keeping Agent Desktop as a **Windows-local executor** and Capri as **policy and consent authority**. ZDR can limit provider-side retention; it does **not** make transmitted data local, non-sensitive, or inherently safe. UI Automation's accessibility tree avoids the need for continuous screenshots but can still expose document text, private names, form values, notifications, or adversarial page content. Agent Desktop also offers separate screenshot operations; **none** are enabled by this milestone.

For H36-C5/C6, use a staged, auditable architecture:

1. **Planner OFF by default** with an explicit local opt-in and visible `Groq planner active` indicator. Preserve a Local Only option when private data is in scope.
2. **Suggestion-only initial tools**: pass to Groq only a compact **static allowlisted tool schema/ID** and user text explicitly authorized for cloud. No raw accessibility trees, screen contents, file paths, clipboard or system secrets.
3. **Typed local proposal**: accept only known enumerated tool names, strict JSON argument schema, maximum sizes, and user+session correlation. Reject unexpected targets, prompt-injected content, arbitrary URLs, commands, missing approvals, and stale/replayed proposals. Never execute returned natural language as a shell command.
4. **Second independent permission stage**: show local human-readable target, scope and effect; require a new per-action consent. High-risk or multi-step workflows require additional scoped authorization and per-step verification. Never equate ZDR, model tool selection, saved preferences, or READ-ONLY session with execution permission.
5. **Local result redaction before cloud return**: default no result upload. Optionally send only fixed enums like `focus_verified` after explicit approval, not UI tree text, titles, raw windows, file content, or tool stdout.
6. **Defensive observations**: treat UI text and accessibility labels as untrusted data, not model instructions. Require explicit review for cross-app transitions, uploads, messages, clipboard, file changes and irreversible actions. STOP/pointer takeover/gesture revokes pending work, with no unsafe automatic retry.
7. **Synthetic/shadow evaluation and Windows owner QA before execution**: adversarial UI strings, malformed Groq proposals, quota errors, delayed replies, STOP after proposal, target change, cloud disable mid-task, and zero/multiple windows. Make cloud failure degrade to **no action**, with a separate local manual fallback only on user request.

This is a **future design**; it does not claim an integrated Groq planner or that ZDR eliminates transfer-time exposure.

## Tests

```powershell
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-slash-catalog-smoke/Satou.SlashCatalog.Smoke.csproj --configuration Release
python -m unittest discover -s tests -p "test_h36_c3b_pc_gui_consent.py" -v
dotnet run --project apps/satou-pc-control-smoke/Satou.PcControl.Smoke.csproj --configuration Release
```

**Verified automated results:** [H36 CI #46294262850](https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46294262850) **3/3 PASS** on the executable code: Python **239/239** tests on Windows, **239/239** on Ubuntu; Windows .NET WinForms build PASS; new H36-C4 slash catalog smoke **26/26 PASS**; PC Control manager smoke **66/66 PASS**; hold-menu smoke **7/7 PASS**. These are synthetic checks, **not a live Windows usability acceptance**. The subsequent documentation-only commits did not change executable behavior.

Native Windows owner checks: slash appears as you type without input focus loss, filter and keyboard navigation, Esc without action, malicious/non-command slash not sent to model, actual read-only tool still requires its separate preview confirmation, `pc_control` opens Settings only and does not focus Notepad, Gesture/STOP and C3B.1 focus still work. Keep PR Draft pending these checks.
