# H39-NE1E.7I — Groq-Assisted Memory Candidate Shadow (Fixed Synthetic Only)

Date: 2026-11-29
Branch: feature/h39-ne1e7i-groq-memory-shadow
Base: feature/h39-ne1e7h-adversarial-safety-recall-audit
Status: CODE + SECURITY TESTS COMMITTED; OWNER WINDOWS QA AND REAL GROQ BENCHMARK PENDING

## Why this branch exists

The owner approved the target architecture: **Capri Groq-assisted memory comprehension; Python owns validation, persistence, consent and revoke; Satou/Qwen handles private assistant/tools locally.** The owner reports Zero Data Retention enabled on their Groq organization. This milestone **does not assume the application can prove ZDR status** and DOES NOT transmit real user preferences, projects, assignments, memory entries, prior conversation, device/PC data, screen/camera/audio, files or secrets.

H39-NE1E.7H owner Windows log Pasted text(20261128-185345).txt:

- 7H focused **34/34 PASS**; H39 **1,096 PASS, 1 skipped**; full Python **5,549 PASS, 6 skipped**; desktop .NET build SUCCESS with inherited CS0649 warning.
- On 60 novel synthetic inputs (30 positives, 30 negatives), unchanged 7G Python guard **18/30 strict positives** and **18/30 false positives**, with 12 positives missed (11 missing candidates, 1 wrong subject).
- LIVE LOCAL Qwen V3 achieved **18/30 strict positives**, **16/30 false positives**, **2 incremental vetoes**, **zero lost correct positives**.
- All 9 embedded-context negatives survived Qwen; 7 of 9 free-afterthought negatives survived. The 7G guard had looked perfect on its own engineered fixed 90-case corpus but did not generalize to this new adversarial set.
- Thus 7H is accepted as a diagnostic checkpoint, NOT as validation for unattended autobiographical memory writes.

## This milestone (7I) scope

1. New `satou/memory/groq_memory_shadow_h39ne1e7i.py` accepts **only 60 pre-existing fixed 7H case IDs**. The Groq path cannot accept arbitrary user-typed text.
2. Before any HTTP, the existing 7G/nonliteral guard, 7D/7B preflight and ordinary Groq typed-cloud privacy gate all run. Held/blocked test cases are not sent, and they are not credited as Groq semantic successes.
3. For allowed fixed cases, the payload contains precisely one bounded synthetic system prompt plus one synthetic source sentence. It contains NO expected labels, candidate subject list, local user profile, history, memory, permission, file, tool, screen, audio, or database access.
4. Explicit trusted terminal-origin flag **and** `--consent-fixed-synthetic` are both required for network access. Defaults remain fully offline, including with a real Groq API key in the environment.
5. Existing `groq_chat_h39.py` is reused unchanged: fixed HTTPS endpoint/model, no tools, bounded request/response, privacy check and no retries. Live errors are classified only as `provider_unavailable`; raw requests/responses/credentials are not printed.
6. Cloud response must be **exact JSON** with only `kind` and `subject`. Python rejects duplicate keys, unknown kinds, extra fields, non-source subjects, unsupported output shapes and oversized responses. Successful results are **UNTRUSTED candidates**, not approved facts.
7. CLI `scripts/evaluate_groq_memory_shadow_h39ne1e7i.py` compares strict positives, missed/wrong positives, negative false positives and correct negatives with frozen 7H Python baseline. Diagnostics show only synthetic IDs, reason labels and categories (no source strings).
8. Unit tests `tests/test_h39ne1e7i_groq_memory_shadow.py` exercise no cloud without consent, allowlisted IDs, blocked cases, schema injection, invalid subjects, error redaction and misleading false-positive scoring. Provider is mocked; actual tests must be executed by the owner.

**Absolutely no changes** to the current automatic-memory writer, local database, user-memory retrieval, shared-memory access, desktop UI, Groq typed-chat routing, Qwen, screen/camera, mic, gesture, settings, user permissions or saved Groq history.

## Windows acceptance commands (PowerShell, repository root)

```powershell
git fetch origin
git switch --track origin/feature/h39-ne1e7i-groq-memory-shadow

python -m unittest discover -s tests -p "test_h39ne1e7i_groq_memory_shadow.py" -v
python -m unittest discover -s tests -p "test_h39ne1e7h_adversarial_safety_recall_audit.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m unittest discover -s tests -q
dotnet build apps/satou-desktop/Satou.Desktop.csproj

# Guaranteed offline: 0 cloud requests.
python -m scripts.evaluate_groq_memory_shadow_h39ne1e7i --diagnostics
python -m scripts.evaluate_groq_memory_shadow_h39ne1e7i --group embedded_context_neg
```

OPTIONAL real Groq only on **fixed synthetic examples**, never personal conversations. Confirm ZDR remains enabled for the organization, API key is configured using existing local settings/environment, and do not paste private data in the CLI:

```powershell
python -m scripts.evaluate_groq_memory_shadow_h39ne1e7i --live-groq --consent-fixed-synthetic --case a01 --diagnostics
python -m scripts.evaluate_groq_memory_shadow_h39ne1e7i --live-groq --consent-fixed-synthetic --group embedded_context_neg --max-calls 9 --diagnostics
python -m scripts.evaluate_groq_memory_shadow_h39ne1e7i --live-groq --consent-fixed-synthetic --group free_afterthought_neg --max-calls 9 --diagnostics
python -m scripts.evaluate_groq_memory_shadow_h39ne1e7i --live-groq --consent-fixed-synthetic --group novel_pos --max-calls 12 --diagnostics
```

The optional calls consume API quota, and provider failures stop without auto retry. The exact existing Groq model and API key come from the established provider; no new key handling. If the chosen model emits invalid JSON, the metric MUST report an invalid or missed case, not a fabricated semantic success.

## Acceptance interpretation

- Green unit tests mean invariants and gate behavior, NOT semantic accuracy.
- Do not equate Python-held negatives with Groq abstentions.
- Per-group metrics must be inspected, especially embedded_context_neg, free_afterthought_neg, novel_pos and title_pos.
- Missing positives and incorrect subject/category remain counted; reject-all is not success.
- The 7H corpus is deliberately adversarial, not population prevalence or a blinded sample; it will become regression after prompt tuning.
- Never claim ZDR prevents all data processing or makes any personally identifiable data automatically safe.

## Roadmap after 7I

**7I owner QA**: verify tests, provider redaction, costs, 7H Groq results and local assistant/desktop regression.

**7J trusted consent and provenance design**: explicit per-category and per-memory permission, always show exact text before sending; link approval to specific user action, session and character. Python is authoritative. Store locally, allow deletion/revoke/correction; never let the model directly write SQLite.

**7K safe contextual retrieval**: only selected, previously consented companion memories can enter bounded Groq prompts. No Satou tool data or implicit cross-character memory sharing. API failures fall back to local Qwen without leaking context.

**7L independent quality/safety evaluation**: novel Indonesian paraphrase, multi-turn correction, mixed public/private statements and real user-confirmed ground truth only with explicit local approval. No automatic production rollout until measured and authorized.

The existing NE1E.6B desktop correction flow still requires native Windows manual acceptance.
