# S13-D2A — Persistent character context

D1.5 owner acceptance: 6 focused tests passed, full 1319 discovered OK
(2 skipped), both Supertonic step configurations exercised. Owner finds
voice performance sufficient to proceed. Remaining first-audio latency,
CPU allocation, rare queue stalls, and dependency warning deferred to
final optimization. No change to TTS or model defaults in D2A.

## Behavior

Managed Satou/Capri sessions now have optional recent dialogue persistence
in SATOU_DATA_DIR/character_context.db (normally data/character_context.db).
Off by default for each character, explicitly enabled in Settings > Memory.
Only future completed ordinary local text/voice turns are stored. A pair
is written atomically. Deterministic identity answers are included.
Cancelled/failed incomplete LLM streams, explicit cloud replies and
web research replies are not written to this new store. No historical
backfill or migration from legacy interactions, memories or facts. The
store uses the existing sensitive-keyword guard; rejects blank, invalid,
command-like and oversized turns. This is not a comprehensive privacy
filter. Database is local plaintext SQLite, not encrypted. Never enter
secrets if persistence is enabled.

Retention per character: up to 12 user/assistant pairs, at most 12,000
characters combined, with at most 4,000 characters per message. Oldest
complete pairs are pruned. Startup restores the recent stored pairs of
the selected character; switching to a character not visited in the
current session loads its own saved context. Already visited characters
retain their bounded in-session history as in C2. Local LLM still receives
only last 12 messages (6 pairs) as before. Restored context is dialogue,
not verified facts, and small-model recall is not guaranteed. No
embeddings, second model, summary inference or training.

Cloud privacy: managed cloud replies no longer automatically include
character dialogue history, even when persistence is off. Existing
explicit current prompt, memory-fact/manual-note routing and cloud opt-in
settings retain their previous behavior. User should inspect existing
cloud/memory configuration before using cloud. New persistent dialogue
is not directly supplied to the cloud provider.

## UI

In managed desktop Settings > Memory, select Satou or Capri, load status.
Enable stores future successful turns for that character. Load previews
up to 500 characters per message of the last two persisted pairs.
Clear deletes the selected character's context from the new database
and in-process LLM history; persistence remains on if enabled.
Disable stops persistence, deletes saved context and clears the selected
character's in-process LLM history. Both destructive operations require
explicit confirmation. Facts, personality, voice preset, existing chatbox
display and legacy interaction logs remain independent and are NOT erased.
SQLite secure_delete enabled for normal deletion, not a guarantee of
forensic erasure from backups, journals, filesystem or other copies.
Preferences retained across restart. Other character unaffected.
Preview is a bounded local GUI response; no text uploaded externally.
The idle-only bound-feed protocol shares existing correlated settings
request slot. No new tool permissions or dependencies. Legacy sessions
do not open this character context DB. If DB unavailable, runtime
continues with in-session dialogue.

D2B will separately address structured memory manager CRUD and
user-controlled longer-lived facts/experiences; D2A is not unlimited
long-term recall or restoration of the GUI chatbox timeline.

## Windows validation

Close the previous desktop app before building.

```powershell
git fetch origin
git switch --track origin/feature/s13-d2a-persistent-context
python -m unittest discover -s tests -p "test_persistent_context_s13_d2a.py" -v
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke
python main.py --voice --avatar --choose-character
```

Start Satou. Open Settings > Memory, choose Satou, load status (Off on
first run), enable. Send an ordinary chat message with a nonsensitive
temporary test phrase, e.g. "Untuk tes percakapan ini, kata kode kita
adalah apel hijau." Wait for normal completion. Refresh status and
check preview. Switch Capri; enable its context and send different
test phrase ("jeruk biru"). Close and restart. Verify each character's
saved preview and ask it to recall its own temporary test phrase.
Small LLM may not recall precisely; preview and unit tests establish
storage/restore independent of generation. Verify shared user facts
remain available. Clear Capri while idle and refresh; check Satou's
context unaffected. Disable Capri; send another chat and restart to
verify no new persistent turns. Check busy requests refused and existing
voice/character/personality/ESC behavior. Do not test with real secrets.

```powershell
python -m unittest discover -s tests -q
```

15 new Python tests, expected total 1334 discovered (including 2 existing
skips). Build and actual Windows testing pending; no claim of test
execution in development environment.
