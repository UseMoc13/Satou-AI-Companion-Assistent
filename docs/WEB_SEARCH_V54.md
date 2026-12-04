# Satou v5.4 — Manual Web Search & Research

## v5.7.5 — Generic-title spin-off filtering and cache status command

Windows **v5.7.4 passed 288/288 offline tests** (11/11 new tests).
The live test showed that `game-intro` correctly avoids game-fact
hallucination, and a November 2026 Arknights banner query correctly
reports **CN-only** Joint Operation and Stronghold dates from source
snippets. The usage ledger recorded **7 attempted Tavily searches**.
The user also tried `/search-cache`, but it did not yet exist.

The original Arknights release-date results still contained two
**Arknights: Endfield** Instagram results because their displayed titles
were simply "Instagram". For an original-Arknights release or banner
question, the result filter now additionally checks the first 300
characters of generic-titled snippets for explicit "Arknights:
Endfield" subject mentions. A source explicitly titled Arknights
may mention its spin-off in passing and remains eligible, and
questions that explicitly name Endfield are not modified. This is a
narrow conservative noise filter, not a universal entity classifier.

The new **`/search-cache`** read-only command displays whether
`SATOU_WEB_CACHE` is enabled, counts live and expired SQLite
entries, and shows the configured TTL. It never prints hashed
query identifiers, original queries, URLs, snippets or API keys.
When cache is disabled, status does not create a database. The
command requires **no network request**, does not call a model, and
cannot spend Tavily/SerpApi credits. It does not clear or mutate
cached entries. The existing `/search-usage` still reports
estimated monthly provider attempts.

**8 offline regression tests** added; expected full suite:
**296 tests** (288 + 8), pending Windows verification.
Use:

```powershell
git switch develop
git pull origin develop
python -m unittest discover -s tests -v
python -m unittest discover -s tests -p "test_search_cache_status.py" -v
python main.py
```

Inside Satou: `/search-cache` and `/search-usage`.



## v5.7.4 — colloquial game introductions and reliable banner dates

Windows **v5.7.3 passed all 277 tests**, including the nine newly
added game-fact checks. A subsequent live session uncovered two
remaining gaps:

- The casual question `apa kau tau game Arknights` did not match the
  more formal `apakah kamu mengetahui game Arknights` pattern and the
  small local Qwen model invented a game genre and "14 weapon" mechanics.
- A consented Tavily research request about November 2026 Arknights
  operator banners returned useful but partly truncated wiki snippets
  for **CN**, while Qwen combined different dates, operator names and
  rarity claims, and implied those schedules applied without regard
  to the target game server.

This patch broadens the minimal game-introduction handler to recognize
`kau` (and other ordinary informal forms) in text and streaming voice.
For banner *schedule* questions, a generic **source-grounded schedule
formatter** uses only explicitly labelled dates of the form
`CN date: YYYY/MM/DD – YYYY/MM/DD` (and other named regions), validates
the calendar ranges, filters against the requested month and shows
proper source citation numbers. When structured dates are present,
it avoids Qwen-generated banner speculation. For example, the
observed wiki excerpt supports **Stronghold Headhunting (CN):
8 November–2 December 2026** and **Joint Operation #24 (CN):
15–29 November 2026**; it does **not** establish the Global server
dates or a reliable operator lineup.

If no usable dates are found in snippets, Satou explicitly says
the schedule cannot be confirmed instead of guessing. Other
non-schedule research questions keep the existing local Qwen path;
no new web requests or fallback approvals are introduced.
This is **conservative partial extraction**, not confirmation from
the original publisher or a universal date parser.

There are **11 new offline regression tests**; the expected suite size
is **288 tests** (277 + 11), pending Windows verification. Offline
extraction checks passed and use no Tavily/SerpApi quota.



## v5.7.3 — Natural-language release routing and safe game introductions

Windows v5.7.2 passed **268/268** offline tests, including **16/16**
context-specific regression tests. A live chat uncovered a distinct
gap: Qwen3.5:2b described **Arknights** as **Genshin Impact** and
invented a launch date when the user asked "kapan arknights rilis?".
The smart router had not recognized the intervening game name between
`kapan` and `rilis`.

