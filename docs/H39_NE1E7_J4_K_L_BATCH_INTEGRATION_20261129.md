# H39-NE1E.7J.4–7L — Capri Natural Memory Integrated Batch

Date: 2026-11-29
Branch: `feature/h39-ne1e7-roadmap-closure-qa`
Status: INTEGRATED CODE COMMITTED; automated CI + native Windows privacy acceptance required; NOT FINAL RELEASE.

## Intent and scope

This batch implements a **safe, narrow, real-user MANUAL memory path**, rather than giving Groq authority to remember arbitrary conversations:

1. User manually types a short `preference`, `project`, or `activity` fact in **Capri Settings → Capri Memory**. This is not a Groq suggestion, STT transcript, screen, file or Satou memory.
2. The native WinForms client asks the managed VoiceEngine to **prepare** a decision. Only an active Capri, matching managed GUI pipe, idle engine (no active response/worker) and strict request-schema pass.
3. Python issues a random one-time challenge with a 120-second expiry. The native popup shows exact type and subject; user now clicks Konfirmasi or Batal (no code entry). Python still validates the internal challenge.
4. Local Python stores an approved record in a **separate** `data_dir/capri_manual_context.db` SQLite file. No modifications to legacy `satou.db`, shared managed memory, or historical chat.
5. Each fact's Groq permission is **separate**, default OFF and independently re-confirmed. Revocation, revision checks, deletion and tombstone support are included. User cannot grant permission through a model response.
6. A **second global opt-in**, `SATOU_GROQ_MEMORY_CONTEXT_ENABLED=true`, must be enabled in the Settings UI and requires restarting Capri before first activation; default OFF. Disabling this switch removes the consent on the next outbound request because Python re-reads the current local `.env`.
7. On a Groq typed-chat turn, Python **rechecks both** global and per-fact consent, limits to at most **2** records, enforces short subject-only data and the cloud privacy guard, then appends a bounded data-only note inside the existing system persona **only when within the 550-character provider limit**. No addition to user text or cloud history. A second permission recheck occurs immediately before HTTP send; any change removes the note.
8. Legacy Satou tools, personal file/screen/camera, browser context, other memory database, private conversations, audio and local Qwen's history are NEVER queried by this feature.

## Security caveats (important)

- SQLite is **plaintext at rest**. Avoid storing secrets/private workplace information, regardless of local vs cloud scope. This is a known restriction and must be accepted before production rollout.
- The manually typed subject validator is conservative but is NOT a comprehensive PII detector. A user may still enter identifying details. WinForms warns of the limitations.
- In-flight HTTP requests **cannot be recalled** once Groq has begun processing the text. Revocation is enforced for subsequent requests.
- There is no guarantee that Groq's cloud processing is zero-retention or that ZDR prevents any processing. Provider settings must be independently verified.
- A managed child process connected through the existing local pipe is not cryptographic user identity attestation. The trusted click and challenge are a practical desktop boundary, not an OS-wide process-authenticated security proof.
- Global share-off is immediate for future cloud prompts once the local `.env` file changes; global share-on requires a runtime restart. Each per-fact revocation applies on next model send.
- **Groq auto-extraction of real personal chat is still DISABLED.** Earlier Groq tests had 8/9 fiction/roleplay false-positive proposals and 11/12 non-exact novel subjects in one batch. We refuse to auto-ingest. This batch instead delivers real manually confirmed memory with strictly optional sharing. Do NOT describe this as automatic natural memory completion.

## Source changes

- `satou/memory/capri_manual_consent_h39ne1e7k.py`: new local-only schema, source and subject validation, strict GUI packet contract, one-shot idle owner confirmation, share/revoke/delete, tombstones.
- `satou/desktop_bridge/voice_feed.py`, `satou/voice/engine.py`, `satou/cli.py`: isolated `caprimem.request/result` event route under the existing managed child-process feed.
- `apps/satou-desktop/SettingsForm.cs`, `SettingsForm.CapriMemory.cs`, `AvatarForm.cs`, `SafeEnvSettings.cs`: new Capri Memory Settings page, native human challenge dialog, full local source preview, global OFF-by-default switch, explicit per-fact sharing, and revised Groq activation warning.
- `satou/core/capri_approved_context_h39ne1e7k.py`, `groq_chat_gateway_h39.py`: bounded, conditionally consented Groq memory context, recheck before transport.
- `satou/evaluation/heldout_capri_memory_h39ne1e7l.py`, `scripts/evaluate_capri_memory_heldout_h39ne1e7l.py`: **32 completely new Indonesian synthetic held-out cases** (16 safe positive, 16 negative fiction/quote/negation/hypothetical/third party/uncertain), separate from H39-7H, with strict subject and category scoring. This evaluator is **OFFLINE by default**, never writes memory or reads user data.
- `tests/test_h39ne1e7k_capri_manual_consent.py`, `tests/test_h39ne1e7l_heldout_capri_memory.py`: targeted Python integration and safety regressions.
- `scripts/run_h39_memory_roadmap_qa.py` and `.github/workflows/h39-memory-roadmap-qa.yml`: batched QA runner; Windows/Linux quick CI and final Windows full Python + .NET build. No Groq API key passed to CI.

