# S13-D2B2 — Existing Legacy Facts Integration

## Baseline

Owner verified S13-D2B focused 23/23 PASS; full 1368 OK (2 skipped).
Shared project Aurora was correctly retrieved by both managed characters.
Desktop build 5.2s and 386 desktop smoke checks passed previously.
Direct recall punctuation was fixed. Manual per-character Experience
GUI acceptance remains to be confirmed independently.

## What this milestone changes

Settings > Memory Library now includes a second **Legacy Facts** section
on the same scrollable page, directly below Structured Memory.
Users can choose shared user facts or facts belonging to the selected
character (Satou or Capri), load the original records, browse paginated
results, inspect the source, edit the value, and delete an entry.

These are **the actual existing companion_facts records** in local
data_dir/satou.db. No import, merge, copy, remapping or hidden backfill.
The same facts continue to be used by the existing memory retrieval
and /remember-fact and /forget-fact commands. New Structured Memory
notes stay independent. The GUI shows 'legacy:companion_facts'.

The existing schema already uses owners 'user', 'assistant' (Satou)
and 'assistant:capri' (Capri). The UI maps these safely and never
shows or allows editing another character's assistant facts.
Character identity records ('assistant.name') cannot be edited or
deleted through this manager; use the existing managed character
identity instead. User name and other approved user facts remain
editable by their existing integer IDs.

## Safety and UX

- Read-only opening: no migration and no modification to existing data.
- Up to 20 results per page, deterministic descending ID order.
- Entry category/owner/source are immutable. Edits change only value
  (2-150 characters), keeping original ID and creation timestamp.
- Explicit confirmation before editing or deleting. No undo and
  no guarantee of secure erasure from backups or other copies.
- Server checks exact record id, owner, key and prior value under an
  immediate SQLite transaction. If another session changed the record
  after it was displayed, the operation is rejected and user must
  reload instead of silently overwriting a newer value.
- Duplicate hints are conservative, read-only overlaps between an
  existing fact and manually managed notes within the same owner
  space; no auto-sync/merge/delete. Labels are possibilities, not
  proof of equivalent meaning. If the new library cannot be queried,
  legacy facts can still be viewed.
- Fact contents are local plaintext SQLite and shown in the local
  Settings GUI only on request; avoid storing actual secrets. Sensitive
  keywords and control characters are rejected for edits. Existing
  values may have been recorded under older policy and are not
  automatically rewritten or hidden. Legacy conversation logs remain.
- All mutations occur only on user button clicks during runtime IDLE,
  verified on the bound local desktop feed. A strict facts.request
  schema and correlation ID protect the bridge. No LLM invocation,
  external network call or extra model. No tool-control permissions.
- The usual GUI packet limit is unchanged (2KB input). The new facts
  ack is bounded to 48KB and is delivered via the existing protected
  settings acknowledgement queue. No new dependency or GPU load.

## Windows validation

Close the old avatar runtime, then execute:

    git fetch origin
    git switch --track origin/feature/s13-d2b2-legacy-facts-manager
    python -m unittest discover -s tests -p "test_legacy_facts_manager_s13_d2b2.py" -v
    python -m unittest discover -s tests -p "test_structured_memory_s13_d2b.py" -v
    python -m unittest discover -s tests -q
    dotnet build apps/satou-desktop/Satou.Desktop.csproj
    dotnet run --project apps/satou-desktop-smoke

20 new legacy-fact unit tests; expected full 1388 tests including
2 previously skipped tests, pending actual Windows execution.

Launch:

    python main.py --voice --avatar --choose-character

Open Settings > Memory Library; scroll below the Structured Memory
controls to Legacy Facts. Select User (Shared), load page.
Verify the facts already created using /remember-fact are shown
with source 'legacy:companion_facts' and timestamps.
Select a dummy user fact and edit its value. Confirm, refresh and
restart. Ask either character about the updated fact, verifying
the prior value is no longer used by legacy retrieval.

Select Selected Character; create dummy assistant facts first via
existing explicit commands if necessary. Verify a Satou-specific
assistant fact is invisible while Capri is selected, and vice versa.
Try the previous/next page controls when more than 20 rows exist.
Confirm duplicate hints only appear when content clearly overlaps
with a Structured Memory note, and never cause records to move.

Delete ONE dummy fact with confirmation, refresh, restart and verify
the fact disappeared without altering Structured Memory, D2A recent
dialogue, any other owner's facts, personality or TTS settings.
Do not delete a real important fact simply to test the feature.
Test a mutation during voice playback: it should be rejected.
Testing the stale-change guard should be done with disposable facts.

## Next phase

**S13-D2C**: opt-in Suggest & Review auto-extraction pipeline;
no automatic insertion into persistent facts until explicitly approved.
**S13-D2D**: confidence, conflicts and retrieval quality.
**S13-D3**: Emotion & Expression Engine.

Windows tests and GUI acceptance have not yet been run by the assistant.