Changes:

- Detect more natural release-time questions such as `kapan arknights
  rilis?`, `kapan game Arknights dirilis?`, and `Arknights rilis tahun
  berapa?` deterministically, before calling the local classifier.
  Existing smart mode then asks for uppercase `YA` before any Tavily
  request. Declining does **not** fall through to an unsupported
  local-model date.
- For a **bare recognition** question like `apakah kamu mengetahui
  game Arknights?`, use a short, factual-claim-free answer rather
  than asking Qwen3.5:2b to invent developer/game relations. This
  applies to normal text and voice stream paths, and avoids an
  unnecessary router LLM call. Other complex game questions still
  use the existing model or consented research pipeline.
- Add **9 offline regression tests** for release intent, denied
  searches never invoking the API or the local answer path,
  basic game recognition and voice/text parity.

These are targeted safeguards, **not a general factual verifier**.
The model can still hallucinate in arbitrary offline fact requests;
for high-confidence answers use consented `/research`.

Expected test suite size: **277** (268 + 9), pending a Windows run.
Tests mock all search traffic, so no API credits are consumed.



## v5.7.2 — Original game vs spin-off and banner date format

Windows v5.7.1: **264/264** offline tests passed. Live search also verified
that `/search-usage` counted 4 Tavily attempts and a repeated search
used the local cache without increasing API requests.

Live research still showed two errors: the original **Arknights** release
question combined the base game's 2019/2020 dates with **Arknights:
Endfield** (a different game), and a banner summary was replaced by
source excerpts even though its dates were merely formatted differently
from the source.

This patch excludes *Endfield* titled sources from original-Arknights
release and operator-banner questions, **unless Endfield is explicitly
requested**. It applies equally to cached results. It also checks
unsupported **four-digit years** and invalid citation indices, rather
than rejecting every number in a natural-language answer (e.g. dates
`2026/11/15` versus `15 November 2026`, or `#24` banner names).

The research prompt now emphasizes differentiation of base game versus
spin-off and **CN versus Global server** dates, and asks Qwen to answer
the user's question directly in Indonesian without greeting-only
responses.

**Limits:** The new check is still lexical, not proof of all factual
claims. An incorrect assertion without a conflicting year or invalid
citation may survive. This patch adds **four offline regression tests**;
expected total **268** (264 + 4). No live provider quota is required
for unit tests.



## v5.7.1 — Contextual follow-up search and DLC date guard

Windows v5.7 verified **252/252 offline tests** and live Tavily usage
reporting works. However, a real user conversation exposed that a query
asking for "operator banner November 2026" after discussing **Arknights**
was submitted to Tavily without the game title, producing only
**Genshin Impact** search results. The small Qwen model also hallucinated
facts about Arknights in offline chat and conflated dates of the main
Silksong game, soundtrack and possible DLC.

Changes in this patch:

- Resolve a missing game topic in relevant follow-up **web** questions
  from prior **user** turns only. Never trust previous assistant answers
  or search private SQLite memory for this purpose. Example: the banner
  query becomes "Apa Banner operator selanjutnya di bulan november 2026?
  Arknights". Display the expanded query and require the same explicit
  uppercase `YA` before accessing Tavily.
- Require the inherited game name in the returned title/snippet before
  sending sources to Qwen. If the search finds only unrelated Genshin
  pages, it refuses to generate a research answer, without automatically
  spending a second API credit.
- Avoid appending prior game names to questions that explicitly specify
  a different game/DLC.
- Recognize release-year questions, e.g. "Arknight rilis di tahun
  berapa?", as candidates for existing consent-gated web verification.
- When a DLC source explicitly says `Release Date: TBC`, present that
  uncertainty rather than using the date of the game or its soundtrack.
  If a year is given, only use it when explicitly attributed to that
  DLC. An unverified third-party wiki is not official confirmation.
- Strengthen the research instruction to answer in Indonesian and not
  silently convert rumors or game/soundtrack dates into DLC facts.

