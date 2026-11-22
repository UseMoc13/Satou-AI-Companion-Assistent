# S13-D2B — Manual Structured Memory Library

## Baseline

Owner validated S13-D2A.1: 11/11 focused tests, 1345 discovered OK
(2 skipped), 17.628s. Live after restart: Satou recalled apel hijau,
Capri recalled jeruk biru. First audio 4.34/4.84s for these direct
recalls. No voice, STT or LLM model changes in D2B.

## New local memory spaces

- Shared User (both characters): Preference, Project or Note.
- Satou Character Experience: Experience or Note.
- Capri Character Experience: Experience or Note.

Each independent space has a 24-entry limit, stable integer IDs,
titles 2–60 characters, content 2–280 characters, category, and
server-generated timestamps. Explicit add/edit/delete in
Settings > Memory Library. Edit retains ID and creation time.
Duplicate case-insensitive title in the same category is rejected.
Scoped delete cannot affect another character's entries.

Rows are in a new managed_memory table in data_dir/satou.db,
the existing local plaintext SQLite database. No new dependency,
encryption or network call. Transactions use parameterized SQL,
rollback on error, short-lived handles, secure_delete ON for local
deletions. Do not store real secrets; keyword filtering cannot
guarantee privacy. Backups and legacy logs are not erased.

The existing companion_facts, old freeform memories, interactions,
tool_audit and character_context.db are NOT migrated, deleted,
or currently displayed in the new library GUI. There is no
automatic fact extraction or inference from assistant replies.
Existing /remember-fact functionality remains separate.

## Retrieval and permissions

Local Ollama responses select up to 3 relevant user-curated records
with lexical scoring and a 560-character aggregate context budget.
Values are JSON-quoted as untrusted memory data, never runtime
instructions. A narrow explicit query such as
'Apa yang kamu ingat tentang proyekku?' can return a category-matched
saved entry directly. Others use normal LLM dialogue. Character
experience notes from Capri are not retrieved by Satou and vice versa.
Shared User notes can be retrieved by either character.

No memory entry grants PC tools, window movement, cursor interaction
or prank permission. New structured records do not automatically
go to managed cloud calls. Prior fact/cloud settings are unchanged.

GUI request library.request: v1 strict exact fields and request id,
scopes shared/character; actions list/add/edit/delete; revalidation
in voice engine at IDLE only, bound desktop callback. Acks are
correlated library.result. New memory message caps 4KB inbound
and 48KB outbound; ordinary chat and other control sizes are
unchanged. Existing queue preserves result acks under pressure.

## Windows acceptance tests

Close the old desktop application, then run:

    git fetch origin
    git switch --track origin/feature/s13-d2b-structured-memory
    python -m unittest discover -s tests -p "test_structured_memory_s13_d2b.py" -v
    python -m unittest discover -s tests -p "test_persistent_context_s13_d2a.py" -v
    python -m unittest discover -s tests -p "test_dialogue_recall_s13_d2a_1.py" -v
    dotnet build apps/satou-desktop/Satou.Desktop.csproj
    dotnet run --project apps/satou-desktop-smoke
    python -m unittest discover -s tests -q

22 new focused tests; full expected approximately 1367 tests,
including 2 previous skips. Actual Windows build/tests are pending.

Start:

    python main.py --voice --avatar --choose-character

1. Settings > Memory Library > Shared User > Load. Add Project
   title Aurora; content 'Aplikasi desktop untuk belajar Python.'
   (dummy data). Restart, ask both characters: 'Apa yang kamu ingat
   tentang proyekku?' Both should recall the shared entry.
2. Satou > Character Experience > add title Sesi belajar, content
   'Pernah membahas database bersama.' Capri > Character Experience
   > add title Uji avatar, content 'Pernah menguji animasi chibi.'
   Confirm each character sees only its own experience.
3. Select/edit/reload/restart; verify updated value is retrieved.
4. Delete a selected entry; confirm it disappears and does not
   reappear. Verify D2A recent dialogue and older user facts remain.
5. Try an edit while voice is speaking: should be rejected.
   Test ESC and switching characters, existing chat and Voice Studio.

Do not use actual passwords or personal secrets in acceptance tests.
If a settings request hangs, capture both terminal and GUI messages;
do not delete local databases or legacy memories as a workaround.

## Next

D2B2: optional unified GUI editor for older explicitly approved
companion_facts, without silent migration. D3: Emotion/Expression.
D4: Emotional Voice. E1-E3: permissioned playful desktop events.
S20: final latency and CPU optimization.