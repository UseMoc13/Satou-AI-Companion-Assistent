# H39-NE1F14B.4 — Direct Explanations, Natural Conclusions and Explicit Web Search

Checkpoint date: 2026-11-29 (WIB)  
Base: `feature/h39-ne1f14b3-adaptive-fast-context` — owner's prior B.3 offline QA: **42/42 PASS**, and avatar acceptance produced new feedback.  
Branch: `feature/h39-ne1f14b4-direct-answers-web`  
**Status: Candidate. Code committed; B.4 offline QA and new avatar acceptance have NOT been confirmed.**

## Reproduced owner issues

1. Ordinary "Apa itu Python?" went into Guided Speech even though the owner requested an explanation. Capri asked them to choose "kesimpulan/lengkap/cuplikannya" on a non-long answer.
2. "kesimpulannya" produced an awkward sentence: "Aku belum menulis kesimpulan khusus ... poin pembukanya" followed by another invitation, instead of a concise conclusion.
3. The explicit "cari di internet versi python terbaru" prompted a redundant "boleh aku cek?" under Ask First.
4. Natural "apa versi python sekarang?" was not identified as current release information; ordinary Groq could make a stale claim.
5. Right after Capri confirmed a public version based on Python.org, "coba jelaskan lebih detail tentang Python 3.15.2" went to generic Groq and claimed that version never existed.
6. "hasilnya?" duplicated links, and "tidak dulu" after web response fell to ungrounded generic LLM.

## Implemented behavior

- **Guided only for genuinely long answers:** threshold is now 1,000 visible characters; whenever the user already requests an explanation explicitly ("apa itu"/"jelaskan"/"bagaimana cara", etc.), bypass Guided regardless of length. Normal model answer is displayed and spoken directly. This change applies to the optional guided setting only.
- **Immediate conclusion:** guided conclusion and preview now return only an extractive concise answer, without repetitive meta-disclaimers or an additional mandatory follow-up question. An immediate "kesimpulannya" after a non-guided model reply is answered from a five-minute RAM-only copy of that reply, with no new model or web call. Last-answer RAM state is cleared on unrelated turns and character switch/quit.
- **Explicit web means one direct search:** for typed messages, `cari/cek di internet` targeting a vetted public query runs immediately in Ask First, Manual or Automatic. A human F8-confirmed explicit F9 transcript also runs a vetted public query, but unconfirmed audio does not. Off stays OFF. An implicit real-time question still offers one consent request in Ask First; Manual never implicitly searches.
- **Private and unsupported searches fail closed:** public query remains a fixed source-controlled template, and text with private device, files, accounts or location cannot be passed to providers. Explicit requests that cannot be fulfilled return a truthful, short refusal rather than a fabricated search result.
- **Natural current-version routing:** "apa versi Python sekarang?" triggers the latest-version policy rather than relying on possibly stale LLM weights.
- **Version follow-up:** within the recent 5-minute context, asking about an exact version corroborated by the preceding public index result returns a modest explanation of the version numbering, with links in chat and no LLM denial of that result. It deliberately does **not** invent new features or changelog details absent from the indexed evidence.
- **After-web follow-ups:** "hasilnya?" returns one concise sentence without re-listing sources. "Tidak dulu" after completed search receives a natural local acknowledgement, not a model confusion error.

## Boundaries maintained

- Fixed allowlist still covers public Python/PostgreSQL release questions and public city weather via BMKG. This is **not** general arbitrary browsing, and a typed/voice command cannot override the privacy veto or Off.
- One explicit user request authorizes only that particular public fixed query; no repeat retries or hidden extra calls. F8 only confirms the transcript; source/controller restrictions still apply.
- No web result is automatically saved to personal memory, KnowledgeStore, EvidenceReviewStore or Groq history. A short public-result context and last model answer exist in RAM only.
- Current weather still may be **insufficient** if official BMKG indexed snippets lack an explicit dated condition. Future structured-source retrieval is a separate milestone.
- Guided answer summaries are extractive, not a new inferential "fact verification". They cannot fix mistakes that already existed in the previous model reply, but do not invent fresh facts.

## PowerShell-first QA (no avatar)

```powershell
git fetch origin feature/h39-ne1f14b4-direct-answers-web
git switch --track origin/feature/h39-ne1f14b4-direct-answers-web
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\h39_b4_fast_qa.ps1
```

The script runs five focused test groups (new B.4 plus B.3/B.2/B/B.1) and Python syntax checks. **Do not claim pass before owner executes.** On FAIL, request traceback and update code before avatar.

## Owner avatar QA after green PowerShell

1. "Apa itu Python?" → Capri gives the explanation and speaks it directly. No Guided menu, no "opsi 1/2/3" for normal answers.
2. "Apa itu PostgreSQL?" → same.
3. "Apa versi Python sekarang?" → in Ask First Capri asks once. An explicit "cari di internet versi Python terbaru" directly searches without consent round trip.
4. After a successful public Python version search: "coba jelaskan lebih detail tentang Python [version]" → Capri keeps the verified version in context and does not contradict it. It explains what the version numbering indicates and is transparent when changelog evidence is unavailable.
5. "Hasilnya?" → concise conclusion once, no duplicated links. "Tidak dulu" after search → brief acknowledgement.
6. For genuinely long **non-explanation** replies in Guided mode, choices remain available. "kesimpulannya" delivers a summary directly, without "poin pembukanya" or mandatory follow-up.
7. F9 explicit public web request must be F8 transcript-confirmed before one provider dispatch; private or unsupported requests cannot dispatch. ESC continues to cancel.
8. Confirm TTS speaks only natural text, no URLs or provider diagnostics.

Next after B.4 owner acceptance: structured BMKG data acquisition and factual follow-up verification, then memory provenance/review C/D. No merge/tag/release.

## B.4 owner PowerShell feedback — Guided long-paragraph regression

The owner fetched B.4 and ran `scripts/h39_b4_fast_qa.ps1` on Windows. **13 of 14 B.4 tests passed**, while `test_guided_still_available_for_truly_long_other_answers` failed before later B-family groups were reached. The test supplied a 2,700+ character answer as **one line**; `_spoken_preview` deliberately skips lines longer than 700 characters to avoid reading raw unbounded content. Thus `start_guided_speech` saw an empty preview and declined to offer choices, even though the text was long and the user had not requested direct explanation.

**Patch:** add a bounded safe fallback `_guided_preview` in Guided Speech only. If the shared preview helper returns empty for a single long natural paragraph, it may extract a maximum-600-character word-bounded prefix and pass that through the unchanged 320-character speech preview sanitizer. URLs, backticks/code, SQL-like blobs, and machine-formatted lines are still excluded. Keep direct explanation bypass intact.

**Additional offline QA:** a new regression test checks a long one-line paragraph and the 320-character limit, plus URL/code rejections. The new test count is 15 in B.4, or **57 focused tests** across the existing five B-family groups.

**Re-test required:** code and regression committed on the B.4 feature branch; the owner's PowerShell run after the patch is still pending. Use the same script, and do not proceed to avatar QA until the five test groups and syntax checks pass. No live Tavily/Groq/Ollama/desktop testing was performed by these code changes.
