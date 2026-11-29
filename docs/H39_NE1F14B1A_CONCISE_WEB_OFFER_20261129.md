# H39-NE1F14B.1a — Concise Capri Web Consent Speech

Date: 2026-11-29 (Asia/Jakarta)
Status: policy revised and regression assertions updated; **not an end-to-end desktop/web-answer acceptance**.
Base: `feature/h39-ne1f14b1-public-weather-intent`.
Owner's actual B commit `c4357943` (after B.1 cherry-pick) is local and not available on GitHub; therefore B's web chat handler, desktop publish path and F9 voice path were not edited.

## Owner feedback addressed by this policy change

Before this change, an eligible request could display multiple repetitive disclaimers and fixed factual background, followed by `Provider: tavily`, `Kueri publik:` and a keyboard instruction. Those diagnostics were attached later by the B web chat handler. The policy now provides only one concise varied offer, e.g.:

- "Informasiku belum cukup untuk memastikan jawabannya. Mau aku cari di internet?"
- "Aku belum punya data terbarunya. Mau aku cek di internet?"
- "Aku belum yakin informasi ini masih berlaku. Boleh aku periksa sumbernya?"
- "Untuk memastikan jawabannya, mau aku cek internet dulu?"

The policy no longer prepends generic weather or release disclaimers. This is intentional: **when there is no reliable local answer, ask immediately**. When there *is* useful existing knowledge, the model/verified local answer path in B should generate that explanation first, then append only one short offer. The policy alone cannot infer what the model knows; do not label its fixed intro as a factual answer.

## Important B integration work not included

1. `satou/tools/capri_web_chat_h39ne1f14b.py`: separate developer diagnostics from user-facing `displayed` and `spoken` content. Don't show/speak provider/query/instructions in the ordinary dialogue bubble; put them in an expandable separate technical panel if required for consent transparency. The exact provider and public query still need to be reviewable before consent (not silently removed).
2. `satou/voice/engine.py`: when a B handler handles a turn, publish just the natural answer and speak the clean copy using the same cancellation-aware TTS path as normal Capri chat/F9. Keep UI and audio aligned; do not speak URLs, Markdown evidence snippets or technical diagnostics.
3. On success, Tavily result rows are **evidence** to be filtered and cited, not a final answer. Use a bounded, user-consented and privacy-checked answer synthesizer. Do not send arbitrary web snippets to Groq under an existing synthetic-only chat permission; add a separate reviewed public-evidence cloud policy or run synthesis locally. Guard against prompt injection and contradictory/stale release pages. If official source count = 0, avoid inventing weather observations; allow a clear no-reliable-sources response.
4. Keep search evidence separate from personal memory. Local public knowledge candidates need provenance, user opt-in and verification before durable writes.

## Local integration from owner's B branch

```powershell
git status --short --branch
git fetch origin feature/h39-ne1f14b1-public-weather-intent feature/h39-ne1f14b1a-concise-natural-offer
git cherry-pick origin/feature/h39-ne1f14b1-public-weather-intent..origin/feature/h39-ne1f14b1a-concise-natural-offer
python -m unittest discover -s tests -p "test_h39ne1f14b1_public_weather_intent.py" -v
python -m unittest discover -s tests -p "test_h39ne1f14b_capri_web_chat.py" -v
```

## Acceptance not yet met

User wants **spoken natural Capri answer** from useful existing knowledge; **short search offer only when missing**, and **actual spoken synthesized answer from search evidence** afterwards. These remain red until B's unpublished code is supplied and updated. This checkpoint records a smaller UI-policy improvement only; it does not close B.
