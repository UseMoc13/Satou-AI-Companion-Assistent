# H36-A — Agent Desktop read-only tools in Capri Avatar GUI (2026-11-29)

Branch: `feature/h36-agent-desktop-capri-readonly-tools` from `feature/c5-3-capri-supertonic-step-ab`.

## Scope

This is **a first live Capri tool integration**, not an autonomous PC agent. Previous C16-PC-G1–G5.2 already established local Agent Desktop status, Notepad UIA observation, synthetic Notepad `SetValue` PoC, and independent readback. This increment exposes **only two existing local observation capabilities** through the existing Avatar Tools menu and its one-shot `tools.prepare` → `tools.preview` → `tools.decision` approval.

* `agent_desktop_status`: local installation/access readiness, sanitized codes only.
* `agent_desktop_notepad_summary`: sanitized UIA element **count**, Notepad-only, no UI text/ref/window ID, guarded by existing cooperative cross-process desktop input lock and a separate PC-only C16 control lease.

Default OFF: `SATOU_CAPRI_AGENT_DESKTOP_TOOLS_ENABLED=false`. To opt in, put `SATOU_CAPRI_AGENT_DESKTOP_TOOLS_ENABLED=true` in the **local untracked .env**, restart Capri, and use Avatar menu → Tools → one of the two read-only entries. Approval is requested **once per invocation**, cannot be re-used; a setting is not approval. Only Capri with Assistant Enabled may register these tools. Satou and Qwen/Groq tool planners still see the old three-tool list, even when the setting is enabled.

No actions: no `set-value`, `type`, `click`, `launch`, screenshot, clipboard, OCR, arbitrary app, file modification, or model-controlled desktop. Nothing calls the CLI on module import or startup. The existing G5 synthetic writer remains manual-only. No real desktop content goes to Groq/Gemini, logs, conversation history, or personal memory; tool results contain only boolean/count/safe reason enums. **Do not paste raw Agent Desktop snapshots into a cloud prompt.**

## Windows acceptance (OWNER RUN ONLY)

1. Keep any untracked data/backups. Do not use `git clean`, `reset --hard`, or `git add -A`.
2. Run offline mocks: `python -m unittest discover -s tests -p "test_h36_agent_desktop_capri_tools.py" -v`, then G2/G3/G4/G5 regressions.
3. Optional: `agent-desktop version`, `agent-desktop status`; confirm Notepad is a single known non-sensitive window.
4. Opt in through .env; restart Capri; open Avatar Tools menu. There must be two new read-only entries and the existing approval popup. Reject once: no UIA command. Approve `agent_desktop_status`: only status. Approve `agent_desktop_notepad_summary`: only element count. With gesture engine active or another lock owner, summary must fail closed.
5. Disable flag/restart Capri and verify the old three tools still appear and PC tools are unavailable.

`agent-desktop` CLI versions can differ; on Windows without live acceptance, a synthetic PASS is not proof UIA works. C16 G1 mode lease is process-local; the G7 input lock is cooperative, not an OS-wide authority. A read-only CLI may briefly hold the owner event loop (up to 10 seconds), so **do not enable in production until native Windows responsiveness is accepted**.

## Backlog after owner QA

H36-B: UI-driven PC tool permissions with persistent owner session, cancellation watchdog and progress. H36-C: explicit per-action scoped Notepad/general app control with fresh ref/identity verification, no automatic retries. H36-D: local model proposals only after privacy review; no full desktop tree sent to cloud. Preserve G5 checkpoints and C5.3 Supertonic 6-step production.
