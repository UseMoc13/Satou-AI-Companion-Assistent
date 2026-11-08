# Satou v5.17-C — Unified Task Context (Draft)

**Status:** implemented on `feature/v5-17-c-unified-task-context`,
stacked on v5.17-B Draft PR #20. **Windows tests and live behavior are
not yet validated.** This is an explicit TaskFrame foundation, not
automatic topic detection or a finished agent scheduler.

## What this implementation actually provides

A single `TaskContextManager` belongs to **one Assistant instance**.
It stores up to **five** named TaskFrames, one active at a time,
plus an independent general-conversation slot. A TaskFrame contains
an ascending session-local ID, **user-provided display title**,
and the last **12 completed user/assistant turn pairs**, within
a maximum **20,000-character** snapshot budget. Titles are
labels, **not system instructions or authoritative facts**.

TaskFrame content remains **in RAM**, with no SQLite tables, no
new database writes, no automatic model calls, no web requests,
and no task-summary generation. Restarting Satou discards it.
It does NOT alter the existing persistent personal memory,
knowledge store, web consent settings, or tool authorization.
Previous AI replies appear in transcript history **as dialogue,
not verified facts or proof of PC actions**.

To avoid invented context, task creation and selection are
**explicit text-CLI commands only**. The voice microphone
text is never parsed as a slash command. A new task has
an **empty** initial transcript: explain the task in your
first actual chat turn after creating it. The title is
intentionally NOT forwarded to the LLM. This prevents
an unverified label from becoming an instruction or fact.

### Manual commands (after opt-in)

| Text CLI command | Behavior |
| --- | --- |
| `/task-start NAMA TUGAS` | Create a new, empty TaskFrame and make it active |
| `/task-list` | List IDs, user-given titles, active/suspended state and transcript counts; **never print raw chat** |
| `/task-status` | Alias for list, read-only |
| `/task-switch ID` | Snapshot the current history and restore that ID's isolated transcript |
| `/task-pause` | Suspend current TaskFrame and return to the separate general conversation |
| `/task-close ID` | Remove that task from RAM; if active, return to general chat |
| `/reset` | Clear **all** ephemeral TaskFrames and active/general chat history; permanent personal memory unchanged |
| `!fast TEKS`, `!local TEKS` | Explicit existing model override. The **same active TaskFrame** remains the context owner across models |

The commands do **not** send prompts to an LLM, run tools,
grant cloud/web access, or silently classify an ordinary
message as a task switch. Invalid IDs, malformed transcript
slots, unsafe hidden text-control characters and a sixth
TaskFrame fail before changing task selection. Task IDs are
not reused within a session, including after `/reset`.

Task switching also clears any **ephemeral** research Claim
ID follow-up session and pending answer-candidate preview,
so the preview/claim ID from one topic is never reused as
that of another. SQLite facts, knowledge and explicit tool
approval policies remain in their existing stores and
may be relevant across tasks if the user's existing
settings allow retrieval; the isolation guarantee concerns
the **transient dialogue transcript**, not an isolated
profile/database for each task.

### One shared identity, multiple local models

Every `Assistant.reply` and `Assistant.reply_stream`
builds its history from the **currently selected task**,
regardless of explicit `!fast` or `!local` routing.
A fixed static prompt note reminds models that previous
AI answers are not verified evidence; no user-provided
TaskFrame title is injected into that note. Already
existing memory and explicit cloud handling remain
unchanged. No extra inference is performed to summarize
or reconstruct tasks.

A generation counter invalidates **in-flight** responses
if a task is switched, paused, closed or reset before
the response commits. For streaming, the counter is
checked at token delivery and immediately before
history commit. A stale/partial response never becomes
the conversation history of the next task. Already
spoken/displayed streaming tokens cannot be retracted;
the caller may display an interruption/error.
Successful context switches in text CLI are sequential,
while race tests simulate concurrent activity.

### Context budget / known limitations

- Up to **5 TaskFrames** + one general slot per Assistant.
- Keep the newest **12 complete pairs**, subject to
  **20,000 characters**. No cutting individual messages
  or manufacturing AI-generated summaries. Older pairs
  are omitted when a task is suspended; `/task-list`
  reports the number of omitted task turns.
