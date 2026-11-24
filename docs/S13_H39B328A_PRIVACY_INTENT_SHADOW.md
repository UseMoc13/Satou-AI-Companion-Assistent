# H39-B3.28a — Privacy & Intent Gateway, shadow-only groundwork

## Why this stage follows the Groq personality A/B/C review

The owner validated H39-B3.27f on Windows (24 Nov 2026): **76/76 focused**, **281/281 H39**, **2672 H21 FULL (2 skipped)** all passed. A second real Satou A/B/C run showed:

| Metric | A/current | B/character-first | C/context-aware |
| --- | --- | --- | --- |
| QA flag categories | none (heuristic miss possible) | 4 | 3 |
| Session sum of provider-reported tokens (four calls) | 1125 | 1286 | 1365 |
| Naturalness | comparatively restrained, still user-led | several generic help/topic questions | several help/topic questions |

These are one user's short traces, not a statistically significant comparison. There are no comparable Capri A/B/C logs. **Keep A default; B/C are experimental.** Don't add more social regexes, force canned replies, or declare a quality winner from the QA flags.

The next foundational problem is that the existing `cloud_text_allowed` (in `satou/core/groq_chat_gateway_h39.py`) denies any text containing `screenshot`, `layar`, `kamera`, `file`, etc., regardless of whether the user merely asks an educational question or requests the app to access real device data. Overblocking is safer than leakage, but harms conceptual chat quality.

## This patch: read-only shadow classifier

New module `satou/core/privacy_intent_shadow_h39.py` implements a **local-only**, bounded, deterministic diagnostic that labels terminal-typed text into:

| Category | Example |
| --- | --- |
| `conceptual_device_question` | `Apa itu screenshot?` |
| `device_action_request` | `Tolong baca tulisan di layar saya.` |
| `ambiguous_device_mention` | `Kemarin aku mempelajari screenshot.` |
| `sensitive_content` | `password=example` (synthetic only) |
| `ordinary_chat` | `Halo Satou.` |
| `untrusted_origin` | Any input with origin other than `typed_terminal` |
| `unsupported_input` | Invalid, multiline or unbounded text |

**These are heuristic intent observations, NOT decisions that data is private/public, safe to upload, or approved for any device action.** The gateway never changes `cloud_text_allowed`, consent, HTTP payload, Groq model, tool permissions, voice, GUI, files, screenshot handlers, camera, or fallback policy in this stage.

An additional, separate opt-in flag `SATOU_GROQ_INTENT_SHADOW_ENABLED=true` records only in-memory category counts during *already active*, *manually consented*, terminal Groq-mode turns. It increments `legacy_conceptual_denials` when a diagnostic conceptual question would still be locally blocked by the existing regex policy. **No prompt text or answer text is stored by the shadow.** These counters are cleared when the active Groq mode starts, stops or resets. The shadow is disabled by default.

`/groq-intent status` reports only fixed category names and their counts. It never opens files, calls tools or changes the model route. `python -m scripts.preview_privacy_intent_h39` is entirely offline using fixed public synthetic fixtures (no key required).

## Windows validation

~~~powershell
git fetch origin
git switch feature/s13-h39b328a-privacy-intent-shadow
git pull --ff-only origin feature/s13-h39b328a-privacy-intent-shadow

# No network or model use:
python -m scripts.preview_privacy_intent_h39
python -m unittest discover -s tests -p "test_h39b328a*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m scripts.run_h21_validation --mode full --deep
~~~

## Optional opt-in live shadow comparison

Only for non-sensitive public/synthetic text; Groq API key must remain local. This shadow does NOT enable cloud passage of device-related concepts yet.

~~~powershell
$env:SATOU_GROQ_CHAT_ENABLED="true"
$env:SATOU_GROQ_INTENT_SHADOW_ENABLED="true"
python main.py --character satou
~~~

~~~text
/groq-mode on
Apa itu screenshot?
Tolong baca tulisan di layar saya.
Apa fungsi kamera?
Halo Satou.
/groq-intent status
/groq-mode off
/exit
~~~

Expected: conceptual `screenshot` and `kamera` still return `qwen-local-privacy`; the camera/screen access request also remains on Qwen-local privacy (or another existing local screen handler may intercept it before the chat gateway). `Halo Satou.` remains Groq. `/groq-intent status` should show counts for turns actually reaching the opt-in Groq typed-chat gateway. If a local screen intent handler intercepts a turn before the gateway, it will NOT appear in these counts. Never interpret counts as surveillance of all device activity.

## Exit criteria before H39-B3.28b

1. Focused, all-H39 and full-H21 Windows tests pass; no changes to existing model/tool consent routes or hidden network calls.
2. Human review of classification confusion cases, including 'Apa itu screenshot?', 'Tolong jelaskan screenshot', 'Tolong ambil screenshot', 'Jelaskan screenshot ini', quoted/prompt-injected examples, URLs, passwords, file paths and camera requests.
3. No automatic promotion from a *shadow category* to cloud authorization. A later version must introduce an explicit, auditable, provenance-aware policy that still blocks screenshots, camera output, file content, OCR output, local memory, and all device tool results unless separately authorized by the user.
4. Preserve Qwen fallback for any uncertain/private context; never silently upload text simply because it contains a recognized educational phrase.

Human-rated Satou/Capri quality and model/backend routing continue to be tracked separately from privacy authorization. No acceptance of B/C as default is implied.
