# H39-NE1F14B.2 — Spoken, Grounded Capri Web Answers (candidate checkpoint)

Date: 2026-11-29 WIB  
Branch: `feature/h39-ne1f14b2-spoken-grounded-web`  
Base: Owner-pushed `feature/h39-ne1f14b-capri-web-retrieval`, with B.1/B.1a cherry-picked and 8/8 B.1 tests passing on the owner's Windows machine.  
**Status: CODE CHANGES PUBLISHED, NOT OWNER-ACCEPTED.** No live Windows TTS, provider run or full CI result has been asserted for B.2.

## Confirmed failures in prior user transcript

- `_process_gui_chat` returned from a web-result branch after publishing text, before `_speak_gui_answer`: no Supertonic playback.
- F8-confirmed F9 web-choice branch published the answer but did not invoke TTS either.
- `CapriWebChat._search` filtered weather against Python.org, making BMKG `official_sources=0`.
- Results were unprocessed indexed excerpt bullets; no model narration or evidence extraction, and web permission bubbles spoke/printed provider diagnostics.

## Changes in this candidate

1. **Speech on typed and confirmed-F9 web turns:** publish a full visible answer, then use existing cancellation-aware `_speak_gui_answer(..., force_full=True)`. This intentionally bypasses Guided prompt generation and chat-summary modes for web answers. No second cloud chat call is made.
2. **Two representations:** `WebReply` is string-compatible for Chat, with `.spoken` containing only the natural Capri sentence. Links and exact public provider/query remain **visible** for consent and source review but are not spoken; F9 works only on an already pending approved choice.
3. **Official-domain filter:** allow only HTTPS Python.org, PostgreSQL.org, and BMKG.go.id (including real subdomains) according to the fixed topic. Reject lookalike subdomains, credentials, query strings, fragments and unknown URL forms.
4. **Evidence-backed natural answer:** new `capri_web_answer_h39ne1f14b2.py` extracts an explicit latest-label fact from official Python/Postgres snippets, or a dated condition from official BMKG weather snippets. It refuses conflicting/insufficient evidence; old release pages that say "newest" do not decide "latest." Links are displayed as source names, raw excerpts are never rendered or narrated.
5. **Optional local model prose:** only a short atomic, verified public fact is passed to **loopback Ollama / Qwen** for a natural rephrasing. No personal context, Groq session data, files, screenshots, tool permissions, raw webpage snippets or SQLite are transmitted. Model output must preserve the grounded fact and may not add unsupported numeric claims. Model failure uses the deterministic fallback.
6. **Memory boundary unchanged:** web search does not write to personal memory, KnowledgeStore or EvidenceReviewStore. Local evidence candidate lifecycle and review belong to C/D and require separate opt-in.

## Deliberate limitations

- This is **not** arbitrary internet browsing. Search queries still come from the fixed, vetted Python/PostgreSQL/public-weather allowlist; no model-generated search strings.
- Real current weather can still be **insufficient** when Tavily finds no usable BMKG result or an index snippet lacks an explicit date and condition. Do not invent today's forecast from a generic weather page. Future live BMKG forecast data integration would need separate source-level validation.
- For version lookups, search snippets are indexed evidence, not authoritative real-time API reads. If official indexed snippets contradict each other, abstain rather than choose a version.
- Generic background explanations before an offer are still deferred; B.1a intentionally prefers a **short invitation** if reliable context is unavailable. Future optional model-based pre-answer should not fabricate exact latest numbers or silently contact Groq.
- Consent metadata remains in a short italic **visible** footer because the provider and exact public query must remain inspectable before HTTP. Capri's speech excludes that footer. Native web-choice buttons and separate collapsible technical details UI are future work.

## Offline tests to run locally (safe, no live provider)

```powershell
python -m unittest discover -s tests -p "test_h39ne1f14b2_web_answer.py" -v
python -m unittest discover -s tests -p "test_h39ne1f14b_capri_web_chat.py" -v
python -m unittest discover -s tests -p "test_h39ne1f14b1_public_weather_intent.py" -v
python -m unittest discover -s tests -p "test_h39ne1f14a*.py" -v
git diff --check
dotnet build apps/satou-desktop/Satou.Desktop.csproj
```

## Owner acceptance scenarios

1. **Ask First typed**: `Cuaca hari ini di Tangerang?` → Capri **speaks just one short permission question**. Provider/query are inspectable in Chat but not spoken. No request is sent yet.
2. `Ya, cari` → Tavily returns. If BMKG result has today's dated forecast, Capri explains it and **speaks it**; if none, she speaks a concise lack-of-evidence answer, not a list of snippets.
3. **Python**: `Versi Python terbaru sekarang apa?` → short consent; after approval an official latest-labeled index result yields a 1–2 sentence answer with visible source link, **without reading URL aloud**. Old release pages must not cause unsupported version claims.
4. **F9**: offer in typed chat; say `Ya, cari` via F9 then F8 confirm transcript. Confirmed voice triggers one web call and spoken result; unconfirmed F9 does not call provider.
5. **Manual/Automatic/Off**: retain exact query, budget, cancellation and privacy restrictions; no implicit second provider or personal memory write.
6. **TTS profile**: expect `[Profile] Supertonic ...` after web answer; if unavailable, Chat text must still remain visible and error must be logged as a warning rather than a second contradictory answer.

## Next milestones

- B.3: improve domain-specific trusted data acquisition (e.g. actual BMKG forecast source), evidence freshness, source-vs-answer contradiction audit and owner desktop QA.
- C: local read-only memory resolver / provenance validation and distinct reviewed KnowledgeStore proposals. D: curated evidence lifecycle, opt-in writes, stale/disputed invalidation. E: owner acceptance and checkpoint; no merge/tag/release.
