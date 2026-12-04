# S13-D2F1 — Qwen3.5 4B + Gemini Free-Only Hybrid (2026-11-22)

Status: **focused 22/22 hybrid and 20/20 suggestion tests passed on Windows**.
The full Windows run on the first D2F1 revision found four OLD cloud test fixtures
that were missing `gemini_free_project_confirmed=True` (1430 tests, four
errors, two skipped). Their mocked cloud calls now explicitly opt in with
that test-only flag. The runtime safeguard was NOT disabled or bypassed.
**Full Windows regression re-run after fixture repairs is still pending.**
No live Gemini billing/quota inference was tested in the mocks.

Status: **implementation committed; requires Windows test verification**.
Base: `feature/s13-d2c1-memory-suggestions`.
Branch: `feature/s13-d2f1-free-only-hybrid`.

## Goal

Use already-installed **`qwen3.5:4b-q4_K_M`** for ordinary Satou/Capri
chat, with **explicitly requested** Gemini text inference on a verified
unbilled Google AI Studio **Free Tier** project. No automatic cloud router,
unconsented uploads of user memory or automatic paid upgrade.

Google documents free input/output in the Free Tier for
`gemini-3.5-flash-lite` and several other IDs. Availability and rate
limits depend on the actual Google project, region and time. An allowlisted
model name **does not guarantee zero charges on an already paid project**.
The application cannot verify your account's billing status. Users
wanting only free use MUST ensure the specific API key belongs to a
Free Tier project **without paid billing attached**. If you cannot
verify that, leave cloud disabled.

Check:
- Google pricing: https://ai.google.dev/gemini-api/docs/pricing
- Project quotas: https://aistudio.google.com/rate-limit
- Google AI Studio: https://aistudio.google.com

**Free Tier privacy note:** Google says Free Tier data may be used to
improve Google products. Do not send private/sensitive user inputs.

## Setup in Windows PowerShell

Your `ollama list` already includes exact
`qwen3.5:4b-q4_K_M` (3.3 GB). There is no reason to download it
again. On 4 GB VRAM, performance may involve CPU offload; test actual
latency rather than assuming the entire runtime fits in VRAM.

```powershell
git fetch origin
git switch --track origin/feature/s13-d2f1-free-only-hybrid
python -m pip install -r requirements-cloud.txt
```

Edit local `.env` (NOT `.env.example`; never commit your API key):

```ini
SATOU_MODEL_FAST=qwen3.5:0.8b
SATOU_MODEL_CHAT=qwen3.5:4b-q4_K_M
SATOU_MODEL_VISION=qwen3.5:2b
SATOU_MODEL_EMBED=embeddinggemma

# Recommended safe baseline (local-only):
SATOU_ENABLE_CLOUD=false
SATOU_GEMINI_FREE_ONLY=true
SATOU_GEMINI_FREE_PROJECT_CONFIRMED=false
GEMINI_MODEL=gemini-3.5-flash-lite
GEMINI_API_KEY=
```

**Only after independently verifying the exact Google API project
is Free Tier and NOT linked to paid billing**, deliberately opt in:

```ini
SATOU_ENABLE_CLOUD=true
SATOU_GEMINI_FREE_ONLY=true
SATOU_GEMINI_FREE_PROJECT_CONFIRMED=true
GEMINI_MODEL=gemini-3.5-flash-lite
GEMINI_API_KEY=your_key_here
```

The free-project confirmation is **your attestation**, not a Google
billing API verification. If you're uncertain, keep it `false`. This
feature does not pay, upgrade tiers, add billing or purchase credits.

## Supported providers and explicit routing

Local by default: ordinary message, `!local ...`.
Fast local: `!fast ...`.
Explicit cloud: `!cloud ...` via terminal CLI, **not the current
WinForms chatbox**. The chatbox continues to block slash / bang
prefixes by design pending a separate gated tools UI.

Allowed Gemini text IDs when free-only policy is on:
`gemini-3.5-flash-lite` (default),
`gemini-3.8-flash`,
`gemini-3.1-flash-lite`,
`gemini-2.5-flash-lite`.
All other IDs fail CLOSED before network, including paid-only and
deprecated redirect aliases. Check current free availability before
selecting non-default models.

No autonomous dispatch, no rerouting from local to cloud, no tool or
screenshot payload sent to Gemini. No auto-retry on Gemini failure.
A 429, 500/502/503/504 or well-classified transport timeout/error
makes **the SAME explicit question** fall back to local Qwen. Cloud
attempts are suppressed for 60 seconds after quota failures or 30
seconds for server/network failures (current session only). 400, 401,
403, invalid model, missing key, missing project confirmation or cloud
disabled **do not fall back**, so configuration errors are visible.

## Private memory and streaming guarantees

Cloud messages consist only of non-personal system persona/voice
guidance and the user's single explicitly submitted prompt. Do NOT
include legacy `companion_facts`, `managed_memory`, saved conversation
history, relevant-knowledge snippets, prior local turns, or persistent
character context. Gemini response may enter *current in-memory*
turn history but is not added to persistent character context or
auto-captured as a durable personal fact. Local fallback can retrieve
locally stored memory and persist successful local turns.

Gemini currently uses a non-streaming SDK response. Voice replies
therefore still wait for Gemini to finish before TTS starts; local Qwen
fallback uses normal local stream chunks. Improve cloud streaming in
a later milestone; do not claim low latency for cloud.

## Tests

```powershell
python -m unittest discover -s tests -p "test_hybrid_free_only_s13_d2f1.py" -v
python -m unittest discover -s tests -p "test_memory_suggestions_s13_d2c1.py" -v
python -m unittest discover -s tests -q
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke
```

Test with a real API only once Free Tier project is confirmed. Do not
share a .env file, API key, or raw private messages when reporting logs.
The test suite uses mocks; no Gemini network usage or charges.

## Deliberate limitations & next steps

- S13-D2F1 is safe **manual** hybrid, not context-aware auto routing.
  Smart router needs per-dispatch user consent and privacy categories.
- Desktop Settings currently exposes safe local model selection; Gemini
  permissions and API keys remain in `.env`. Do not add cloud permission
  into generic GUI allowlist without a separate confirmation bridge.
- Character Memory Suggestions review GUI (D2C2) and conversational
  clarification (D2C3) remain scheduled separately.
- S13-D2F2: explicit cloud action in GUI + audit of privacy redaction,
  request status and consent; consider streaming Gemini; never assume
  cloud will be free on a paid Google API project.
