# S13-D2C2 — Memory Suggestions Review GUI

Branch: `feature/s13-d2c2-memory-suggestions-gui`
Base: `feature/s13-d2f1-free-only-hybrid`
Status: **implemented in GitHub; awaiting Windows runtime and full regression verification**.

Windows baseline supplied by developer/user on 2026-11-22:
`python -m unittest discover -s tests -q` -> **1430 tests OK, 2 skipped**
at D2F1 commit `4118c46`. The current D2C2 adds **15 new mocked GUI
review tests**. Expected total when unchanged other tests: **1445 tests,
2 skipped**, but this number is not yet independently verified on Windows.

## UX

Open desktop app using:
`python main.py --voice --avatar --character satou`
(or choose Capri in the managed-character launcher).

Open Settings -> **Memory Review**.

- Click **Muat / Refresh Usulan** to list pending suggestions.
- Select a suggestion to view source character, category, title, and EXACT
  content that would become a shared memory note.
- **Setujui** invokes an explicit Yes/No confirmation dialog, then sends
  `suggestion_id` plus the displayed `expected_content` snapshot.
  The Python runtime checks that the pending record still matches; only
  then inserts it into the curated Shared User Memory Library.
- **Tolak** also asks confirmation and records a permanent tombstone so
  the same exact candidate won't reappear.
- List refresh after a successful review. On conflict with existing
  curated/legacy memory, approval FAILS CLOSED; the pending item remains.
  Review Memory Library or Legacy Facts manually to resolve collisions.

All characters share pending user suggestions, and the original
`source_character` is shown in the UI. The **current active character**
must match the request; a character switch requires loading the list
again.

## Configuration and restrictions

In local `.env` (restart runtime after changing):

```ini
SATOU_MEMORY_SUGGEST_ENABLED=true
```

`false` is the default. The GUI does not enable auto-capture by itself.
This feature is separate from legacy
`SATOU_COMPANION_AUTO_CAPTURE`; do not enable the old auto-capture
as part of this milestone.

The current D2C1 extractor is intentionally conservative and may only
notice an explicit preference or current project phrased clearly. It
does not yet support natural multi-turn clarification such as
Hollow Knight -> Arknights (scheduled for D2C3). No LLM extraction,
automatic memory writes, or autonomous questions are added here.

No internet/cloud tool invocation, prompt-based tool run or GUI direct
SQLite write is permitted. The protocol is a typed message
`suggestions.request`, validated twice (incoming bridge and
authoritative engine), and only processed when idle without a pending
voice transcript. Response `suggestions.result` remains in a
lossless high-priority bounded message queue; it is accepted by the UI
only when its `request_id` matches the outstanding request.

Stored suggestions and their curated counterpart live in local,
unencrypted SQLite. Never store passwords, API keys, contact details,
or other sensitive secrets in these notes. Review popup confirmation
is not the same as agreeing to cloud transmission.

## Test (PowerShell, on D2C2 branch)

```powershell
git fetch origin
git switch --track origin/feature/s13-d2c2-memory-suggestions-gui
python -m unittest discover -s tests -p "test_memory_suggestions_gui_s13_d2c2.py" -v
python -m unittest discover -s tests -p "test_memory_suggestions_s13_d2c1.py" -v
python -m unittest discover -s tests -p "test_hybrid_free_only_s13_d2f1.py" -v
python -m unittest discover -s tests -q
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke
```

Smoke manually:
1. With suggestions disabled, Memory Review returns an opt-in
   error; it never approves anything.
2. With opt-in true, type `Aku suka bermain Arknights.` in the GUI chat.
   Wait for the local response to complete.
3. Open Settings > Memory Review > Refresh. Inspect the proposal.
4. Click Setujui, cancel dialog -> no change. Click again and confirm
   -> proposal disappears; inspect Shared Memory Library.
5. Create another proposal (`Aku suka teh melati.`), click Tolak ->
   proposal disappears without changing library.
6. When voice is recording/processing or awaiting confirmation, review
   is rejected. Check requests from the wrong character are rejected.
7. Verify an existing conflicting Game memory blocks approval with
   an actionable error; never overwrites the older note.
8. Confirm both Satou and Capri can read accepted shared memory
   through the LOCAL recall feature.

## Follow-on roadmap

S13-D2C3: Conversational Memory Clarification with provenance,
time-sensitive activity history and modest dialogue initiative.
S13-D2E: discoverable Tools button and searchable `/` command palette;
keep the existing command execution permission gates.
S13-D3: naturalness benchmark for installed Qwen3.5 4B vs consented
Gemini Free Tier.
