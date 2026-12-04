# S13-D2D2A — Perception Ledger Foundation

Branch: `feature/s13-d2d2a-perception-ledger`  
Base: `feature/s13-d2d1-topic-engagement-tracker`  
Status: **committed; requires Windows tests, .NET build/smoke and manual verification**.

The prior D2D1 branch has **1,558 Python tests OK (2 skipped)**,
plus a successful in-terminal privacy test and topic counts that stayed
unchanged on `jangan diingat`. D2D2A is a **new** isolated, optional
capability, not an auto-enabled feature. It adds **30 focused tests**:
**1,588 total (2 skipped) is the expected count**, not a verified
Windows regression result.

## What exists

The user asked for an AI companion that can form weak, changing
impressions like "may be busy", "perhaps working on a project",
"maybe working on a university project", while **not confusing
hypotheses with confirmed facts**, asking too often or rigidly
following a prescribed impression.

This milestone builds the *storage and correction base only*:

1. **Only explicit local user statements** can create one of five finite
   perception IDs, after an ordinary completed turn:
   - `busy_recently`: "Mungkin sedang cukup sibuk"
   - `project_in_progress`: "Mungkin sedang mengerjakan proyek"
   - `academic_project`: "Mungkin mengerjakan proyek terkait kuliah"
   - `coursework_in_progress`: "Mungkin mengerjakan tugas kuliah"
   - `busy_with_project`: "Mungkin sedang sibuk mengerjakan proyek"
2. The stored evidence consists of **predefined signal codes**, short
   calendar dates, mention and active-day counts, expiry and status.
   There are **no original user quotes, project names, personal details,
   assistant text, raw dialogue, embeddings or character IDs** inside
   `data/perception_ledger.db`. Satou/Capri share these bounded signals.
3. **Independent opt-in**: tracking requires both
   `SATOU_TOPIC_TRACKING_ENABLED=true` and
   `SATOU_PERCEPTION_ENABLED=true`. Both default OFF.
   Categories selected under Topic Awareness limit which project/study
   signals may form. General explicit "aku sibuk" is a separate neutral
   provisional signal; it is never linked to a specific project unless
   the relationship is explicit within the same user message.
4. **Conservative refusal**: questions, hearsay, hypothetical phrases,
   uncertain and negated claims, text with private/sensitive patterns,
   opt-outs ("jangan diingat"/"jangan pantau"), explicit model routing,
   cloud/tool/vision data, canceled voice streams and failed responses
   do not add new perceptions.
5. **Temporary and user-editable**: 1, 3 or 7-day expiry. Repeated
   direct evidence across more than one day may move a heuristic
   confidence label from "rendah" to "sedang"; this is **not a
   calibrated statistical probability**, not truth and not a diagnosis.
   A user correction such as "Aku tidak sibuk lagi" can dismiss the
   corresponding hypothesis. Dismissed items have a short suppression
   tombstone so a repeated recent message cannot instantly restore
   them. A user may explicitly dismiss or erase them.
6. **Separation maintained**: confirmed Memory Library, user facts,
   legacy memories, Memory Review, character history and
   `topic_engagement.db` are NOT migrated or modified by the ledger.
   New perceptions are not sent to Qwen, not automatically promoted
   to confirmed facts, and do not change Satou/Capri expressions,
   dialogue style, emotion interpretation or initiative.
   Do not claim Perception Engine itself is the user's true mental
   state. These are tentative hypotheses only.

## Settings

Open **Settings > Topic Awareness**. Keep Topic Tracking ON and
select "Aktifkan Perception Ledger (beta)". Choose 1, 3 or 7 days
(default 3). Save and restart Satou.

Or manually in `.env`:

```ini
SATOU_TOPIC_TRACKING_ENABLED=true
SATOU_TOPIC_CATEGORIES=projects,studies,work,coding,games
SATOU_TOPIC_RETENTION_DAYS=7

SATOU_PERCEPTION_ENABLED=true
SATOU_PERCEPTION_RETENTION_DAYS=3
```

There is no new LLM model, cloud call, background monitoring or
GPU load from the new ledger.

## Explicit terminal controls

```text
/perception-stats
/perception-dismiss project_in_progress
/perception-clear
```

`/perception-stats` shows human-readable provisional labels, bounded
evidence codes, mention/day counts and expiry. No source sentence.
`/perception-dismiss ID` suppresses a single provisional label until
it expires; it does not edit another memory. `/perception-clear`
requires typing `HAPUS PERSEPSI` before deleting all perceptions
and suppression records. Both inspection and erasure are usable
after disabling new observation. Disabled tracking cannot produce
new perceptions.

## Manual example

For a fresh ledger:

```text
Kamu: Aku sedang mengerjakan proyek Python untuk kuliah.
Kamu: /perception-stats
[Satou] ... project_in_progress: Mungkin sedang mengerjakan proyek ...
[Satou] ... academic_project: Mungkin mengerjakan proyek terkait kuliah ...

Kamu: Aku lagi sibuk mengerjakan proyek.
Kamu: /perception-stats
[Satou] ... busy_recently: Mungkin sedang cukup sibuk ...
[Satou] ... busy_with_project: Mungkin sedang sibuk mengerjakan proyek ...

Kamu: Aku tidak sibuk lagi.
Kamu: /perception-stats
# The two busy-related perceptions disappear; project progress may remain.
```

If old perceptions exist, the results will differ. Use
`/perception-clear` **only if you actually want to erase old
perceptions**, never for unrelated memories. Topic counts are not reset
by this command.

No phrase needs to be said just to update a perception. The model
does not ask about perceptions yet; future stages will make
conversation natural with LLM-backed response phrasing, but evidence
will remain independently bounded.

## Windows validation

Close Satou, then:

```powershell
git fetch origin
git switch --track origin/feature/s13-d2d2a-perception-ledger

python -m unittest discover -s tests -p "test_perception_ledger_s13_d2d2a.py" -v
python -m unittest discover -s tests -p "test_topic_engagement_s13_d2d1.py" -v
python -m unittest discover -s tests -p "test_privacy_ack_s13_d2d1.py" -v
python -m unittest discover -s tests -q

dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke
```

Report actual successful/failing counts and tracebacks from Windows;
the branch has NOT been verified by executing the suite in the
authoring environment.

To test manually:
```powershell
python main.py --character satou
```

Check `/perception-stats` before and after three direct statements.
Verify no Qwen response ever claims that a perception is an approved
fact. Test "Aku tidak sibuk lagi", explicit opt-out, disabling,
restart, dismissal and data clearing. Separate confidence, transient
hypothesis and confirmed fact carefully.

## Next milestones

D2D2B: evidence review GUI and correction interactions with precise
manual controls, and further Indonesian phrasing tests.
D2D3: limited and **optional** contextual initiative, with low-rate
LLM-generated questions but validated evidence and explicit user
preferences. D2D4: optional response and avatar expression adaptation,
never obligatory or certain. Do not make perceiving equal saving
permanent user facts.
