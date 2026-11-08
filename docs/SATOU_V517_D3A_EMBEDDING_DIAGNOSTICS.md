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

- [ ] 31/31 offline focused tests pass on user Windows
- [ ] D3/D2 compatibility and full regression pass
- [ ] Default status is OFF, no extra provider calls
- [ ] ON/status/OFF/reset works; OFF clears all counters
- [ ] Low Memory live automatic embed reports TTL=0 and success
- [ ] Interactive automatic embed reports TTL=30s if checked
- [ ] No exception text, query, source or vector retained/displayed
- [ ] Other callers remain uninstrumented
- [ ] Profile OFF unchanged; TaskFrame and cloud permissions unaffected
- [ ] PR remains Draft, no forced stop or default changes

**D3a ends at safe observability and a realistic user
smoke test. Model factuality/answer relevance require
a distinct subsequent quality milestone.**