**Limits:** Context extraction is intentionally conservative, most
useful for questions following a message like "jelaskan game Arknights".
It does not resolve all references, renamed titles, or topics. Offline
Qwen answers without web evidence may still hallucinate. A title
appearing in a search snippet does not prove the source is accurate.

The existing 252-test baseline plus 12 offline tests gives **264
expected** tests, pending Windows verification. No API credit is needed
for these offline tests.



## Satou v5.7 — evidence screening, cache and quota-aware fallback

This update builds on the **234/234 Windows-passed tests of v5.6**.

1. **Generic search relevance.** A local lexical filter checks whether a
   title/snippet matches meaningful words in the user's question. For
   explicitly video-game questions, obvious business-name collisions (e.g.
   ICEY the video game versus an unrelated web agency) are excluded. The
   earlier title-specific disambiguation remains in place. This filter
   is heuristic; it does not determine whether all remaining sources are
   trustworthy or factually correct.
2. **Conservative output validation.** Research replies now check that
   cited `[N]` references exist and that multi-digit numerical claims are
   present in supplied source excerpts. If a mismatch is detected, the
   model's reply is replaced by attributed source snippets instead of
   inventing details. This is **not full semantic fact checking**;
   text-only unsupported statements may still escape detection.
3. **Opt-in local SQLite search cache.** Set `SATOU_WEB_CACHE=true` to
   store only source snippets, titles and URLs in `data/satou_search.db`
   for a short TTL. Cached hits do **not** send a web request or consume
   provider credit. Cache keys are query hashes; raw queries are not
   saved. Since snippets themselves can still contain personal data,
   caching is **off by default**.
4. **Approximate usage ledger.** `/search-usage` reports monthly counts
   of approved HTTP attempts for each provider, plus estimated credits.
   Failed attempts are counted conservatively and true vendor billing
   may differ. Set `SATOU_WEB_MONTHLY_LIMIT=50` for a local per-provider
   safeguard, or `0` to disable. The limit does not query Tavily or
   SerpApi's account billing balances.
5. **Optional fallback.** `SATOU_WEB_FALLBACK_PROVIDER=serpapi` permits
   offering SerpApi when the Tavily request fails or has no matching
   snippets. Satou displays the alternative provider and the exact
   search query, and requests a **second independent uppercase `YA`**.
   A declined request never contacts the fallback service. The default
   is `off` and no fallback is automatic.

Recommended settings (no secrets in source control):

```dotenv
SATOU_WEB_SEARCH_MODE=manual
SATOU_WEB_ROUTER_MODE=smart
SATOU_SEARCH_PROVIDER=tavily
TAVILY_API_KEY=YOUR_PRIVATE_KEY
SATOU_TAVILY_DEPTH=basic
SATOU_WEB_RELEVANCE_FILTER=true
SATOU_WEB_CACHE=false
SATOU_WEB_CACHE_TTL=3600
SATOU_WEB_MONTHLY_LIMIT=0
SATOU_WEB_FALLBACK_PROVIDER=off
SERPAPI_KEY=YOUR_OPTIONAL_PRIVATE_KEY
```

With cache enabled and 1-hour TTL, a repeated search can use the
previous snippets without new approval because it causes no network
access. An uncached search, including a fallback, still requests its
own approval.

There are **18 new offline tests** for relevance, evidence validation,
privacy of cache/ledger, local request caps and independent fallback
consent. The expected suite size is **252 tests** (234 + 18);
Windows execution of this new version has **not yet been verified**.



## v5.6 — Tavily Search API (opt-in provider)

Satou can now use **Tavily** in place of SerpApi, without changing
the existing consent-gated `/search`, `/research`, or Smart Web Search
Routing workflow. Tavily offers 1,000 credits per month on its free
Researcher plan (as of November 2026). **Basic** search costs 1
credit per request; **advanced** costs 2, so `basic` is the default.

