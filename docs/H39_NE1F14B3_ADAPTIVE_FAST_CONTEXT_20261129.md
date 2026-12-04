# H39-NE1F14B.3 — Adaptive Fast Web + Recent Context (candidate checkpoint)

Date: 2026-11-29, Asia/Jakarta.  
Base: `feature/h39-ne1f14b2-spoken-grounded-web`.  
Branch: `feature/h39-ne1f14b3-adaptive-fast-context`.  
**Status: code and offline PowerShell tests committed; owner has NOT executed them and this is NOT an avatar acceptance.**

## Owner feedback and intended behavior

Capri is a companion first. Ordinary questions (e.g., "apa itu Python?") pass through normal model chat without automatic web offers. The model is told not to invent active projects or latest facts; this instruction reduces risk but cannot guarantee factuality. Only vetted, time-sensitive public queries are web candidates. Ask First requests permission; Automatic can directly search the vetted public query, including when the user explicitly requests it (avoids double approval); Manual requires explicit user request plus consent; Off never dispatches web.

- **General knowledge:** send to existing model once, no local preflight LLM call.
- **Recent/public information:** one consent request in Ask First; never fake a current fact.
- **Web answer:** use a short, deterministic, bounded summary extracted from official-source snippets plus at most two visible official links. Do not run second local Qwen inference for a cosmetic paraphrase.
- **Follow-up:** for 5 minutes and only while there has been no unrelated typed turn, "hasilnya?", "ringkasnya?", and "sumbernya?" use the last vetted answer in RAM. No provider/LLM/memory call. Repeat of the same public query reuses this answer within 5 minutes; an explicit new web search refreshes it.
- **After No:** for 5 minutes, the same implicit request does not nag for another web permission. A new explicit search request can open a fresh consent in Ask First or Manual.
- **Session hygiene:** clear pending, last public result and decline-suppression on character switch / quit. Cancel/ESC still clears pending permission without opening a search.
- **Privacy:** no file, screen, camera, raw private user text, personal memories, SQLite knowledge writes or arbitrary model-produced search query enters a web provider or Groq. Only public fixed allowlisted queries are sent. Web context exists only in memory until expiry/new topic/switch.

## Important limits / deferred items

- Current topic allowlist remains **Python latest stable release**, **PostgreSQL releases**, and **BMKG weather for supported public cities**. This milestone does not grant arbitrary web query execution or access to private GPS.
- Today's weather remains uncertain if a Tavily snippet of BMKG lacks a dated forecast. Minimal fact-relevance checking is intentional; removing it would invent a weather forecast from stale or generic pages. Live structured BMKG retrieval is a separate future milestone.
- If a user selects the separate **Guided Speech** mode, that mode may still offer a narration choice after a long *non-web* reply. Set Chat Speech to `full` for uninterrupted normal chat, or update its policy in another isolated milestone.
- Legacy Ollama first-token latency can still be high when the main ordinary model cold-starts. B.3 removes the **additional Qwen invocation from the web answer path only**; it does not claim to accelerate all legacy LLM interactions.
- This is not deep fact validation or knowledge memory management. Evidence promotion to durable local knowledge requires distinct user permission, conflict review, provenance, expiry and source awareness in later C/D.

## Fast PowerShell offline verification (before avatar)

On the owner's Windows local clone after fetching this branch:

```powershell
git fetch origin feature/h39-ne1f14b3-adaptive-fast-context
git switch --track origin/feature/h39-ne1f14b3-adaptive-fast-context
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\h39_b3_fast_qa.ps1
```

The script runs **four focused B-family unittest groups and Python syntax checks**, with no live Tavily/Groq/Ollama/TTS/desktop processes. If it returns failure, collect the complete traceback and **do not advance to avatar testing**.

For an independent direct run:

```powershell
python -m unittest discover -s tests -p "test_h39ne1f14b3_adaptive_fast_web.py" -v
python -m unittest discover -s tests -p "test_h39ne1f14b2_web_answer.py" -v
python -m unittest discover -s tests -p "test_h39ne1f14b_capri_web_chat.py" -v
python -m unittest discover -s tests -p "test_h39ne1f14b1_public_weather_intent.py" -v
```

The old A-only pre-retrieval UI test expects the B Web Settings panel to say `BELUM aktif` and is obsolete after real B retrieval. It is deliberately excluded from fast B-family acceptance and should be updated separately rather than treating an obsolete UI assertion as a B.3 failure.

## Subsequent manual Capri/avatar acceptance

After tests pass, test Ask First with one consent and spoken answer, "hasilnya?" with **zero** new provider dispatch, "apa itu Python?" **without web offer**, explicit search in Automatic with **no second consent**, and "Tidak dulu" without a repeated same-topic offer. Verify no raw snippets/URLs are read by TTS.

The corrected chat persona can still hallucinate; evaluate with multiple turns including a fictitious active project reference. Never claim a 100% anti-hallucination guarantee.

## Checkpoint

This file is the B.3 candidate checkpoint and test plan. Owner QA, full project regression, Windows/.NET build, real provider weather freshness and persona acceptance are pending. Do not merge or label production-ready before owner tests.

## QA follow-up — 2026-11-29 (Windows owner log)

Owner ran `scripts/h39_b3_fast_qa.ps1` on B.3 and reported:

- New B.3 tests: **12/12 passed**.
- B.2 grounded web answer tests: **11/11 passed**.
- Legacy B web chat tests: **9/10 passed**, with one `TypeError` in `test_no_dispatch_on_rejection_expiry_or_changed_provider`.
- The failure was caused by the **new decline cooldown**, not by a provider dispatch: the legacy test declined an offer, immediately attempted a new same-topic offer with synthetic monotonic clock values, and then assumed that offer existed. B.3 deliberately suppresses repeated implicit offers after a decline.

**Remediation committed:** The legacy test now explicitly checks suppression and resets transient state before the independent expiry and changed-provider scenarios. A new B.3 test checks that cooldown expiration permits a new offer without dispatching any provider request. Production decline cooldown and consent policy were not relaxed.

**Reverification pending:** The updated remote branch has not been run on the owner's Windows machine after this test-only change. Re-run the same PowerShell QA script, verify a green final summary, and only then proceed to avatar acceptance.
