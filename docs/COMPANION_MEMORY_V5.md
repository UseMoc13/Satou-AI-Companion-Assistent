# Satou AI Core v5 — Companion Memory Foundation

**Status:** Implemented on branch `develop`, pending Windows validation.
The last user validation before v5 was **120/120 tests passed** for Voice v4.3.

## Scope and safety

This upgrade does NOT change Piper, faster-whisper, Qwen3.5, keep_alive,
voice confirmation, or the PC tool permission system.

Existing `data/satou.db` is preserved: a new `companion_facts` table is
created using `CREATE TABLE IF NOT EXISTS`. The legacy `memories`,
`interactions`, and `tool_audit` tables are not deleted or migrated.

Each structured fact has:
- `owner`: `user` or `assistant` (separate namespaces)
- `key`: `name`, `likes`, `project` or `other`
- `value`: a short stored phrase
- creation and update timestamps

Names are single-valued per owner. Other facts are deduplicated. Context
retrieval is a small local lexical scorer with no additional model required.
Facts relevant to a question (for example, "Siapa nama saya?", "Apa yang
kamu ingat tentang saya?") are included as **untrusted data** in Satou's
system prompt and never treated as tool commands.

## Manual memory management (recommended)

```powershell
git switch develop
git pull origin develop
python -m unittest discover -s tests -v
python main.py
```

In the CLI:

```text
/remember-fact Nama saya Budi.
/remember-fact Saya suka Hollow Knight.
/remember-fact Saya sedang mengerjakan proyek CRM.
/remember-fact Nama kamu adalah Satou.
/facts
/forget-fact 1
```

`/forget-fact` takes the **ID shown by /facts**, not the old `/memories`
ID. The old commands `/remember`, `/memories`, `/forget` remain
unchanged and manage the existing legacy table.

You can ask normal questions such as "Siapa nama saya?" or "Apa yang kamu
ingat tentang saya?". Satou adds matching facts to Qwen's context. Actual
model wording can vary; use `/facts` for an authoritative list.

### Auto-capture is opt-in

```dotenv
SATOU_COMPANION_MEMORY=true
SATOU_COMPANION_AUTO_CAPTURE=false
```

`false` is the default. With it, ordinary text or voice chat does **not**
automatically create persistent companion facts. Only the explicit
`/remember-fact` command does.

To experiment with auto-capture:

```dotenv
SATOU_COMPANION_AUTO_CAPTURE=true
```

Only short, clear patterns are recognized: `Nama saya ...`,
`Saya suka ...`, `Saya sedang mengerjakan proyek ...`, and
`Nama kamu adalah ...`. A basic sensitive-term filter rejects
obvious credentials and sensitive data. However, **this is not a
complete privacy classifier**: inspect `/facts` regularly and keep
auto-capture off if you prefer stronger control.

Auto-capture occurs only **after** a complete successful local/cloud
response or fully generated voice stream; interrupted or failed streams
do not save a fact. Unconfirmed Whisper transcriptions cannot save any
fact because they are held before reaching the assistant.

## Privacy notes and limitations

- Companion memory stays in the local SQLite file; it is not synced to
  any cloud service by this feature.
- Selecting the separately enabled `!cloud` backend may send relevant
  memory context to that backend, as part of the prompt. Use only local
  mode if you want all conversations and related memory to remain local.
- Memory retrieval is lexical, not embeddings. Semantic similarity and
  complex preferences require a future upgrade.
- There is no automatic summarization of entire conversations and no
  uncontrolled extraction of health/financial/political information.
- Recalling a fact is not a guarantee that a small language model will
  quote it perfectly. The SQLite `/facts` list is the source of truth.
- New commands and memory are available in **text CLI**. Voice remains
  chat-only, with physical-key confirmation and no voice PC tool actions.

## Tests

The v5 offline tests cover fact extraction, sensitive input rejection,
separate user/assistant namespaces, duplication, name replacement,
database compatibility, relevance, explicit CLI commands, opt-in
capture, and canceled voice streams.

The previously validated suite has 120 tests. This release adds **16
tests** in `tests/test_companion_memory.py`, so **136 tests are expected**
pending Windows validation.

## Next step

After the database and manual controls pass Windows testing, prioritize
companion memory retrieval quality: opt-in local embeddings, recency,
forgetting old preferences, and memory relevance scoring. Avoid model
auto-extraction until there is a review/approval queue.
