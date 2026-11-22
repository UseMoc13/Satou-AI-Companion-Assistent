# S13-D2D1 — Topic Engagement Tracking (2026-11-22)

**Branch:** `feature/s13-d2d1-topic-engagement-tracker`  
**Base:** `feature/s13-d2c3b2-contextual-game-references`  
**Status:** changes committed to GitHub; Windows unit/full regression and desktop build are **NOT yet verified** for this branch.

This is the foundation for the planned **Contextual Awareness & Perception Memory**
architecture. It is **not** Perception Memory yet, and it does not send any
new instruction to Qwen or change avatar behavior.

## What D2D1 does

- After a **successful completed ordinary LOCAL user conversation turn**,
  find bounded exact keyword categories. The current categories are:
  `projects` (Proyek), `studies` (Perkuliahan),
  `work` (Pekerjaan), `coding` (Pemrograman), and
  `games` (Game & hiburan).
- Keep **only day + category + daily count** in the separate local
  `data/topic_engagement.db` SQLite database. There are no raw user
  messages, quotes, embeddings, personal names, source texts, model
  responses, or per-character IDs in this DB. Satou and Capri share the
  same aggregate counts.
- An utterance can increment multiple topics once each.
  Counts are limited to **20 per topic per day**.
- `recurring=true` requires **at least 3 mentions across at least 2
  distinct days** within the configured retention window. It means
  only **frequently discussed**, never `likes`, `is_busy`,
  `feels_stressed`, `is_a_student`, or `works_at`.
- Exclude utterances mentioning potentially sensitive/private content,
  long numeric sequences, email addresses or URLs. A user turn with
  "jangan simpan", "tidak perlu diingat", or "off the record"
  is not counted. This is a best-effort classifier, not a privacy
  guarantee; leaving the feature OFF is the strongest option.
- Never count cloud/Free Tier calls (including local fallback after
  `!cloud`), explicit `!fast`/`!local` overrides, web-search outputs,
  UI screenshot/OCR/tool text, assistant replies, pending or canceled
  voice streams. Does not auto-save any Memory Library fact.
- No additional model is loaded or kept active. Regex and SQLite are
  inexpensive relative to normal LLM/STT/TTS inference.

**Note:** Character Memory and optional conversation logs are **separate**
existing features and may already store raw transcripts according to
their own settings. D2D1's aggregate-only promise applies specifically
to `topic_engagement.db`, not to all existing memory storage.

## Opt-in Settings UI

Open **Settings > Topic Awareness**. Select:
- Enable Topic Engagement Tracking (OFF by default);
- One or more allowed categories;
- Retention: 1 / 3 / 7 days (default 7).

Click Save and **restart the Satou Python runtime**. The separate
newly created page appears alongside Memory Review for managed
Satou/Capri desktop sessions. No cloud permission or previous
Conversational Auto-Memory permission is changed.

Alternatively add to local `.env`:

```ini
SATOU_TOPIC_TRACKING_ENABLED=true
SATOU_TOPIC_CATEGORIES=projects,studies,work,coding,games
SATOU_TOPIC_RETENTION_DAYS=7
```

These are strict allowlisted values. Do not enable tracking of
personal/sensitive content. The above categories exclude personal-life
topics by design. No inferred impressions are exposed to the LLM yet.

## Terminal commands

```text
/topic-stats
/topic-clear
```

`/topic-stats` prints aggregate counts, number of active calendar days,
and a conservative repeated-topic indicator. No quotes, source messages
or personal conclusions are printed.

`/topic-clear` requires manually typing `HAPUS TOPIK` before deleting
all counts. It can be used even after tracking has been disabled. It
does not delete Legacy Facts, Memory Library, Character Memory, or
conversation logs. Turning off tracking stops future aggregation but
does not automatically delete the old DB.

## Example

```text
Day 1: "Aku lagi mengerjakan proyek Python."
Day 2: "Proyek ini masih ada bug."
Day 2: "Boleh bantu lanjutkan proyekku?"
/topic-stats
Proyek: 3 pembahasan, 2 hari aktif (berulang lintas hari)
Pemrograman: 2 pembahasan, 2 hari aktif (belum berulang lintas hari)
```

Here "Proyek" is a neutral repeated topic. Satou **must not** infer that
the user loves projects, is busy, or works on a university assignment.
Questions and perceptions require a subsequent, separate milestone.

## Windows validation

Close the desktop before changing branch. Run each command separately:

```powershell
git fetch origin
git switch --track origin/feature/s13-d2d1-topic-engagement-tracker

python -m unittest discover -s tests -p "test_topic_engagement_s13_d2d1.py" -v
python -m unittest discover -s tests -q

dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke
```

Previous branch D2C3B2 expected 1,524 tests (2 skipped) on Windows,
but do **not** assume it was verified from this document. D2D1 adds
**21 new Python tests**, so **1,545 tests (2 skipped)** is a predicted
full count only. Use the actual Windows output as the source of truth.

Manual smoke:
1. Enable Topic Awareness and restart.
2. Use ordinary local text or voice turns containing Proyek, Python,
   kuliah, kerja/magang, or games.
3. `/topic-stats` shows only counts. No `likes`/busy conclusion is made.
4. Say `Aku sedang mengerjakan proyek, tapi jangan diingat.` and
   confirm the counts do not increase.
5. Disable Topic Awareness + restart: new messages no longer count.
6. Confirm `/topic-clear` still deletes the old aggregate counts
   when disabled after typing the exact confirmation word.
7. Do not alter the real Memory Library or Legacy Facts for testing.

## Roadmap

**D2D1** Topic Engagement Tracking — current.  
**D2D2** Perception hypotheses with evidence, uncertainty,
expiry, clear/correct controls, **not** merged into confirmed memory.  
**D2D3** Low-pressure contextual initiative and natural LLM-generated
questions governed by a separate rate limiter and user preferences.  
**D2D4** Optional natural-dialogue and avatar expression adaptation,
without claiming internal feelings or asserting uncertain perceptions.  
**D2D5** Perception review UI and end-to-end evaluation.

Do not remove D2D1's opt-in and privacy boundaries when implementing
future stages.
