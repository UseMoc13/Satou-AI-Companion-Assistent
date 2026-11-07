# Satou v5.4 — Manual Web Search & Research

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
