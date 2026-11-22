# S13-D2D3C — Initiative Readiness and Dry-Run Diagnostics

**Branch:** `feature/s13-d2d3c-initiative-diagnostics`  
**Base:** `feature/s13-d2d3b-natural-initiative`  
**State:** committed; Windows regression for this new branch **pending**.

## Confirmed D2D3B baseline from user's Windows log

- **33/33** focused D2D3B tests passed.
- **1,659 Python regression tests OK, 2 skipped, 0 failed**.
- `dotnet build apps/satou-desktop/Satou.Desktop.csproj` succeeded.
- **412 desktop smoke checks PASS** (including initiative settings OFF,
  Gentle/Balanced, invalid values, and preserving unrelated credentials).
- Satou voice/avatar started successfully with Ollama preload, Whisper
  and Supertonic TTS; the user exited without a live initiative conversation.
- `/initiative-status` showed **GENTLE, 0/1 hints, 0 completed turns**,
  and the confusing line `Siap ditawarkan: ya`. This described
  **cadence quota only**, *not* the required prior topic discussion.
- The requests/urllib3/chardet warning was not fatal to those tests.

Thus D2D3B is unit/build validated but **real Qwen initiative
naturalness is not yet evaluated**.

## D2D3C changes

D2D3C fixes this misleading diagnostic without changing any
personal-memory permission or runtime policy.

`/initiative-status` now separates:

1. **Mode** (OFF/GENTLE/BALANCED) and the day's hint opportunity quota.
2. **Kuota tersedia** (whether this is under the per-day and turn-gap
   limit), which does *not* imply a conversation hint can happen.
3. **Historically recurring categories** based only on an existing
   opt-in `topic_engagement.db` with at least 3 completed
   topic mentions on 2 separate days.
4. **Categories still eligible** after currently enabled, explicitly
   dismissed Perception Ledger impressions are respected.
5. **Ready for the next relevant statement** only if the mode,
   quota and category-history gates are all satisfied. Individual
   messages are still independently checked for help/question, privacy,
   user veto, negation, current-topic match, etc.

`/initiative-check KALIMAT` is a new **dry-run preview**. It accepts
one short (1–280 character) sample utterance and returns **only a
bounded reason code translated to Indonesian**, optionally an approved
category name. It does not:

- call Qwen, Gemini, a cloud service, STT or any tool;
- add an observation to Topic Engagement or Perception Ledger;
- charge a hint opportunity, append conversation history, or add
  anything to Memory Library;
- echo the example utterance in its response or store it in a
  Satou database.

Note: your **terminal or shell itself still shows what you typed**;
avoid pasting passwords, secrets or private information into preview.
Reading an existing Topic/Perception database can prune expired rows
under that database's existing retention policy, but never creates
a new tracked observation.

### Example interpretation

With Gentle enabled, existing quota available, and **no topically
recurring evidence yet**, the new status should say:

```text
Kuota tersedia: ya
Kategori berulang dan tidak ditolak: belum ada
Siap untuk kalimat relevan berikutnya: tidak
```

Running `/initiative-check Aku sedang mengerjakan proyek Python.`
without the required history says that recurring multi-day context is
not yet available. It is **not an error** and does not fabricate data.

A command on an explicitly rejected project impression reports
`Topik terkait terhalang persepsi yang pernah ditolak` only if that
same topic had already met the repeated-history threshold. An unrelated
recurring topic does not result in a misleading "rejected" reason.

If a category has genuinely been discussed across days,
`/initiative-check` may report eligibility, but this **does not
guarantee Qwen will ask**. Gentle still offers at most one LLM
hint/day with the existing cooldown. The next normal, completed
**local** response can use a hint, or simply respond without a question.

No changes are made to the UI, the voice pipeline, the structured
perception schema, or stored user facts.

## Windows verification

Stop the Satou process and run:

```powershell
git fetch origin
git switch --track origin/feature/s13-d2d3c-initiative-diagnostics

python -m unittest discover -s tests -p "test_initiative_diagnostics_s13_d2d3c.py" -v
python -m unittest discover -s tests -p "test_natural_initiative_s13_d2d3b.py" -v
python -m unittest discover -s tests -p "test_conversational_game_s13_d2c3.py" -v
python -m unittest discover -s tests -p "test_natural_auto_memory_s13_d2c3b.py" -v
python -m unittest discover -s tests -p "test_contextual_game_references_s13_d2c3b2.py" -v
python -m unittest discover -s tests -p "test_live_followup_grounding_s13_d2c3b1.py" -v
python -m unittest discover -s tests -p "test_topic_engagement_s13_d2d1.py" -v
python -m unittest discover -s tests -q
```

**29 D2D3C focused tests** (27 initial + 2 privacy regression tests),
so **1,688 total tests / 2 skipped** is the predicted post-fix
full-suite count, **not a verified Windows result**.

### Patch after user's first D2D3C Windows run

The user's first run on D2D3C passed all **27/27 initial focused tests**,
but the full **1,686-test suite failed: 44 failures + 2 errors**. This
is a configuration interaction, not a demonstrated LLM malfunction:

1. The user's genuine `.env` had `SATOU_INITIATIVE_MODE=gentle`.
   Older game-dialogue tests instantiated Settings without specifying
   `initiative_mode`, accidentally inheriting the active user config.
   Gentle deliberately bypasses old deterministic "Ngomong-ngomong"
   follow-ups; legacy tests expected those responses. Four legacy
   game regression fixtures now explicitly set `initiative_mode="off"`,
   as do the old D2D1 topic privacy regression fixtures. The production
   `.env` is **never edited or reset**.
2. The initiative hint-read path previously initialized
   `initiative_cadence.db` and `topic_engagement.db` before Qwen
   responded, even with no prior evidence. A failed provider or
   canceled streaming response then left these **empty created files**,
   violating the topic-tracker privacy tests. `_initiative_opportunity`
   now checks prompt safety, existing quota, and whether a prior
   topic database exists before it considers an optional hint, without
   creating any databases. Only a successfully completed eligible
   local turn creates/updates the cadence and topic counts.
3. Two new tests explicitly reproduce provider failure and interrupted
   voice with Gentle active and no existing topic/perception/quota DB.

**These corrective commits still require a new Windows run.** Keep
Gentle enabled to confirm that tests are robust to user settings.

Only Python source/test files were changed. The previous .NET build
and 412 desktop checks already passed on D2D3B; rerunning them is
optional for extra confidence, not necessary to validate new
.NET changes (there are none).

## Manual test (no artificial memory required)

```powershell
python main.py --character satou
```

```text
/initiative-status
/initiative-check Aku sedang mengerjakan proyek Python.
/initiative-check Aku lagi main Arknights.
/initiative-check Tolong bantu aku memperbaiki bug Python.
/initiative-check Aku tidak sibuk lagi.
/initiative-status
```

**Expected on a fresh topic ledger:** quota may be available, but
no category qualifies yet and previews do not create any topic count,
consume daily opportunities or invoke Qwen. The two last samples must
be excluded even if the corresponding topics are historically recurring,
because they are a help request and a correction.

After genuine repeated conversations across 2 days, relevant
statements can become eligible naturally; no need to seed personal
databases or fabricate user conversation. Compare `/initiative-status`
with the actual response quality then.

## Next research/development question

D2D3D should use **real local Qwen replies**, not mocked unit outputs,
to judge whether follow-ups sound spontaneous, overuse the same opener,
ask multiple questions, misinterpret temporary perceptions, or interrupt
technical support. The D2D3C diagnostic is deliberately read-only,
so observing a question does not accidentally change the underlying
memory review state.
