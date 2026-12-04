# H39-NE1F14-A — Capri Web Search Policy & Settings Checkpoint

Date: 2026-11-29 (Asia/Jakarta)
Parent checkpoint: H39-NE1F13, **owner accepted**
Feature branch: `feature/h39-ne1f14a-capri-web-policy`
Status: **IMPLEMENTED, CI 3/3 PASS (2026-11-29), owner Windows Settings acceptance pending.** A-only: provider retrieval, real Web UI offer and memory/knowledge writes remain explicitly unconnected.

## Verified GitHub Actions

- [H39 Capri Web Policy & Memory Boundary QA](https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46246162526) — **PASS**. Jobs: Ubuntu Python 3.12, Windows Python 3.12, Windows .NET 10 + native RichEdit smoke.
- [H39 Capri Social Dialogue QA](https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46246087737) — **PASS** after aligning one source assertion.
- The test suite includes the new policy (offline), existing Web Search provider/consent, existing EvidenceReviewStore, Groq privacy, Guided/F9, speech and desktop build. Tests cannot demonstrate live HTTP or microphone UX: B is intentionally not connected.
- CI-tested executable/workflow head: `b8a2a99dcdfa263b760fcb965d48148742425687`. Later commits update documentation only.

## Scope delivered

### Native Settings

New Capri-only `Settings > Capri Web` page (no duplicate Satou/terminal web settings):

| Property | Default | Meaning |
| --- | --- | --- |
| `SATOU_CAPRI_WEB_SEARCH_MODE` | `ask_first` | Preference: `ask_first / automatic / manual / off` |
| `SATOU_CAPRI_WEB_CHOICE_BUTTONS` | `true` | Future Web confirmation buttons; separate from Guided/Suggestion choices |

- New keys are on `SafeEnvSettings` allowlist with closed-value validation and an independent Python `Settings` mapping.
- The page clearly states **no live Capri Web Search in A**. Changing the value is not HTTP authorization or remembered consent.
- Existing `SATOU_WEB_SEARCH_MODE=off` remains independent. Existing provider API secrets are not exposed, modified or uploaded.
- Settings are stored only through the pre-existing allowlisted `.env` editor, requiring restart. Local untracked files are not touched by GitHub commits.

### Pure local security policy

`satou/tools/capri_web_policy_h39ne1f14a.py` implements:
- Four-mode preflight and conservative personal-context veto (screen, file, repo, memory, credentials, device-specific prompts).
- Fixed safe public subject/query mapping for **Python** and **PostgreSQL** release/documentation questions. Neither model-generated queries nor raw private prompts are sent anywhere. Broader source topics require a later reviewed sanitizer.
- Existing `web_grounding.should_offer_web_search` cue reuse; generic stable technical explanations do not always produce a web recommendation.
- **OFF:** blocked. **Manual:** only explicit user request. **Ask First:** future consent offer. **Automatic:** future safe public-only action. Every non-off decision currently returns **staged**, not a provider call, unless a future trusted owner explicitly supplies `capability_ready=True`.
- B-ready bounded RAM-only `WebOffer` (3-minute expiration) with deterministic varied natural invitation text and exact public query/provider. The parser accepts short chat replies and *confirmed F9* only. An unconfirmed Whisper hypothesis is NEVER web approval. This parser has no network execution method, no memory CRUD and no tool authority.
- Before real B dispatch, owner must again verify exact query/provider, user approval when needed, mode, budget, privacy and cancellation. The proposal/approval object alone is not permission to execute.
- Shadow evidence integration mapping points to **existing** `KnowledgeStore` and `EvidenceReviewStore`; it does not instantiate a new DB or auto-promote facts.

### Memory and evidence compatibility

See [H39-NE1F14 integrated roadmap](H39_NE1F14_ROADMAP_WEB_EVIDENCE_MEMORY_20261129.md).

The repository already has:
- `satou_knowledge.db` for optional PUBLIC web excerpts and source timestamps.
- `ClaimStore` for manually created candidate claims.
- `EvidenceReviewStore` for evidence entail/contradiction/insufficient assessments, **not absolute truth**.
- Distinct personal memory stores and review/consent workflows; these must NEVER be fed to internet search or silently overwritten.

**A is architecture alignment only.** Actual post-search evidence review, conflict lifecycle and fact corrections require C/D, with synthetic acceptance and opt-in.

## Security and behavior invariants

1. Existing Groq chat consent, privacy and synthetic-only routing unchanged.
2. Existing Satou CLI `/web` manual search unchanged.
3. No new HTTP, provider key reads, memory writes, file access, prompt uploads, assistant tool requests or automatic search triggered by changing settings.
4. No production Web Search prompt is shown before retrieval B is integrated: Capri must NOT claim it checked the internet based on this settings preference.
5. No new Character Memory, Personal Memory, Knowledge database, independent fact verifier or hallucinated truth score.

## QA checklist

### Automated (synthetic)

- `python -m unittest discover -s tests -p "test_h39ne1f14a*.py" -v`
- Prior `test_web_search.py` and `test_evidence_review.py`.
- NE1F13 Markdown speech, F9/Guided, Groq privacy and social QA.
- Windows .NET 10 build and native RichEdit smoke (Settings form accepts the two new allowlisted keys).

### Owner Windows acceptance

1. Close Capri. Run `git fetch origin`; switch to `feature/h39-ne1f14a-capri-web-policy`; launch `.\Start-Capri-Full.cmd`.
2. Navigate **Settings > Capri Web**. Verify Ask First, Automatic, Manual, Off are selectable and saved/restored after restart, and the separate Web Choice Buttons switch toggles.
3. Verify existing **Voice > Tombol Opsi Penjelasan** and **Tombol Saran/Pilihan** remain independent; make no changes to provider/Groq credentials.
4. Ask `versi Python terbaru sekarang berapa?` and compare with previous behavior. **A is not connected to lookup**: there must be NO automatic Web Search, no false sourced citation, and no misleading web permission popup.
5. Test explicit private context requests (`cek internet versi Python di laptopku`) to ensure no automatic search; existing Groq privacy boundary remains.
6. After owner accepts A and approves B implementation, test real query approval via typed Chat, confirmed F9, cancellation, source links and network failure. Those are **NOT acceptance requirements for A**.

## Follow-on order

- B: Real owner-controlled retrieval (Tavily/SerpApi), exact query UI and natural ask-first dialogue with approval; no private data.
- C: Local memory/provenance/evidence review integration, no silent memory change.
- D: Existing KnowledgeStore source freshness and fact lifecycle (supported, disputed, insufficient, stale) under opt-in.
- E: End-to-end Windows/UI privacy+quality and checkpoint.

## Checkpoint policy

No merge/tag/release without the owner's explicit approval. Record separate CI and Windows acceptance. Preserve the old NE1F13 accepted checkpoint and all local untracked backups.
