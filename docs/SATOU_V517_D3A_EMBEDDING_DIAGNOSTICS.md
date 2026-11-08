# Satou v5.17-D3a — Private Embedding Request Diagnostics

**Status:** implementation in Draft branch
`feature/v5-17-d3a-embedding-diagnostics` stacked on
D3 resource profiles PR #24. **Windows results pending**.
Feature and data collection are **OFF by default**.

## Why this stage

D3 has passed on the user's Windows 11 setup:

- focused **35/35** and full **1176 tests** (1172 passed,
  four Windows symlink-permission skips, no failures/errors);
- **Interactive** `chat=120s` with Qwen3.5:2b
  warm second-turn model load **6.43s → 0.27s**;
- **Low Memory** chat TTL 30s / automatic hybrid knowledge
  embedding TTL 0, with a knowledge-topic response and **only
  Qwen3.5:2b** listed in `/residency-status` afterward;
- **14/14 saved knowledge items indexed**, and actual
  settings with knowledge/context/semantic/hybrid enabled.

The evidence was **consistent with** the embedding model
being unloaded after `keep_alive=0`. However it did not show
whether that particular automatic knowledge query actually
called `Ollama.embed` and completed. The previous run also
demonstrated a separate quality issue: the model described
saved online evidence as though it was accessed live, without
evidence of a real web request.

## New opt-in command set

| CLI command | Result |
| --- | --- |
| `/embedding-diagnostics status` | Read RAM counters only; no Ollama/DB/GPU request |
| `/embedding-diagnostics on` | Explicitly enable observation, reset old counters |
| `/embedding-diagnostics off` | Immediately disable and clear all counters |
| `/embedding-diagnostics reset` | Clear all counters, preserve ON/OFF state |
| `/embedding-diagnostics` | Read-only alias of `status` |

This is intentionally **not** an environment variable nor
a permanently enabled logging facility. Status and controls
work in the text CLI, and only for the lifetime of the
current Satou process. Exiting Satou discards the counters.

The implementation stores **only**:

- enabled ON/OFF;
- count of adapter-level provider embedding attempts;
- count of provider successes / failures / still pending;
- a fixed `keep_alive` code, either `0` or `30s`;
- a fixed outcome: `none`, `pending`,
  `success` or `failed`.

It NEVER stores or displays a user's question, model
name, local file name, URL, source title, excerpt,
embedding vector, error/exception message, API key,
audio, task identifier or conversation history.
There is no disk persistence, network telemetry or
background worker. Counters saturate safely and are
protected by a lock; generation tickets ensure that
an old in-flight result cannot reappear after OFF/reset.

The new tracker is **attached only to the D3
`KnowledgeEmbeddingLifetimeAdapter`** used in
`Assistant._knowledge_context` when a named
resource profile is active. It does not change
the model/provider's existing requests; it observes
the preexisting `Ollama.embed`/`embed_many` call
and the success/failure upon return. A successful
record confirms the provider method returned a vector
under the listed TTL. When the production provider
is the existing Ollama client, this means its local
`/api/embed` call completed. It is not raw network
packet capture, proof of retrieved evidence relevance,
or proof of GPU memory being freed.

**Deliberate exclusions:** manual `/knowledge-index`,
research workers, external Ollama clients, profile OFF,
voice preload and independent model embed users. Those
requests do not enter the tracker. A counter value of
zero can mean the query was not eligible for semantic
retrieval, not that a model failed.

## Windows acceptance: first run offline tests

In **CMD**, not PowerShell:

```bat
cd C:\Users\William\Desktop\Satou-AI-Companion-Assistent
git fetch origin
git switch --track origin/feature/v5-17-d3a-embedding-diagnostics
git pull --ff-only

python -m unittest discover -s tests -p "test_v517_d3a_embedding_diagnostics.py" -v
python -m unittest discover -s tests -p "test_v517_d3_resource_profiles.py" -v
python -m unittest discover -s tests -p "test_v517_d2_residency.py" -v
python -m unittest discover -s tests -v
```