```dotenv
SATOU_WEB_SEARCH_MODE=manual
SATOU_WEB_ROUTER_MODE=smart
SATOU_SEARCH_PROVIDER=tavily
TAVILY_API_KEY=YOUR_PRIVATE_KEY
SATOU_TAVILY_DEPTH=basic
SATOU_WEB_SEARCH_RESULTS=4
SATOU_WEB_SEARCH_TIMEOUT=10
```

The API key is sent using an `Authorization: Bearer` header over a
fixed HTTPS endpoint; it is **not** included in the URL, console output,
or results. Satou calls `POST https://api.tavily.com/search` with
`include_answer=false`, `include_raw_content=false`, and
`include_images=false` to request concise evidence snippets only.
Results (title, HTTPS URL, truncated content) are normalized to the
existing `SearchResult` type and passed through the existing
entity filter and grounded Qwen research prompt.

**Manual provider selection:** switch `SATOU_SEARCH_PROVIDER` between
`tavily` and `serpapi` in `.env`, then restart Satou. SerpApi,
Brave, and eligible Google Custom Search JSON API accounts remain
supported. **No automatic fallback** exists: a Tavily error or empty
result does not silently trigger SerpApi, which might spend quota.
Every search still displays its query and requires uppercase `YA`
before network access, including in smart mode. Voice cannot
automatically run text slash commands.

To validate on Windows:

```powershell
git switch develop
git pull origin develop
python -m unittest discover -s tests -v
python main.py
```

Test `/search Hollow Knight` once and answer `YA` only when you
intend to use a Tavily credit. Then test `/research Rekomendasikan
game PC mirip Hollow Knight` if you want to check Qwen integration
(another credit). Do not upload your real `.env` or API key.

The previous v5.5.2 baseline passed **222 tests** on Windows; this
change adds **12 offline Tavily tests**, so **234 tests are expected**,
pending confirmation on your Windows PC.



## v5.5.2 — source quality for release-date searches

The Windows v5.5.1 run passed **219/219 offline tests**. Live searches
confirmed the query refinement correctly targets the game **ICEY** on
Steam and separates *Hollow Knight* from *Silksong*. However, the only
original-Hollow-Knight release result was a fictional fanon wiki page
whose excerpt described the **Switch port** in 2018 rather than the
initial PC release. This was insufficient evidence for the requested
launch date.

The v5.5.2 source filter now rejects obviously fan-made/fanon sources
on game release-date queries, and drops snippets exclusively about
console ports when the question asks when the game originally released.
The original game's search query no longer inserts a hard-coded year.
If no reliable, on-topic source remains, Satou reports insufficient
evidence and does not forward it to Qwen or spend another search quota
on a hidden retry.

This filter is a *partial heuristic*, not an authenticity rating for
all sites or a complete solution to source reliability. It may reject
a source that legitimately discusses both release and port details.
For best results, check official or Steam pages.

**Expected 222 offline tests** (219 confirmed + 3 new tests), pending
Windows verification. Live SerpApi does not need to be repeated merely
to confirm the offline filtering tests.



## v5.5.1 — Search intent & entity precision

The Windows run of v5.5 passed **209/209 unit tests**. Live testing exposed
two serious **entity mismatches** rather than a broken API:

- A search for **ICEY** (PC video game) surfaced the unrelated
  **ICEY Games** Google Play developer and Roblox channels.
- A question about the original **Hollow Knight** release returned
  results about its separate sequel, *Silksong*.

A conservative new `satou/tools/web_intent.py` adapter clarifies these
two unambiguous game-title requests **before showing the exact query
for approval**. After one search, it rejects results that clearly
reference the wrong entity. If all sources are off-target, Satou
says so and **does not ask Qwen to fabricate an answer**. It does
not automatically spend additional API quota on retries.

The original user question (not the transformed search query) remains
the prompt for Qwen. Explicit *Silksong* or *DLC* searches are not
rewritten as the base game. Other topics are unchanged.

These are targeted regressions, not a general named-entity
disambiguation system or guarantee of correctness. Source snippets
remain untrusted. In smart mode, the local classifier may still
choose to answer a recommendation offline rather than offer a search.
You can explicitly use `/research` whenever freshness or verification
matters.

