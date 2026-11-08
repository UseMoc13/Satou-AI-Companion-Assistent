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


---

## Windows acceptance checkpoint and C2 reliability repair — 2026-11-08

### Actual user-run regression, before C2 code changes

User checked out the C feature branch and reported:

| Test set | Observed result |
| --- | --- |
| New TaskFrame suite | **23/23 passed** |
| v5.17-B reliability + thermal suite | **26/26 passed** |
| Full Windows regression | **1069 total: 1065 passed, 4 skipped**, zero FAIL or ERROR; 43.257 seconds |

Four skips were Windows symlink-permission-specific cases. The
intentional argparse `error: --samples 1-30` text in the
negative-test fixture was followed by `ok`; it is not
a test failure. This verifies **the previous C implementation**,
not the new C2 reliability code added below.

### Real local three-task dialogue findings

User enabled `SATOU_TASK_CONTEXT_ENABLED=true` in CMD,
launched the real Satou CLI and created task slots #1 CRM,
#2 Gaming (Hollow Knight), and #3 Satou AI (Qwen/Piper).
Switching, listing, pausing and cross-model command
routing all completed **without a runtime exception**.

However, the **first CRM input** (`Kita sedang membuat modul
inventory pada aplikasi CRM Laravel.`) triggered
`ProviderError: Jawaban mencapai batas token...`
at the default 128-token generation cap.
The C manager stored **zero completed turns** for CRM,
so `!fast Apa proyek yang sedang kita bahas?`
later had no CRM dialogue to recover. The
qwen3.5:0.8b reply hallucinated an irrelevant answer.
**This is not proof of robust task continuity.**

Gaming slot #2 retained the user-provided Hollow Knight
subject but the model gave mostly generic discussion
prompts. Satou AI slot #3 retained the Qwen/Piper subject,
but the model invented a cloud-oriented architecture and
blurred the components' roles. These are real **semantic
quality/model limitations**, not proof of incorrect
transcript slot selection. An LLM saying it remembers a
subject is not a factual verification of its claims.

### C2 targeted repair: bounded user-authored Task Brief

New C2 changes on the **same Draft PR #21**, not merged:
- Manual text CLI command `/task-brief TEKS` records
  up to **700 characters** of **user-written** task
  description in the **active TaskFrame only**, RAM-only,
  without calling a model or storing it in SQLite.
- `/task-brief-clear` discards the active task brief
  without erasing completed dialogue or global facts.
- If and **only if** the **first** local non-streaming
  model attempt for a task returns an explicit Ollama
  `done_reason=length`, the original *user message*
  (up to 700 characters, without terminal/bidi control
  characters) is retained as a **recovered Task Brief**
  when no completed transcript or existing brief exists.
  The partial model answer is **never** stored.
- A later failed request cannot overwrite an existing
  user brief or successful transcript. Other failures,
  voice cancellation, disabled TaskFrames and in-flight
  responses for a now-inactive task do not auto-create
  a task brief. The automatic recovery changes
  **RAM-only context**, never the model's answer status.
- Local Ollama chat, `!fast`, voice-stream inference,
  and locally summarized approved research may receive
  an explicitly labelled **low-trust user brief**.
  Additional task-brief text is **not automatically sent**
  to Gemini on `!cloud` (other previously completed
  dialogue/history retains its existing cloud behavior).
  The task title is still never sent to the model.
- Task context commands and `/task-list` show **only the
  presence/origin** of the brief; never print its raw text.
  Manual replacement/clear, cross-task separation,
  first-turn recovery and cloud non-forwarding are covered
  by **12 additional synthetic offline tests**.
- All new behavior remains behind the **existing
  SATOU_TASK_CONTEXT_ENABLED=false** default flag.
  No model upgrade or global output-budget change.

**Cloud privacy boundary:** `/task-brief` does not
directly append extra brief text to a `!cloud` request.
However, a previous **assistant reply could repeat or
paraphrase** that brief in the normal task history.
An explicitly requested `!cloud` turn still uses
the existing conversation-history forwarding
rules. Therefore this is *not* a guarantee that
brief contents can never be included in user-approved
cloud traffic. Avoid sensitive task details when
choosing cloud routing; cloud permissions and
history-sharing controls are separate future work.

**Operational implication:** a task's initial **description
should preferably be set through `/task-brief`**, which
requires **no model generation at all**. This directly
addresses the default-model's tendency to use excessive
output tokens when merely acknowledging a new topic.

Example (CMD, after successful new regression tests):

```text
/task-start CRM
/task-brief Saya mengembangkan aplikasi CRM Laravel. Fokus: inventory, stock_movements, dan PostgreSQL.
/task-start Gaming
/task-brief Bahas Hollow Knight, terutama eksplorasi dan mekanik.
/task-start Satou AI
/task-brief Satou adalah desktop voice assistant lokal: Whisper untuk STT, Qwen untuk LLM, Piper untuk TTS; cloud hanya bila eksplisit diizinkan.
/task-list
/task-switch 1
!fast Sebutkan fokus modul CRM tadi dalam satu kalimat.
/task-switch 3
!local Jelaskan peran Whisper, Qwen, dan Piper masing-masing satu kalimat.
/task-brief-clear
/task-list
/exit
```