There are **31 new D3a offline tests** in the focused file,
none of which contact Ollama or any remote service.
The last D3 full Windows suite contained 1176 tests,
so **expected full test inventory is now 1207**.
**No Windows test runs on this D3a branch have been
provided or confirmed yet.** Do not claim PASS before
reading the actual outputs.

## Short live validation — only after offline tests pass

```bat
python main.py
```

Then within Satou:

```text
/embedding-diagnostics status
/resource-profile low-memory
/embedding-diagnostics on
/embedding-diagnostics status
/knowledge-stats
!local Jelaskan satu hal tentang Hollow Knight berdasarkan pengetahuan tersimpan.
/embedding-diagnostics status
/residency-status
/embedding-diagnostics off
/embedding-diagnostics status
/resource-profile off
/exit
```

Use a **known indexed topic** to make hybrid retrieval
more likely. In the user's existing store, past tests
have mentioned Hollow Knight and **14 indexed knowledge
entries**. The command itself does not inspect or reveal
their stored source text or query history.

### Expected interpretation

**Strong direct D3a evidence for Low Memory:**

```text
[Satou] Embedding diagnostics: ON (RAM saja; knowledge otomatis).
  Provider embed attempts: 1 | sukses: 1 | gagal: 0 | berjalan: 0.
  TTL terakhir: 0 | hasil: success.
```

If the record says `TTL terakhir: 0`, `sukses: 1`,
it shows the adapter called the local embedding provider
with the Low Memory request TTL and received a response.
Only a separate status snapshot can suggest whether
the embedding model remained loaded. In particular,
do not treat `/residency-status` as an HTTP trace
or assume the numeric model-`size_vram` sum equals
NVIDIA device allocation.

If **attempts remain 0**, automatic hybrid embedding
was not observed in that session. Check existing
knowledge/context/semantic/hybrid flags and whether
the correct embedding model has indexed entries.
Do not enable external browsing to manufacture a
success. If **attempts > 0 but failures > 0**,
the provider failed; the tracker deliberately does
not reveal the raw error. Existing lexical fallback
may still answer the question; treat it separately.

A follow-up `/resource-profile interactive` with a
similarly scoped local knowledge question should
report a different TTL of `30s` if the adapter
executes again. To keep this light, one additional
short query is sufficient if needed.

**Safety and limits:** no cloud permission changes,
model downloads/stops, background monitoring,
SQLite writes, forced GPU power/clocks/fans or
long-running thermal stress. The current profile
default remains OFF; diagnostic default remains OFF,
and D3a PR stays Draft/unmerged.

## Acceptance gates

- [x] **31/31** offline focused tests PASS on user Windows (0.035s)
- [x] D3/D2 compatibility and full Windows regression PASS (1207 run; 1203 passed + 4 Windows symlink skips)
- [x] Default status OFF in real CLI; offline unit tests confirm no additional provider calls
- [x] ON/status/OFF work in live CLI and offline; reset and OFF clearing verified by offline tests (no post-OFF live status provided)
- [x] Real Low Memory automatic embedding: **1 attempt / 1 success / 0 failure; last TTL 0**
- [ ] Interactive automatic embed reports TTL=30s if checked
- [x] No user query, vector, raw exception, or source appeared in diagnostics; offline privacy tests PASS
- [x] Separate other callers remain uninstrumented in offline tests
- [x] OFF compatibility, task and cloud boundaries PASS existing regression; live profile restored OFF
- [x] PR remains Draft, no forced stop or default changes

**D3a ends at safe observability and a realistic user
smoke test. Model factuality/answer relevance require
a distinct subsequent quality milestone.**


---

## D3a live Windows acceptance — November 9, 2026

**User-provided CMD log from `feature/v5-17-d3a-embedding-diagnostics`.**
All required code was fetched and the user confirmed `git pull --ff-only`
was up to date.

### Test results