- Oversized latest user/assistant pair that cannot fit
  the budget is omitted **whole**; on resumption the model
  may need the user to restate the missing context.
  This is a deliberate fail-safe rather than silently
  truncating a code block or fact.
- A task title alone is **not** enough context to resume
  a task. The user must seed task conversation with details.
- **No automatic topic-switch detection**, semantic topic
  matching, generated summaries, named workspace/task
  memory persistence, or long-term task tracking.
- **No general cross-process locking** or system-wide
  multimodel resource scheduling. Voice mode uses the
  same Assistant but the text-only task slash commands
  are not spoken commands. Concurrent client UIs will
  require explicit synchronization in a later milestone.
- Shared **personal memory** and local evidence retrieval
  are not per-task isolated. This is intentional separation
  of concerns, but not a guarantee against incorrect
  global retrieval relevance. Never promote assistant
  utterances into personal facts automatically.
- `!cloud` remains governed by its **existing explicit
  cloud flag, API key and user action**; TaskFrames do
  not grant cloud use.

## Example: three topics + model handoff

Copy these **inside** `python main.py` after opt-in:

```text
/task-start CRM
Saya sedang membuat aplikasi CRM Laravel dengan modul inventory.
Bantu jelaskan relasi inventories dengan stock_movements.
/task-start Game
Saya ingin membahas game Hollow Knight.
Apa yang menarik dari mekanik eksplorasinya?
/task-start AI Satou
Saya ingin mengembangkan voice AI lokal menggunakan Qwen dan Piper.
Apa langkah pengujian yang aman?
/task-list
/task-switch 1
!fast Ringkas kembali masalah inventory yang tadi kita bahas.
/task-switch 2
Lanjutkan diskusi eksplorasi game sebelumnya.
/task-switch 3
!local Apa langkah berikutnya untuk voice AI?
/task-pause
Kita kembali ke percakapan umum.
/task-switch 1
/task-list
/exit
```

The numbered IDs come from task creation order in that session.
All answers remain model-generated; this tests **history
selection** rather than guaranteeing factual quality.

## Windows setup and validation

**The new switch defaults to OFF.** After checking out
the **C branch**, use either CMD or PowerShell.

```bat
git fetch origin
git switch --track origin/feature/v5-17-c-unified-task-context
git pull --ff-only

REM Offline TaskFrame-focused tests, no Ollama call
python -m unittest discover -s tests -p "test_v517_c_task_context.py" -v

REM B compatibility + A benchmark suites
python -m unittest discover -s tests -p "test_v517_b_reliability_thermal.py" -v
python -m unittest discover -s tests -p "test_quality_benchmark*.py" -v

REM Full regression (B baseline was 1046 total, 4 Windows skips)
python -m unittest discover -s tests -v
```

Only if tests pass, **temporarily opt in**:

**CMD:**
```bat
set SATOU_TASK_CONTEXT_ENABLED=true
python main.py
set SATOU_TASK_CONTEXT_ENABLED=
```

**PowerShell:**
```powershell
$env:SATOU_TASK_CONTEXT_ENABLED = "true"
python main.py
Remove-Item Env:SATOU_TASK_CONTEXT_ENABLED -ErrorAction SilentlyContinue
```

Use the manual three-task scenario above to inspect
the model's real context continuity. The B thermal
guard remains **OFF by default**; if previously enabled
in your local `.env`, it stays subject to its own
policy. Do not run long benchmarks to test TaskFrames;
a few short text turns suffice.

## Acceptance checks (not yet passed)

- [ ] New TaskFrame-focused offline tests pass on Windows
- [ ] Existing full suite passes with only expected Windows symlink skips
- [ ] Three independent topics can be created and resumed without borrowing other task turns
- [ ] `!fast` then `!local` carry the same TaskFrame history
- [ ] `/task-list` does not expose entire transcript
- [ ] `/reset` clears task slots but preserves stored personal facts
- [ ] Stale mid-response switch causes no wrong-task history commit
- [ ] User reports real-model usefulness and any semantic context failures
- [ ] No new tool permission, database migration, model install, router default or unintended web/cloud access

PR stays **Draft** until acceptance evidence arrives. B's
previously Windows-verified reliability and thermal guard
code is inherited unchanged.
