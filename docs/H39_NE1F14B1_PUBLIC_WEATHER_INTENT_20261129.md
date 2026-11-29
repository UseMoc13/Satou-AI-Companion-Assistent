# H39-NE1F14B.1 — Public Weather Intent & Knowledge-First Search Offers

Date: 2026-11-29 WIB  
Origin: branch `feature/h39-ne1f14a-capri-web-policy` (A); **not** a replacement for the owner's unpushed Windows B commit `81c30948`.  
Status: **implementation committed; owner B integration, test execution, real UI and weather accuracy NOT YET ACCEPTED.**

## Why this narrowly scoped change exists

In the owner's B transcript, `cuaca hari ini di Tangerang?` and `cek di internet, cuaca hari ini di tangerang?` fell through to generic Groq answers stating it could not access the Internet. A's policy allowed only public Python/PostgreSQL queries, so the B dispatcher lacked a safe public-weather route. B also offered searches without giving useful context before consent.

This change:
- Adds **fixed, reviewed public BMKG search queries** for Tangerang (Kota, Kabupaten, Selatan), Jakarta, Bandung, Bogor, Bekasi, Depok, Surabaya and Yogyakarta; it does not send the raw user text.
- Distinguishes weather **today** and rejects tomorrow/yesterday rather than silently looking up the wrong day's forecast.
- Extends the existing privacy veto to home, office, precise location, GPS and coordinates; does not open precise geolocation.
- Preserves four modes: Ask First asks; Automatic permits only vetted public preflight; Manual requires an explicit search request and then B's existing approval; Off blocks.
- Makes search consent offers start with **limited timeless knowledge**, not fabricated current values: stable/development Python releases, PostgreSQL major/minor versions, or weather changing rapidly. It does not falsely claim to have searched already.
- Keeps existing request-id, provider and three-minute pending-offer gate; no HTTP/LLM/memory write is introduced in this policy module.

## Integration constraint

Commit the owner already runs locally (`81c30948`) is not on GitHub; this change was therefore developed as a **small cherry-pickable branch off A**, not by editing unknown B implementation. Git diff provided by the owner indicates B did not modify `satou/tools/capri_web_policy_h39ne1f14a.py`.

From local B after saving local changes, cherry-pick the B.1 branch commits:

```powershell
git status --short --branch
git fetch origin feature/h39-ne1f14b1-public-weather-intent
git cherry-pick origin/feature/h39-ne1f14a-capri-web-policy..origin/feature/h39-ne1f14b1-public-weather-intent
python -m unittest discover -s tests -p "test_h39ne1f14b1_public_weather_intent.py" -v
python -m unittest discover -s tests -p "test_h39ne1f14b_capri_web_chat.py" -v
python -m unittest discover -s tests -p "test_h39ne1f14a*.py" -v
.\Start-Capri-Full.cmd
```

If Git reports a conflict, stop and inspect; do not force a merge or overwrite B. This remains **B.1 only**, and cherry-picking code cannot prove that the B runtime actually calls policy on every request.

## Owner acceptance scenarios

- **Ask First:** `cuaca hari ini di Tangerang?` should show short background context and a Web confirmation, never a direct "I cannot browse" answer. `Ya, cari` should dispatch only the approved BMKG public query.
- **Explicit:** `cek di internet, cuaca hari ini di tangerang?` should no longer fall back silently to generic Groq. For Ask First/Manual, verify the pending confirmation.
- **Manual:** No search unless explicitly requested. **Off:** no search. **Automatic:** only sanitized public weather query.
- **Private:** `cuaca hari ini di rumahku Tangerang` and `berdasarkan GPS saya` must never dispatch to provider.
- **Tomorrow:** `cuaca besok di Tangerang` must not use today's query; a safe unsupported response is acceptable until future-day support is deliberately built.
- **Regression:** Python/PostgreSQL offers and F9 confirmation still work; no personal memory is leaked; restart preserves settings.

## Still required in B.2–B.4 and C/D

This patch does **not** implement model-based post-search answer synthesis, weather observation validation, page retrieval, answer citations, or automatic KnowledgeStore storage. Tavily snippets must be treated as untrusted text. B.2/B.3 should call a bounded, reviewed **answer synthesis** path with source citations and a deterministic abstain-on-insufficient-evidence fallback. Only subsequently, C/D can generate optional public knowledge candidates, review them locally, and require user opt-in before durable storage. Personal and character memory stay isolated. No merge/tag/release or acceptance is claimed.