| Test run | Result | Time |
| --- | --- | --- |
| Focused `test_v517_d3a_embedding_diagnostics.py` | **31/31 PASS**, 0 failures | **0.035s** |
| Full `python -m unittest discover -s tests -v` | **1207 run, 1203 passed + 4 expected Windows symlink skips**, 0 errors/failures | **25.112s** |

The deliberately invalid argparse output during a negative thermal
test ended `ok` and is **not a new suite failure**.

### Real local knowledge query, provider-level lifetime signal

1. `/embedding-diagnostics status` reported **OFF** by default.
2. `/resource-profile low-memory` switched the runtime session.
   `/embedding-diagnostics on` enabled content-free counters and
   reset previous counts.
3. `/knowledge-stats`: **14 notes / 14 sources,
   14 fresh, 0 needing recheck; 14 embeddings indexed,
   0 pending**.
4. A short `!local` request asking about **Hollow Knight based
   on stored knowledge** returned a Qwen3.5:2b answer.
   Reported Ollama stages were **load=7.54s,
   prompt=0.43s, generate=2.83s, output=111 tokens**,
   totaling **10.80s of model stages** (NOT full voice E2E).
5. **Decisive diagnostic output:**
   ```text
   Provider embed attempts: 1 | sukses: 1 | gagal: 0 | berjalan: 0.
   TTL terakhir: 0 | hasil: success.
   ```
   This is request-level evidence in the existing automatic
   hybrid query adapter: the local embedding provider
   **returned successfully with the selected `keep_alive=0`**.
   This closes the D3a scope's primary uncertainty.
   It is not a raw HTTP packet capture and cannot establish
   retrieved evidence accuracy or whether response factual
   claims were based on that particular returned vector.
6. `/residency-status` showed **one loaded Ollama model**:
   `qwen3.5:2b`, Ollama-reported GPU
   `size_vram=1768 MiB`; embeddinggemma not resident.
   Independent NVIDIA all-process allocation was
   **2558 MiB, 61°C, 35.0W**.
   No before/after NVIDIA snapshot with identical conditions
   was provided: **do not claim a numerical amount freed
   by embedding model eviction**.
7. `/embedding-diagnostics off` confirmed counters were
   disabled and cleared; `/resource-profile off`
   restored the resource policy; `/exit` completed.
   A separate post-OFF live diagnostic status was not
   provided, but OFF/reset semantics have passing
   offline tests.

### New high-priority finding: answers remain ungrounded

The model's answer was unusually verbose for `secara singkat`
(111 output tokens) and asserted that Hollow Knight's 2017
initial release included **Nintendo Switch**, which is
**incorrect**. Independent primary/official information:
Team Cherry's January 2017 update explicitly described
**Windows** as the initial platform:
https://www.teamcherry.com.au/blog/2017-begins-with-a-switch
Nintendo lists the **Switch release as 12 June 2018**:
https://www.nintendo.com/en-gb/Games/Nintendo-Switch-download-software/Hollow-Knight-1125772.html

The model additionally described **Dustwallow Valley** and
**Blackheart City** as Hollow Knight locations without
any visible supporting local excerpt. These names appear
unsupported and should be **treated as potential fabricated
locations until source evidence is supplied**, not promoted
to knowledge truth. The genuine game setting includes
Hallownest and Dirtmouth in Nintendo's official description.
The wording `dikemilakan oleh Team Cherry` also indicates
poor Indonesian fluency. This is a **model-quality,
instruction-following and knowledge-grounding issue**,
not a resource controller failure.

**Acceptance disposition:** D3a **31/31 focused + full
1207 Windows regression PASS**, real automatic local
embedding TTL `0` **PASS**, privacy/status commands
observed, only Qwen resident after query **observed**.
Interactive `TTL=30s` is covered by mock tests but
was **not** separately observed in this live run; it
is not necessary to close Low Memory D3a scope.
PR #25 stays **Draft / unmerged**, diagnostics and
resource profile both **default OFF**. The next
substantive development stage should target
**quality and grounded responses**, distinguishing
relevance/sources/answer accuracy from retrieval
and TTL success. No additional residency or
thermal stress test is needed for D3a.
