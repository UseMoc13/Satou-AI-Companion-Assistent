# S13-D2C3B — Natural Conversational Auto-Memory (local, opt-in)

Branch: `feature/s13-d2c3b-natural-auto-memory`
Base: `feature/s13-d2c3-contextual-game-memory`
Status: **verified in user-supplied Windows test log, 2026-11-22**.
D2C3B focused tests: **25/25 OK**. D2C3A focused tests: **24/24 OK**.
Full Python regression: **1,497 tests, OK (skipped=2)**.
Desktop `dotnet build`: **succeeded**. Desktop smoke: **391 checks PASS**.
Voice/runtime startup: successful with Satou and Capri; Qwen/Ollama and Supertonic
responded without a crash.

**Still pending:** a live end-to-end conversational Auto-Memory verification:
select the Auto mode in GUI, restart Python, speak the game scenario, confirm
the new `Aktivitas: Arknights` note in Memory Library, and verify an inline
opt-out leaves no new durable memory. The supplied runtime log includes model
responses/voice timings but not that particular memory acceptance scenario.
A `RequestsDependencyWarning` appeared at voice startup, which did not stop
the run.

## Goal & explicit privacy choice

After a natural clarification, Satou can respond conversationally and
**immediately save a small local activity note without asking
"Boleh kusimpan?"**, but ONLY after the user explicitly selects
**Conversational Auto** in Settings and restarts the Python runtime.

The source is a direct, clear user utterance in a live conversation,
NOT an LLM guess. For now only a constrained subset of Indonesian
game-activity dialogue is supported. This is not general-purpose
automatic extraction for every topic.

An example:

- User: "Sekarang aku lagi main Arknights."
- Satou: "Kamu dulu bilang suka Hollow Knight. Arknights ini buat
  ganti suasana, atau masih main dua-duanya?"
- User: "Belum tamat, cuma lagi bosen dan mau coba game lain dulu."
- Satou: "Oh, lagi ingin suasana berbeda, ya. Hollow Knight belum tentu
  kamu tinggalkan; semoga Arknights jadi selingan yang seru."
- Local **Shared Memory Library**: `Aktivitas: Arknights` =
  `Sedang mencoba Arknights. Hollow Knight belum tamat.
  Alasan: bosan.`
- Local event journal: `save_policy=automatic`,
  `source_character=satou`, `observed_at`, `confirmed_at`.

The original Hollow Knight preference is retained. A change in what
someone is PLAYING does not imply a change in what they LIKE.

## Four selectable modes (Settings > Memory Review)

| Mode | Local .env flags | Behavior |
| --- | --- | --- |
| Off | suggest=false, conversational=false, auto=false | No new suggestion/clarification |
| Review Only | true, false, false | Suggestions require explicit GUI review |
| Conversational | true, true, false | Grounded follow-up + explicit `ya simpan` |
| Conversational Auto | true, true, true | Grounded follow-up + auto-write only after clear clarification |

All four Settings selections also set
`SATOU_COMPANION_AUTO_CAPTURE=false` to disable **legacy direct-write**
capture. The GUI asks for an explicit confirmation, with a separate warning
for Auto mode. The change writes only allowlisted nonsecret keys to
`.env`, preserving Gemini API secrets, and takes effect **after restart**.
If manual .env configuration is used, this fourth legacy flag must also be
`false` for Auto mode to be authorized.

Manual equivalent:

```ini
SATOU_MEMORY_SUGGEST_ENABLED=true
SATOU_MEMORY_CONVERSATIONAL_ENABLED=true
SATOU_MEMORY_AUTO_SAVE_ENABLED=true
SATOU_COMPANION_AUTO_CAPTURE=false
```

**All flags are false by default except those already explicitly opted in by
the user.** No cloud is used to decide or write memory; Gemini Free Tier
permission and quotas are unchanged.

## Veto / private turns