## CI and final acceptance

GitHub Actions workflow: https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/workflows/h39-memory-roadmap-qa.yml

Automatic CI runs Python focused tests on Windows/Linux. The closure branch automatically runs:
```powershell
python -m scripts.run_h39_memory_roadmap_qa --mode final
```
This invokes all Python tests once, an offline synthetic Groq benchmark, then a .NET 10 desktop build. Tests are not evidence of real Windows click UI behavior.

**One final owner Windows acceptance, not one acceptance per tiny milestone:**
1. Open **Settings → Capri Memory** while Capri active, voice IDLE.
2. Add a harmless **synthetic** fact `Rainfall`, select `project`, click Konfirmasi; verify it appears as LOCAL and still has no cloud permission.
3. Enable Groq memory context global flag only if intentionally testing that behavior; restart. Until then, no memory may enter Groq.
4. In the new UI, explicitly share `Rainfall` as a separate decision. Test ONE Groq typed-chat message (non-sensitive text) and inspect that normal model behavior works; never paste the API key. Restore setting to OFF and confirm no subsequent memory context appears. A production release needs independent outbound payload inspection rather than trusting UI alone.
5. Revoke and delete the synthetic memory; verify after restart and fresh list. Confirm Satou memory, tools, mic, gesture and avatar behavior are unchanged.
6. If evaluating model extraction quality, optionally run the independent 7L fixed-synthetic test with explicit separate flags. This sends **only synthetic** text to Groq and does not grant actual memory writes:
```powershell
python -m scripts.evaluate_capri_memory_heldout_h39ne1e7l --live-groq --consent-fixed-synthetic --group all --max-calls 32
```
A negative case false positive still must NEVER auto-persist a memory. Any provider failure must remain UNSCORED, not counted as a correct negative. A model's high candidate recall does not establish memory truth.

## Gaps / release decision

We now have a real, narrow **manual local memory** feature and an explicitly consented cloud-context path. **Automatic semantic extraction from real conversation is not deployed**; there is no safe justification to promote the observed Groq 7H candidate error rate without an explicit human review UX for actual turns and a separate privacy origin audit.

Closing the whole *natural-language automatic memory* roadmap requires independent owner acceptance of actual UI/IPC, provider/cloud prompt redaction, held-out Groq quality, and a deliberate go/no-go on auto-extraction. If quality fails, declare **NO-GO for automatic memory** and retain the safe manual feature. Do not claim full automation is finished from the synthetic shadow alone.


## Owner acceptance and 7K.2 cloud privacy hardening (2026-11-29)

Owner Windows log establishes the two-button native Capri Memory flow:
- prepare_add review -> confirm recorded -> list accepted.
- prepare_delete review -> confirm recorded -> list accepted.
- Desktop build successful; the prior CS0649 receiveFacts warning was non-fatal.

This accepts native LOCAL add/delete only. Per-fact Groq share/revoke and provider
outbound payload are NOT yet user-accepted. The Groq global memory setting stays
OFF by default.

7K.2 hardens the cloud boundary:
- A dedicated SQLite read-only reader (mode=ro, query_only=ON) replaces
  instantiation of the writable memory controller in cloud retrieval. It never
  creates a database or a table, nor reads Satou/shared/tool memories.
- Wrong database, missing table, deleted fact, corrupt data, unsupported
  category, or invalid subject fails closed.
- A changed per-fact or global permission clears old Groq conversation history
  before the NEXT cloud payload is assembled. This prevents previous model
  replies echoing a revoked memory from being re-sent.
- A second consent check before transport remains. Already-sent requests
  cannot be recalled, and heuristic sensitive-text filters are imperfect.
- Groq startup messaging now acknowledges explicitly consented memory sharing.
- Fourteen synthetic-only mocked-provider and SQLite safety regressions are
  added in tests/test_h39ne1e7k2_readonly_cloud_privacy.py. NO live Groq
  requests, real-user memory exports, or cloud authorization occur in tests.

Pending: inspect latest focused CI, then one Windows acceptance for the
per-fact share/revoke buttons using harmless synthetic data WITH global
Groq memory OFF. Manual memory is distinct from automatic extraction,
which remains NO-GO until independently safe extraction accuracy and
trusted real-conversation review are demonstrated.
