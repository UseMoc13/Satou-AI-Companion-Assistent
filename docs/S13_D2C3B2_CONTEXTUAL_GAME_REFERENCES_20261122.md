# S13-D2C3B2 — Contextual Game References & Clarification

Branch: `feature/s13-d2c3b2-contextual-game-references`
Base: `feature/s13-d2c3b1-live-followup-grounding`
Status: **GitHub changes committed; focused and full Windows regression pending.**

The previous D2C3B1 branch was verified by the user on Windows:
**13/13 focused tests and 1,510 total Python tests, OK (2 skipped)**.
This branch adds **14** specific tests. The predicted full count is
**1,524 tests (2 skipped)**, *not yet verified on Windows*.

## Live issues reproduced

The real conversation included:

```text
Kamu: sekarang saya lagi bermain hollow knight
Satou: ... kamu pernah cerita main Hollow Knight Sekarang ...

Kamu: Sekarang aku lagi main Arknights
Satou: ... kamu pernah cerita main Hollow Knight ...

Kamu: saya bermain kedua gamenya
Satou: [ordinary Qwen reply, no clarified pair saved]
...
Kamu: sekarang saya lagi bermain hollow knight
Satou: ... kamu pernah cerita main Kedua Gamenya ...
Kamu: kedua gamenya apa yang kamu maksud ya?
Kamu: ya, aku bermain kedua game tersebut
```

A generic anaphoric phrase (“kedua gamenya”) was incorrectly parsed as a
proper game title when scanning earlier user messages. A trailing time
adverb (“sekarang”) could also contaminate a parsed game name. The
clarification parser only handled “keduanya / dua-duanya”, not
natural direct claims such as “saya bermain kedua gamenya”, and asking
which games were meant cleared the pending pair.

## Changes

1. Reject generic title fragments, including `kedua gamenya`,
   `kedua game tersebut`, `dua game`, `keduanya`,
   `dua-duanya`, and `game ini/itu/tersebut`.
   Never store them as game names or raise follow-up prompts about
   invented titles. Also remove trailing time qualifiers from real
   title fragments (e.g. `Hollow Knight sekarang`).
2. Within an **active clarification that explicitly names two
   different grounded games**, understand user statements such as
   `saya bermain kedua gamenya`,
   `ya, aku bermain kedua game tersebut`,
   `aku masih main dua-duanya`. These claims apply to the two games
   named in the active question, not guessed games.
3. In **Conversational Auto** mode, respond naturally and write one
   new local shared `Aktivitas: <current game>` note that explicitly
   names *both* games, e.g.
   `Sedang memainkan Hollow Knight dan Arknights.`.
   Keep original preference facts untouched, do not infer progress or
   completion, and retain `save_policy=automatic` provenance in the
   activity journal. Existing activity-note title conflicts still fail
   closed, never overwriting.
4. During that same clarification, `kedua gamenya apa yang kamu
   maksud ya?` gets a deterministic grounded answer naming both
   titles and **preserves pending state**. A subsequent *explicit
   user confirmation* can then be processed. Asking which games were
   meant never writes memory by itself.
5. Ordinary unrelated turns, expired state, character switches, mode
   changes, cloud/model overrides and missing grounding do not give
   generic pronouns the power to create new durable game facts.
   In particular, `saya bermain kedua gamenya` without a live named
   pair goes through ordinary chat without auto-saving.
6. All earlier safety guards still apply: opting into Auto mode,
   veto phrases like `jangan diingat`, privacy filters, atomic SQLite
   write, rollback when stream is canceled, and per-game question
   cooldown. No Gemini billing/API changes.

## Windows validation

Close Satou before switching branches, then run:

```powershell
git fetch origin
git switch --track origin/feature/s13-d2c3b2-contextual-game-references
python -m unittest discover -s tests -p "test_contextual_game_references_s13_d2c3b2.py" -v
python -m unittest discover -s tests -p "test_live_followup_grounding_s13_d2c3b1.py" -v
python -m unittest discover -s tests -q
dotnet build apps/satou-desktop/Satou.Desktop.csproj
```

After tests, with Settings > Memory Review > Conversational Auto already
saved and the Python runtime restarted, use GUI text chat first:

```text
Kamu: Sekarang aku lagi main Arknights.
Satou: (grounded question naming Hollow Knight and Arknights)
Kamu: saya bermain kedua gamenya
Satou: Ooh, jadi kamu masih main Hollow Knight dan Arknights barengan.
```

Verify one Library note `Aktivitas: Arknights` with both actual names;
never approve/rewrite other saved facts merely to set up this test.

Test a **fresh pair with a clean test database** to avoid activity title
duplicates:

```text
Kamu: Sekarang aku lagi main Arknights.
Satou: (question about Hollow Knight and Arknights)
Kamu: kedua gamenya apa yang kamu maksud ya?
Satou: Yang kumaksud Hollow Knight dan Arknights. Kamu masih main keduanya?
Kamu: ya, aku bermain kedua game tersebut
Satou: (natural acknowledgment, no per-fact consent question)
```

Also check `jangan simpan`, a question after a topic switch, and
canceling a spoken answer before it finishes. No silent new fact should
be saved in any of these cases.

**Important:** This fix does not rewrite existing user databases, old
incorrect proposals, or conversation logs. Review/clean any already
stored erroneous `Kedua Gamenya` entries manually if they exist.

## Remaining limits

This is still a small deterministic Indonesian game-conversation
interpreter, **not a general LLM semantic memory agent**. It only resolves
pronouns to names when a well-defined pending two-game question exists.
More natural local-model phrasing with structured, checked evidence is a
separate later stage; it must not give Qwen unrestricted DB access.