**Expected unit tests: 219** (209 previously passed + 10 new offline
entity-precision tests). Windows test and a small number of live
queries are still pending. To avoid wasting a limited SerpApi quota,
run offline unit tests first and optionally test each entity once.



## v5.5 Preview — Smart Web Search Routing (opt-in)

Satou now has an **optional local Qwen routing step** for ordinary typed
chat messages. It decides whether checking Google results might help.
This decision runs locally in Ollama, with no personal SQLite context,
no network tool execution, and no automatic SerpApi charge.

```dotenv
SATOU_WEB_SEARCH_MODE=manual
SATOU_SEARCH_PROVIDER=serpapi
SERPAPI_KEY=YOUR_PRIVATE_KEY
SATOU_WEB_ROUTER_MODE=smart
```

Two router modes:

- `suggest` (default): existing rule-based message telling you to
  type `/research ...` when obvious up-to-date information is needed.
- `smart` (opt-in): for each ordinary text message, Satou uses simple
  deterministic rules or an additional **local Ollama classifier** to
  decide whether to *offer* web search. If yes, Satou immediately
  shows the exact query and requests uppercase `YA`. Only after
  confirmation does the existing `/research` flow use SerpApi
  and ask Qwen to summarize the web evidence.

If you type anything other than `YA`, **no Internet search runs** and
no API quota is spent. If the local classifier fails or returns invalid
JSON, Satou treats the message as normal offline chat.
Forced `!local`, `!fast`, and `!cloud` commands skip the smart router.
Voice transcripts do not automatically use web tools.

Be aware that `smart` may require an extra local-model request per
ordinary conversation turn, even when no search is performed. It can
misclassify questions. Choose `suggest` if you prefer faster responses.
`SATOU_WEB_SEARCH_MODE=off` continues to prevent the smart router
from proposing or conducting searches.

Sample conversation:

```text
Kamu > Ada rekomendasi game PC yang mirip Hollow Knight?
[Satou] Informasi ini sebaiknya diperiksa di internet...
[Satou] Pencarian internet via serpapi untuk kueri: ...
Izinkan akses internet untuk kueri ini? ketik YA: YA
... four Google results ...
Satou [web+chat] > ...
```

**Expected after v5.5: 209 offline tests**, based on the user-verified
198 tests of v5.4.4 plus 11 new smart-router tests. Windows testing
of this change is pending.



## v5.4.3 — Windows regression fix and response cleanup

The Windows run of v5.4.2 reported **196 tests, 195 passing and 1
error**. The sole error came from the **test harness**, not application
search: a unit test invoked `satou.cli.main()` while the test runner's
`sys.argv` still contained `discover -s tests -v`. The test now patches
`sys.argv` to `["satou"]` during the call. Existing application
command-line parsing stays unchanged.

The live SerpApi search succeeded with proper permission `YA`.
The answer distinguished the game's launch date but was too verbose and
ended after an unfinished `**Kesimpulan:**` heading. A targeted output
guard now removes trailing empty headings. For a question asking about
DLC, if Qwen's answer never clearly addresses whether a DLC date is
supported, the output is replaced by concise, attributed source
excerpts that **do not equate game launch with DLC release**.
This is a narrow release-date guard, not a universal factual verifier.

Two new offline tests cover these cases. Expected next suite is
**198 tests**, not yet validated on the user's Windows machine.

```powershell
git switch develop
git pull origin develop
python -m unittest discover -s tests -v
```

The normal-mode smart suggestion continues to avoid spending SerpApi
quota until the user explicitly invokes `/research` and types `YA`.

## v5.4.2 — Research grounding reliability

A real SerpApi/Google test confirmed that search results were received
successfully, but local Qwen3.5 2B sometimes ignored fresh facts and
hallucinated the launch status of a game. In one case the provided
snippets explicitly included **September 4, 2025** for *Hollow Knight:
Silksong*, yet the model claimed there was no announced date.

The reliability update:

