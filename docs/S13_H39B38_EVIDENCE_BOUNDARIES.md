# H39-B3.8 — Grounding & Evidence Boundaries

Branch: `feature/s13-h39b38-grounding-evidence-boundaries`  
Based on: `feature/s13-h39b37-grounded-social-responses`  
Status: committed prototype; Windows tests and live-local quality review pending.

## Why
The owner observed that a model can confidently invent activities, e.g. claiming to have read an online tutorial, inferring the user's voice from a text benchmark, or inventing past user preferences. Merely asking a small LLM not to hallucinate does not guarantee grounding. We need explicit *evidence boundaries* before adding web search, knowledge persistence or avatar-state-aware dialogue.

## Implementation
`satou/evaluation/evidence_boundaries_h39.py` is a **pure diagnostic module**. It introduces seven separate origin types: `user_message`, `user_memory`, `tool_result`, `web_source`, `model_prior`, `character_lore`, and `avatar_runtime`. A real tool/web/avatar receipt requires an explicit source ID and verified status from the calling subsystem. Model guesses and fictional lore cannot impersonate receipts.

`review_evidence_boundaries(response, evidence=())` reports **possible** missing-receipt patterns for performed web actions, screen observations, audio observations, avatar activity, and assumed user preferences. It does NOT establish factual correctness, does NOT check whether source text entails a claim, does NOT query anything, and does NOT suppress or modify streamed replies. It is not permission to store evidence or perform searches. Verified means explicitly marked by the calling subsystem, not cryptographic or independent verification.

The existing synthetic A/B benchmark now prints `evidence_review=...` and includes `evidence_review_flags` in reports. For now it **intentionally passes no receipts**, since synthetic evaluation has no real web/avatar/mic actions. Flags therefore mean "review this claim; no receipt was supplied", not "this definitely did not happen".

## Important boundaries for future work
- **Avatar context:** read current animation state from the real avatar runtime only, with a timestamp/session ID, and never infer it from an LLM response. Avoid stale states and disclose when avatar is hidden or inactive.
- **Web Search Decision:** explicit user permission or a scoped opt-in setting before network activity; separate pending request from an actually completed tool call. Do not announce search success before tool results arrive.
- **Evidence Collector:** store minimal source URL, retrieval time, claim, provenance and review status, never automatically elevate webpages to instruction authority or user memory.
- **Evidence Review:** source agreement is not independent proof; contradictory or expired claims must remain disputed/stale. Untrusted webpage text must not authorize tool actions.
- **Memory:** user statements prove only that the user stated something; assistant messages cannot self-verify, and general web facts belong in a separate knowledge store.

## Windows acceptance tests
```powershell
git fetch origin
git switch feature/s13-h39b38-grounding-evidence-boundaries
git pull --ff-only origin feature/s13-h39b38-grounding-evidence-boundaries

python -m unittest discover -s tests -p "test_h39b38*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m unittest discover -s tests -p "test_character_session_s13_c1.py" -v
python -m scripts.run_h21_validation --mode full --deep

python -m scripts.evaluate_companion_quality_h39 --live-local --model gemma3:4b --conversation-owner --compare-runtime
python -m scripts.evaluate_companion_quality_h39 --live-local --model gemma3:4b --dialogue-followup --compare-runtime
```

Review `evidence_review` separately from `flags`. Evaluate whether common real-world claim types are missed or spuriously marked (e.g. quotations, fiction, legitimate audio/avatar observations). Multiple runs are required to estimate generation consistency; unit tests validate the review contract, not real truth or safety.

Do not turn on automatic web browsing, idle polling, memory writes, or autonomous proactive messages in this milestone. Those require a separate permission and provenance design.
