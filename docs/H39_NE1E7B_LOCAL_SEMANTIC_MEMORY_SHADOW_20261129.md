# H39-NE1E.7B — Local Qwen Semantic Memory Extraction (SHADOW ONLY)

Date: 2026-11-29  
Branch: feature/h39-ne1e7b-local-memory-extraction-shadow  
Base: feature/h39-ne1e7a-safe-auto-memory  
Status: **Focused 29/29 and H39 871-test suites PASSED on owner Windows; full 5,324-test suite FAILED in five legacy review-only fixtures. See H39_NE1E7B1_WINDOWS_QA_REPAIR_20261129.md and use its new repair branch for retest. 7B.1 adds three unverified diagnostic tests (32 total).**

## Predecessor checkpoint

The owner Windows file Pasted text(20261128-171336).txt accepted H39-NE1E.7A:
- 25/25 focused OK; 842 H39 OK (1 skipped); 5,295 total Python OK (6 skipped).
- dotnet build succeeded (one pre-existing warning CS0649 on SettingsForm.receiveFacts).
- Results recorded in docs/H39_NE1E7A_SAFE_AUTO_MEMORY_20261129.md.
- NE1E.6B manual *native Windows UI* correction QA remains pending. Neither 7A nor 7B activates correction-ledger precedence.

## Exact scope and deliberate limits

This phase lets a **LOCAL-only Qwen/Ollama-style provider** propose an untrusted category, exact source sentence and subject for **fixed synthetic single-turn evaluation fixtures**. It does NOT promote real messages into active-memory ingestion.

- NEW satou/memory/semantic_extraction_shadow_h39ne1e7b.py: strict JSON schema and duplicate-key parsing, exact current utterance evidence, source-supported whole-word subject, rejection of negation, historical/hypothetical, third-party, private/sensitive, questions and explicit "do not remember" instructions. The validator returns reason codes and a repr-hidden in-memory subject, NOT trusted facts.
- NEW scripts/evaluate_memory_shadow_h39ne1e7b.py: offline preview (default, no model); explicit --live-local (one local Qwen model call per allowed **synthetic fixture only**). No way to provide a real user message, private DB file, transcript or raw memory as a CLI argument. Only fixed synthetic fixtures are used.
- NEW tests/test_h39ne1e7b_local_memory_shadow.py: **29** synthetic unit test methods covering schema injection, source mismatch, sensitive/no-memory veto, remote-host denial, model exceptions, duplicate keys, exact subject boundaries, aggregate-only logging and semantic-category mistakes.
- NO edits to satou/core/assistant.py, voice or desktop UI in 7B. There is no runtime auto-invocation or extra model latency. No new .env toggle or hidden autonomous process.

The local-only model checks provider.base_url against an exact http://localhost:<port> or http://127.0.0.1:<port> form before the chat invocation, with fixed JSON-output schema and low temperature. Using a mock provider in unit tests does NOT prove arbitrary future providers are trustworthy; the production path uses the existing satou.providers.ollama.Ollama local client.

Model-provided confidence is deliberately **not** accepted. An exact quoted source and recognized subject are **necessary but NOT sufficient** evidence of a semantically correct fact. E.g., a model might categorize "Aku sedang belajar SQL." as "project" with an exact quote and subject; this remains an UNTRUSTED proposal, and the evaluation records a wrong_category metric. No code in this phase writes SQLite or alters retrieval, cloud policy, legacy capture, suggestion queues or confirmed correction records.

Note: a caller manually passing arbitrary text to the pure function is not a trusted user-origin proof. **Do not connect this module to live chat or memory writers** without a later owner-gated provenance boundary and accuracy acceptance. The interactive evaluator exposes only fixed synthetic case IDs.

## Windows QA

Run from repo root:

~~~powershell
git fetch origin
git switch --track origin/feature/h39-ne1e7b-local-memory-extraction-shadow
python -m unittest discover -s tests -p "test_h39ne1e7b_local_memory_shadow.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m unittest discover -s tests -q
dotnet build apps/satou-desktop/Satou.Desktop.csproj
python -m scripts.evaluate_memory_shadow_h39ne1e7b
~~~

Default preview must say OFFLINE and that no model was called. It is a validator demonstration, **not** a measurement of live model performance.

Optional **explicit synthetic-only local Qwen test** (requires Ollama running locally and the model tag installed):

~~~powershell
python -m scripts.evaluate_memory_shadow_h39ne1e7b --live-local --model qwen3.5:4b-q4_K_M
~~~

If the actual installed local model tag differs, use the exact tag from ollama list. Live-model output should contain only aggregate counters:
- total: number of synthetic fixtures.
- supported_proposals: expected class equals model-proposed class and source syntax passes.
- false_proposals: a negative fixture produced an untrusted proposal.
- wrong_category: source/subject matched but category disagreed with the expected synthetic label.
- missed_proposals: expected positive candidate was absent or mismatched.
- abstained_correctly: rejected/none on negative fixture.
- invalid_or_blocked: model response failed a gate or fixture was deliberately unsuitable.

**Do not interpret supported_proposals as trustworthy real-memory extraction**: synthetic corpus is small, and the validator is conservative. Test results must be reviewed before any subsequent integration.

## Owner-accepted design still planned, NOT implemented by this phase

- Automatic management with owner edit/delete/restore and explicit supersession tracking.
- Rare, context-grounded natural follow-up during ongoing chat, plus a separate optional idle-triggered conversation starter.
- Anti-repetition, personal-memory privacy from Groq, cooldowns and quiet hours.
- Model proposal-only evaluation on expanded, diverse synthetic Indonesian conversational cases before considering live-user writes.

## Next acceptance gate

After the owner verifies Windows QA and reviews live synthetic false proposals / category errors, consider the next isolated milestone for provenance-aware, read-only shadow observation of local user turns. Never allow model-generated proposals to write, approve, delete, revoke, or choose memory truth without an independent policy and explicit user control. Manual NE1E.6B Windows correction UI acceptance remains an independent blocker for any direct-recall precedence changes.