When the 0.8B model is still incoherent, this is
**model quality failure**, not necessarily task isolation
failure. Prefer rechecking with `!local` and reviewing
actual answers. Nothing in C2 asserts the fast model
passed human quality evaluation; that is a future
model selection/routing decision.

### C2 release gating — new code needs new Windows tests

```bat
git pull --ff-only
python -m unittest discover -s tests -p "test_v517_c_task_context.py" -v
python -m unittest discover -s tests -p "test_v517_b_reliability_thermal.py" -v
python -m unittest discover -s tests -v
```

**Expected new test inventory:** focused TaskFrame tests
are now **35** (23 old + 12 new), and a complete
suite will include 12 more tests than the last
reported **1069** baseline if no other cases change.
Do **not** report them as passed before Windows
actually runs them.

Only after offline tests pass should a minimal
explicit Task Brief smoke be run via CMD with
`set SATOU_TASK_CONTEXT_ENABLED=true` (remember
`set SATOU_TASK_CONTEXT_ENABLED=` on exit).
There is no reason to run long thermal benchmark
loops or switch production model defaults in this
phase. PR #21 stays DRAFT; no merge/migration
or new cloud permission is authorized.


---

## C2 Windows follow-up: Task Brief validation PASSED — 2026-11-08

The user checked out `8367965` on their Windows machine, then
ran the **new C2 source**, not only the previous C baseline.

### Observed test results

| Verification | Windows observed |
| --- | --- |
| `test_v517_c_task_context.py` | **35/35 passed**, 0 failed/error (0.021 s) |
| Entire `tests` directory | **1081 cases**, **1077 passed**, **4 skipped** (Windows symlink permission), **0 failed/error** (25.349 s) |
| Code update | `git pull --ff-only` to `8367965`, fast-forward |
| Opt-in | `set SATOU_TASK_CONTEXT_ENABLED=true` only for the smoke session, then cleared in CMD |

The intentionally printed argparse rejection for
`--samples`/`--interval` during a negative test
was followed by `ok`; it is not a failure.

### Real local two-task smoke (user submitted full CLI output)

1. `/task-start CRM` -> `/task-brief ...inventory dan stock_movements menggunakan PostgreSQL.` accepted without inference.
2. `!fast Sebutkan fokus tugas kita dalam satu kalimat.`: **qwen3.5:0.8b** gave a relevant inventory/stock-movement/PostgreSQL/Laravel answer, **50 output tokens**, prompt 0.83s, generation 0.49s, load 0.27s.
3. `/task-start Gaming` -> `/task-brief ...Hollow Knight.` accepted.
4. `!local Apa game yang sedang kita bahas?`: **qwen3.5:2b** correctly identified Hollow Knight; reply added unsolicited details (e.g., Game Pass). Those details are **not verified** by this test.
5. `/task-switch 1` -> `!local Jelaskan kembali fokus pengembangan CRM kita.`: **qwen3.5:2b** returned to PostgreSQL inventory/stock movement, not Gaming. 86 output tokens, generation 2.21s.
6. `/task-list`: 2/5 TaskFrames; CRM active with **2 completed turns** and manual brief; Gaming suspended with **1 completed turn** and manual brief. Application exited and temporary setting cleared.

**Supported acceptance:** TaskBrief manual creation, presence status, transcript separation, and real **0.8B -> 2B** handoff across two task topics now operate with relevant local replies. The previous first-message context-loss scenario is **avoided** when the initial task description is explicitly saved as a Task Brief.

**Not established by this smoke:** automatic first-turn `done_reason=length` recovery on real Ollama (only **synthetically tested**); live voice/stream interruptions during task switch; long-session truncation quality; restart persistence (not implemented); all possible task cross-contamination; factual correctness of unsolicited model details; thermal behavior under continuous tasks; or privacy guarantees from a real `!cloud` call.

**Milestone disposition:** v5.17-C2's narrowly scoped **offline Windows and manual two-task acceptance gates have passed**. Keep Draft PR #21 stacked on B #20 and A3 #19, default flag **OFF**. Remaining stress/voice/security evaluations should be tracked separately; do not equate context routing success with model quality or production readiness.

**Recommended next milestone:** v5.17-D Model Registry & Sticky Router, first implemented as a **default-OFF**, offline-verifiable foundation: explicit model role/capability registry, deterministic opt-in routing policy based on requests and known model roles, shared TaskFrame context owner, conservative VRAM residency/thermal gate, no unapproved model pulls/cloud inference and no automatic change to default models. This recommendation is a plan, not an implemented feature.
