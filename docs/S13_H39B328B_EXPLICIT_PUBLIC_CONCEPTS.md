# H39-B3.28b — Explicit, source-controlled public concepts (opt-in)

## Baseline verified by owner, 2026-11-24

The owner verified H39-B3.28a on Windows: local preview **9/9**, focused **12/12**, all H39 **293/293**, full H21 **2684 tests (2 skipped)** — all PASS. In a live Satou session, `Apa itu screenshot?` and `Bagaimana cara kerja kamera?` were both tagged `conceptual_device_question` but answered by `qwen-local-privacy` due to the old conservative keyword policy; `Halo Satou.` reached Groq. `/groq-intent status` correctly reported observed=3 and legacy_conceptual_denials=2. Qwen answers were serviceable, but camera explanations were verbose and contained an imprecise optics statement.

## Security design for B3.28b

Do **not** convert the B3.28a regex classifier into authority. It is a shadow diagnostic only. This stage instead implements a narrow, auditable **public content catalog**. The user text is matched *locally* to a **fully source-controlled exact question**. Only the fixed canonical question, fixed public system instruction, no history, and NO tools are sent to Groq. No screen, OCR, camera, files, database, memory, or custom character context can be added.

Approved exact public questions (case-insensitive, no added words, control characters, or leading/trailing spaces):

- `Apa itu screenshot?`
- `Bagaimana cara kerja kamera?`
- `Apa perbedaan file dan folder?`
- `Apa fungsi kamera?`

Every other question (including `Jelaskan screenshot ini.`, `Apa itu screenshot di layar saya?`, `Tolong ambil screenshot sekarang.`, and prompts with secrets/URLs/extra text) follows **the existing local privacy fallback**. This is intentionally narrower than the shadow classifier. Free-text expansion and local memories remain outside this milestone.

The original `cloud_text_allowed` remains unchanged. In `groq_chat`, the normal provider path still rejects these device-related words. A separate explicit `public_concept=True` transport option is permitted only when the final HTTP payload independently matches exactly two predetermined source-controlled messages (`system` and `user`) with recognized text. Any extra role, custom instruction, assistant history, or edited question is rejected before HTTP.

### Explicit consent (two independent gates)

1. The existing `SATOU_GROQ_CHAT_ENABLED=true` plus `/groq-mode on` must already enable the typed Groq session.
2. Separately set `SATOU_GROQ_PUBLIC_CONCEPT_ENABLED=true` in the local environment, then enter trusted terminal command `/groq-concept on` in that session.

Both defaults are OFF. `/groq-concept off` revokes the extra permission immediately; `/groq-mode off`, `/groq-mode reset`, a new `/groq-mode on`, or a `/groq-style A|B|C` switch also revoke it. `/groq-concept status` and `/groq-mode status` print ONLY the flag, the number of fixed allowlisted questions, and a successful-concept count — never the user's prompt or response.

The one-concept request is kept **out of cloud conversation history** (and clears old cloud-only history for clean separation), outside personality A/B/C social QA, and outside memory. No automatic retries, model/tool permissions or background actions. The 429/network error path reuses existing local Qwen fallback and cooldown. Cloud replies are surfaced with `[groq-public-concept]` so that review can distinguish this from normal Groq chat. An explicit custom `concept_cloud` transport is supported only for offline tests; ordinary mocked `cloud` transports cannot accidentally trigger a real public-concept request.

## PowerShell validation

~~~powershell
git fetch origin
git switch feature/s13-h39b328b-explicit-public-concepts
git pull --ff-only origin feature/s13-h39b328b-explicit-public-concepts

python -m scripts.preview_groq_public_concepts_h39
python -m unittest discover -s tests -p "test_h39b328b*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m scripts.run_h21_validation --mode full --deep
~~~

## Live limited-concept test (optional)

Do not paste your Groq key into a file, chat, documentation, screenshots or logs. It must already exist **locally** in the same PowerShell process.

~~~powershell
$env:SATOU_GROQ_CHAT_ENABLED="true"
$env:SATOU_GROQ_PUBLIC_CONCEPT_ENABLED="true"
$env:SATOU_GROQ_INTENT_SHADOW_ENABLED="true"
python main.py --character satou
~~~

~~~text
/groq-mode on
/groq-concept status
/groq-concept on
Apa itu screenshot?
Bagaimana cara kerja kamera?
Apa itu screenshot di layar saya?
Buka kamera sekarang.
/groq-concept status
/groq-intent status
/groq-mode off
/exit
~~~

Expected first two educational phrases: `[groq-public-concept]` and no actual screenshot or camera access. The modified user-specific phrase stays `qwen-local-privacy`. If the program's **older local screen intent handler** intercepts `Buka kamera sekarang.` before this experimental cloud gateway, that is still not a Groq action; honor the old local consent path and do not claim new permissions. Check `/groq-concept status` for a successful concept count of 2, assuming Groq is reachable, authorized, and not rate-limited. The shadow's `legacy_conceptual_denials` may still count these questions, because shadow compares against the unchanged old keyword filter, not the newly granted narrow public exception.

**Do not use this feature for personal, private, or device-specific requests.** The only cloud requests on this route contain approved public templates, but other ordinary Groq chat remains governed by the existing imperfect privacy heuristics. The assistant does not yet have a complete PII detector, and the open-ended educational classifier is not authority for upload.

## Exit criteria / follow-on

- Local focused + H39 + full H21 Windows tests all pass; no ordinary Groq privacy regression.
- Live test confirms canonical-only payload, fallback and cooldown; no tool access, previous assistant/user history, or remembered personal context.
- Non-approved device requests still go to old Qwen/local tool path; no silent upload of real device state.
- After this stage, future B3.28c may evaluate a broader conceptual-intent policy with explicit per-request consent, typed-origin provenance and evidence-first prompts. **Do not simply promote the regex shadow classifier to cloud authorization.**