1. In `/research`, a stronger instruction emphasizes current date,
   numbered sources and explicit evidence over training-memory guesses.
2. Past **assistant-generated** messages are excluded from the
   research prompt, preventing earlier hallucinations from polluting
   current research. Two recent *user* messages remain for context.
3. A conservative release-date safety check detects two red flags:
   claiming no release date when snippets explicitly state one, and
   introducing a year absent from the snippets. When it fires, Satou
   **discards the unsupported answer** and displays the dated source
   excerpts and links. This is not a full fact checker.
4. Questions involving a DLC/expansion are distinguished from a
   base game's launch: the base game date is never presented as proof
   of a DLC release date.
5. With web search enabled in `manual` mode, ordinary typed
   questions that clearly need current information now **suggest the
   explicit `/research` command**. They do **not** automatically
   access the Internet or call the LLM to bluff about current results.
6. The literal `\\n` printed before the `[web+chat]` header was fixed.

These changes do NOT guarantee model factuality for all topics; date
guardrails are targeted and evidence snippets themselves may be
incorrect. Check official release pages when precision matters.

### Verification

```powershell
git switch develop
git pull origin develop
python -m unittest discover -s tests -v
python main.py
```

**Expected: 196 tests** (187 tests validated before this change + 9
new offline tests; not yet revalidated on Windows).

Try these questions in sequence:

```text
Kamu > Tanggal rilis Hollow Knight Silksong DLC terbaru
[Satou] ... gunakan: /research Tanggal rilis Hollow Knight Silksong DLC terbaru

Kamu > /research Tanggal rilis Hollow Knight Silksong DLC terbaru
Izinkan akses internet untuk kueri ini? ketik YA: YA
...
Satou [web+chat] > ... informasi dengan rujukan [1], [2] ...
```

The first question must **not** spend any SerpApi quota. The second
searches only after explicit approval. If search results support the
main game's release but not the DLC date, the answer should make
that distinction instead of asserting a made-up DLC date.



## v5.4.1 — Google results without Brave (recommended)

SerpApi can supply **Google Search organic results** to Satou. As
of November 2026, its free plan lists 250 searches per month, subject
to current plan restrictions. The normal Google Search page being free
does NOT grant programmatic API access or unlimited free queries.

For new Satou installations, configure:

```dotenv
SATOU_WEB_SEARCH_MODE=manual
SATOU_SEARCH_PROVIDER=serpapi
SERPAPI_KEY=YOUR_SERPAPI_SECRET
SATOU_WEB_SEARCH_RESULTS=4
SATOU_WEB_SEARCH_TIMEOUT=10
```

**Do not paste either provider key into GitHub, an issue, a chat,
source files or a public screenshot.** Keep `.env` local.

Use `/search Hollow Knight` or
`/research Rekomendasi game PC mirip Hollow Knight`, and type `YA`
to approve the exact outbound query. It goes to **SerpApi**, which
retrieves results of the **Google** search engine. It is not a
connection to your personal Google Chrome/browser session.

### Existing Google Custom Search JSON API accounts only

Google officially closed Custom Search JSON API to **new** customers in
2026. Existing customers must migrate before **January 1, 2027**.
That integration needs BOTH an API key and a Programmable Search
Engine ID (`cx`); a Google Cloud API key alone is insufficient.
The historical free allowance of 100 queries/day applies only to
eligible existing API customers and is not a new-user free offer.

For a legacy account that actually has this API entitlement:

```dotenv
SATOU_WEB_SEARCH_MODE=manual
SATOU_SEARCH_PROVIDER=google_legacy
GOOGLE_SEARCH_API_KEY=YOUR_EXISTING_GOOGLE_API_KEY
GOOGLE_SEARCH_CX=YOUR_SEARCH_ENGINE_ID
```

If Google's API responds HTTP 403, check API access and eligibility;
there is no guarantee a newly created API key works. For new accounts
use `serpapi` instead.

Official docs:
- https://developers.google.com/custom-search/v1/overview
- https://serpapi.com/search-api
- https://serpapi.com/pricing