A user can write "jangan simpan", "jangan diingat", "nggak perlu diingat",
"ga usah simpen", "tidak perlu disimpan", or "off the record", including
inline in a longer response. The runtime then:
- cancels any pending activity-memory proposal;
- does NOT save a structured memory, suggestion, or legacy auto-captured fact;
- does NOT append **this turn** to persistent Character Memory or optional
  `interactions` conversation log;
- continues the chat normally in the *current process session*.

This is not an erase-all command; past manually approved memories, previous
Character Memory turns, chatbox UI presentation, old exports/backups and
external files are separate. To delete a previously saved fact, use
Settings > Memory Library (explicit delete); broad conversational deletion
is a future milestone.

Even Auto mode retains NO direct writes from AI replies, web snippets,
OCR, screenshots, tools, `!cloud`, `!fast`, or memory retrieved from cloud.
A cloud/model-routing override also drops an unanswered local clarification.

## Commit lifecycle and safety

- A single prompted clarification is active at a time; pending state is RAM
  only (180-second expiry), and question initiative has a 180-second
  cooldown. Switching character clears pending state.
- The clear user reason is normalized into a bounded, conservative note.
  Negations, hypothetical statements, private-looking data, uncertain or
  unrelated answers cannot be auto-approved.
- For streamed voice, the proposal is staged as `auto_ready`, NOT written
  during the first yielded audio/text chunk. It is committed **only after
  the generator resumes to complete a successfully delivered answer**.
  Early stream cancellation abandons the proposal.
- Writes are local SQLite transactions that add a new note and journal
  event together. Matching note title / full Library capacity cause a
  non-success message; existing memories are not overwritten.
- `confirmed_game_activity.save_policy` distinguishes `automatic` from
  older `explicit` approvals. Existing D2C3A activity tables are
  migrated by adding this column with default `explicit`.
- Databases are unencrypted. Avoid storing secrets or sensitive information.
  Keyword/pattern screening cannot guarantee all personal data is detected.

## Windows test procedure

Close Satou first. Run these commands **one by one** from the repository:

```powershell
git fetch origin
git switch --track origin/feature/s13-d2c3b-natural-auto-memory

python -m unittest discover -s tests -p "test_natural_auto_memory_s13_d2c3b.py" -v
python -m unittest discover -s tests -p "test_conversational_game_s13_d2c3.py" -v
python -m unittest discover -s tests -q

dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke
```

Run `python main.py --voice --avatar --character satou`.
Open Settings > Memory Review > Mode memori percakapan >
**Conversational Auto**, confirm, save, then fully restart Satou before
testing dialogue.

Live checks:
1. With a real existing Hollow Knight preference, say
   "Sekarang aku lagi main Arknights." and wait for a natural grounded
   follow-up. If the model already asked a question itself, the extra
   follow-up is suppressed to avoid an awkward duplicate.
2. Answer "Belum tamat, cuma lagi bosen dan mau coba game lain dulu."
   Verify the reply **does not ask "Boleh kusimpan?"**, and
   `Aktivitas: Arknights` appears once in Memory Library.
3. Re-test in a **separate clean test data directory** with
   "Belum tamat, tapi nggak perlu diingat ya." No new note or logged
   turn should appear.
4. Try interrupted spoken reply with ESC, unrelated turns, fast/cloud
   overrides and switching Capri. None should approve the pending
   clarification.
5. Attempt the same activity a second time: old note remains, no silent
   overwrite; a conflict status is shown.

**Do not delete or overwrite your real existing memory to run tests.**
Use the provided unit tests (isolated temporary SQLite) for destructive
edge cases. Don't send API keys or actual personal memories in shared logs.

## Intentional limitations and next milestone

Natural response phrasing is still a local bounded template in the
conversational controller, not yet LLM-driven human-quality wording.
The regular Qwen chat model drives the initial conversational response.
Future **S13-D3A naturalness benchmark** can evaluate a local-LLM
rewriter without giving an LLM unrestricted write access.

D2C3B does not infer ongoing preferences, finish times or reasons beyond
what the user directly stated. Additions beyond game activities await
separate provenance/conflict-policy review (S13-D2D).
