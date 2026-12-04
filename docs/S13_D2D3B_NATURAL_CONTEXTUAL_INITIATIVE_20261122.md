# S13-D2D3B — Natural Contextual Initiative (2026-11-22)

**Branch:** `feature/s13-d2d3b-natural-initiative`  
**Base:** `feature/s13-d2d3a-activity-grounding`  
**State:** implementation committed; **Windows tests and desktop build pending**.

## Verified D2D3A baseline

User-provided log: 25/25 focused Activity Grounding tests OK and
**1,626 full regression tests OK (2 skipped)**. Previous .NET build
and **405 desktop smoke checks** were successful. The real Qwen chat
also stopped spontaneously conflating unnamed Python/Laravel activities
with an older saved project name; explicit memory recall still worked.

## What D2D3B actually does

When enabled, D2D3B gives the **same local Qwen model** a small,
non-binding **natural conversation opportunity**, not a fixed response.

A category is eligible only when:
- Topic Engagement was expressly enabled, and initiative mode is
  **Gentle** or **Balanced** (default **OFF**);
- the category was mentioned **at least 3 times across at least 2
  distinct calendar days** in the selected, local, short-retention
  topic counter. No raw conversation backfill;
- the *current* user turn is an ordinary, completed/local chat prompt
  mentioning that same category, in direct first-person present speech;
- there is no sensitive/private content, explicit opt-out, technical
  help request, question, hypothetical, negation, correction, or
  contrary/tired/bored signal;
- a same-topic tentative impression has not been explicitly dismissed
  while the optional Perception Ledger is enabled;
- a persisted, shared daily/turn quota allows another opportunity.

**How Qwen uses the hint is up to Qwen.** It may respond normally,
acknowledge a topic, make a gentle offer to help, *or* ask one concise
relevant follow-up. The prompt explicitly says:
- no compulsory question or game-change script;
- a frequently discussed topic is **not proof of liking**;
- an existing tentative perception (if Perception Ledger enabled)
  must be marked as a **guess**, not a user fact;
- do not conflate unnamed current projects with any old named project;
- no fabrication or unapproved Memory Library write.

There are no extra model calls, no new cloud requests and no avatar
expression changes. D2D3A's project-context isolation still applies.

## Rate modes and durable local state

| Mode | Max optional hints / calendar day | Min completed local turns after previous hint |
| --- | ---: | ---: |
| OFF (default) | 0 | n/a |
| Gentle | 1 | 8 |
| Balanced | 2 | 5 |

These are **opportunities** offered to the LLM, **not numbers of
questions actually asked**; Qwen can choose not to ask.

A separate `data/initiative_cadence.db` stores only today's date,
number of successfully completed eligible local turns, hint
opportunity count, last turn number and last **allowlisted topic
category**. No utterances, transcripts, project titles, preferences,
perceptions, character identities, or model responses are stored
there. It persists across restart and is shared by Satou/Capri to
avoid both characters immediately asking again.

**No cadence write on failed or canceled stream, aborted voice turn,
explicit !cloud/!fast/!local, web/tool output, or a no-save veto.**
Existing topic/perception data remain independent. Disabling initiative
stops offering hints but does not erase its old quota counters.

## Compatibility with existing game follow-up behavior

The older D2C3B **deterministic game-change question** is automatically
suppressed when an initiative mode is active, to avoid stacking a
mandatory template with an optional natural question. Existing
clarification sessions are still controlled by the old safety rules.
With mode **OFF**, the old opt-in Auto-Memory game behavior is unchanged;
switching modes does not silently enable or disable Memory Library
write permissions.

## Settings and commands

Open **Settings → Topic Awareness → Natural Contextual Initiative**,
choose OFF, Gentle or Balanced, save, **restart Satou**.

Perception Ledger is optional. To include tentative hypothesis labels,
activate it separately. To run on topic frequency only, keep it OFF.

Equivalent `.env`:

```ini
SATOU_TOPIC_TRACKING_ENABLED=true
SATOU_TOPIC_CATEGORIES=projects,studies,work,coding,games
SATOU_TOPIC_RETENTION_DAYS=7
SATOU_PERCEPTION_ENABLED=true
SATOU_PERCEPTION_RETENTION_DAYS=3
SATOU_INITIATIVE_MODE=gentle
```

`SATOU_PERCEPTION_ENABLED=false` is also supported with the same
neutral topic-frequency behavior (no hypotheses fed to Qwen).

CLI controls:

```text
/initiative-status
/initiative-reset
```

`/initiative-status` reports current mode, completed eligible local
turn count, opportunities charged today, and whether the cadence
currently permits an offer. It **does not guarantee a question**.
`/initiative-reset` requires typing `RESET INISIATIF` to remove
only the initiative cadence. It does not edit Topic Engagement,
Perception Ledger, Character Memory, or Memory Library.

## Windows test commands

Close Satou first:

```powershell
git fetch origin
git switch --track origin/feature/s13-d2d3b-natural-initiative

python -m unittest discover -s tests -p "test_natural_initiative_s13_d2d3b.py" -v
python -m unittest discover -s tests -p "test_activity_grounding_s13_d2d3a.py" -v
python -m unittest discover -s tests -q

dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke
```

D2D3B adds **33 focused tests**. If all existing tests remain,
the predicted regression count is **1,659 tests (2 skipped)**;
this is a target, **not a verified Windows result**. The desktop
smoke suite gains new settings checks; do not assume its total count
until run locally.

## Practical manual evaluation

1. Leave mode OFF first, verify `/initiative-status` displays OFF.
   A normal conversation should not gain any D2D3B hints.
2. Enable Gentle and restart. The policy requires **3 prior relevant
   turns on 2 days**. If historical Topic Engagement data do not meet
   this condition, the assistant should NOT initiate a question.
   Do not falsify real user memories or modify the database to force
   a live demo. The isolated unit tests simulate days safely.
3. After genuine multi-day activity, mention the **same** category
   in a natural statement. Qwen may ask *or not ask*.
4. If profiling is enabled and current activity is unnamed,
   `[Profile] Current activity grounding: old memory/dialogue withheld`
   should still appear. A past project title must not be invented.
5. Check `/initiative-status`; one offered hint uses a Gentle daily
   opportunity **even if Qwen chose not to ask**, to avoid repetition.
6. Try "Tolong bantu debug Laravel", "Aku tidak sibuk lagi",
   "Aku bosan main game", and "jangan diingat". No optional
   initiative should be added.
7. Keep enabling/disabling Perception Ledger independent. A dismissed
   active project perception suppresses a project nudge while
   Perception Ledger is enabled. No perception is ever converted
   to an approved fact.
8. Confirm text, voice streaming, and character switching preserve
   cooldown state. Voice interrupted halfway must not charge a hint.
9. If you used the old game Auto-Memory, confirm its template
   triggers only when initiative mode is OFF.

## Limitations and later stages

This is not a sentiment detector, not an LLM evaluation of whether the
user is busy, and not a guarantee Qwen will ask exactly one question.
With an opt-in hint, Qwen retains generative discretion, and its
answers should be evaluated on actual Windows conversation logs.

Next: **D2D3C evaluation and tuning** for whether the questions are
natural (not repetitive), whether Qwen handles user corrections,
and whether topic preference questions are helpful. Expression changes
and stronger social-state inference remain separate future opt-ins.