### Migration from Brave

Replace Brave-specific `.env` entries with the SerpApi example above.
Brave is still in source as a legacy compatibility adapter so previously
validated tests do not break, but the normal configuration no longer
selects it. No automatic network search is enabled.

Version 5.4.1 adds **9 new offline tests**, giving **187 expected**
(178 previously validated plus 9). Real API key calls require the
local user's consent and consume their configured service quota.


**Status:** Implemented on `develop`, pending Windows validation.
Previously validated baseline: **166/166 unit tests** for v5.3.

## What this adds

Satou may search the Internet **only after an explicit text command and
a separate uppercase `YA` confirmation**:

- `/search QUERY`: send a limited query to Brave Search and display
  titles, short snippets and HTTPS source URLs. Does not invoke Qwen.
- `/research QUESTION`: run the same consented search and ask local
  Qwen3.5 to analyze the **returned snippets** with relevant SQLite
  facts and recent conversation. Shows source URLs separately.

No autonomous browsing, arbitrary URL fetching, downloading, executing
remote content, tool approval from voice, or model-generated SQL.

### Setup (Windows)

Brave Search requires its own API key and an active plan/quota. Get one
from the official Brave Search API portal:
https://api-dashboard.search.brave.com/

Put it only in your local `.env` (not GitHub):

```dotenv
SATOU_WEB_SEARCH_MODE=manual
BRAVE_SEARCH_API_KEY=YOUR_PRIVATE_KEY
SATOU_WEB_SEARCH_RESULTS=4
SATOU_WEB_SEARCH_TIMEOUT=10
```

`SATOU_WEB_SEARCH_MODE=off` is the default; no network calls happen.
The `auto` mode is **not implemented** in v5.4 and cannot trigger
an automatic search. Even `manual` requires typing `YA` for **each**
query. No key, no network request.

### Use

```powershell
git switch develop
git pull origin develop
python -m unittest discover -s tests -v
python main.py
```

```text
Kamu > /search Hollow Knight PC game news
[Satou] Pencarian internet akan mengirim kueri ini ke Brave Search: ...
Izinkan akses internet untuk kueri ini? ketik YA: YA
  [1] Title ...
      https://...

Kamu > /research rekomendasi game PC mirip Hollow Knight
Izinkan akses internet untuk kueri ini? ketik YA: YA
Satou [web+chat] > Jawaban Qwen ...
```

**Never share the API key or commit .env.** A query is sent to
Brave's service, so do not include private credentials, file contents,
or personal data in queries. Memory facts are not sent to Brave
automatically. In `/research`, relevant local memory facts can be
included in the prompt given to the **local** Qwen model.

The web search tool uses a **fixed HTTPS Brave endpoint**, returns a
maximum of five results, caps snippet lengths and the downloaded JSON
size, and does **not** open result webpages. This keeps its attack
surface small but also limits the amount of evidence available.

### Source reliability

Search snippets are untrusted, may be inaccurate or outdated, and may
contain malicious instructions. They are labeled as untrusted evidence
in the prompt. Qwen should cite numbered sources and say if evidence is
insufficient; because it is a language model, this is not guaranteed.
Use the separately printed URLs to verify important claims.

Internet results are **not automatically saved as personal facts** and
are not written into the SQLite memory table. The chat history stores
the original question and response only.

### Testing

v5.4 adds 12 offline tests for query validation, fixed endpoint,
key/HTTP safety, blocked access without approval, source labels, and
research grounding. Baseline 166 + 12 = **178 tests expected**.

An additional live check requires configuring a real API key and
running `/search` manually. Unit tests mock the search endpoint and
do not consume API quota. The feature remains opt-in.

### Next phases

Later versions may add:
- improved fact checking and source ranking before Qwen answers;
- automatic search suggestions, always approved by the user;
- a tightly scoped router for uncertain/current questions;
- optional page fetching with strong URL/SSRF protection;
- response quality metrics and safeguards for fabricated citations.

Voice remains chat-only for tools; this version changes no voice
permissions or existing F8/F9/ESC workflow.
