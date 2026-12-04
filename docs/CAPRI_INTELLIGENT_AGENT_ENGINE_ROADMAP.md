# Capri Intelligent Agent Engine (CIAE) — approved master roadmap
Owner approval 2026-11-30. This is a development plan, not a claim of implemented capabilities. Milestone numbering H40–H46 is provisional if existing repository IDs collide.

## Roadmap revision — 2026-12-01
The owner approved the general-purpose computer-using agent direction after scoped native acceptance. Active sequencing and current gate: [CIAE_GENERAL_PURPOSE_AGENT_ROADMAP_20261201.md](CIAE_GENERAL_PURPOSE_AGENT_ROADMAP_20261201.md). The original package structure below is retained for historical traceability; no prior QA evidence or open issue is erased.

## Baseline and checkpoint
Integrated suite bf71cf2874b3427594ff5bfec6cbf65ad3ee0e97: owner Windows consolidated automated QA 769/769 (420 Python, 349 managed assertions), build passed with pre-existing CS0649. Agent Desktop 1.3.1 protocol 2.6. Native checklist reported 26 PASS, 14 FAIL, 1 UNSUPPORTED; some passes were action-visible but unverified. No native acceptance. Missing tool audio, list-apps, UI snapshot/get, semantic/physical action, launch/close, notifications, sequence and clipboard receipts require work. Preserve checkpoint; do not overwrite it.

## Packages and gates
| Package | Milestones | Scope | Exit gate |
|---|---|---|---|
| 01 Runtime Stability | H36-R | Protocol/argv compatibility; list-apps; snapshot/get; UI targeting; keyboard/mouse guard; launch/close; independent postconditions; clipboard current vs history; notifications; sequence recovery; TTS and voice; sanitized diagnostics | Consolidated automated regression + owner retest, no false success, report unsupported separately |
| 02 Intelligent Tool & Application Engine | H40–H41 | Unified registry, metadata, semantic retrieval, native Groq/Ollama function calling, Pydantic AI comparison, intent/parameter validation, typo and paraphrase; installed/running app discovery, resolver, launch, browser selection, navigation/search/tab/UI interaction, direct API preference | Held-out benchmark + actual app/browser tasks, no unauthorized dispatch |
| 03 Intelligent Agent & Companion | H42–H45 | Goal planning, bounded stateful execution, observe/verify/recover, interruption/progress; task context and validated memory; voice/gesture/response/personality/avatar; unified PC Control consent UI | Multi-step native QA, privacy/permission/cancel tests, natural chat and speech |
| 04 Final Product Integration | H46 | Full Python/.NET regression, desktop/browser compatibility, intent and task benchmarks, privacy, resource profiling, long-session stability, docs, checkpoint | Owner acceptance with documented scope and limitations |

## Reference adaptation
- Groq https://console.groq.com/docs/tool-use and Ollama https://github.com/ollama/ollama: native function calling, proposal only; local validator owns execution.
- BigTool https://github.com/langchain-ai/langgraph-bigtool: semantic shortlist, lightweight local retrieval.
- Pydantic AI https://github.com/pydantic/pydantic-ai: isolated comparison for schema validation and agent loop; adoption depends on evidence.
- UFO https://github.com/microsoft/UFO: host/app separation, application context and observations.
- LangGraph https://github.com/langchain-ai/langgraph: bounded state transitions, interruption, checkpoint/recovery; full dependency optional.
- Browser Use https://github.com/browser-use/browser-use: isolated complex browser experiment; direct URL navigation preferred for simple tasks; verify Firefox/profile support.
- Gorilla/BFCL https://github.com/ShishirPatil/gorilla: evaluation methodology; Indonesian synthetic benchmark.
- MCP https://github.com/modelcontextprotocol/modelcontextprotocol: deferred external capability integration.
Inspect pinned versions and licenses before reuse; retain required notices, document provenance and modifications. No assumption of compatibility or superiority.

## H40 benchmark
A baseline rules; B native function calling; C Pydantic AI; D native + semantic retrieval. Identical catalog and simulated executor, held-out evaluation distinct from development examples. Initial 200 cases: simple 30, paraphrases 40, typo 20, complex 30, multi-step 30, follow-up 20, ambiguity 15, negation 15. Compare exact intent/tool/arguments, no-action precision, task success, latency p50/p95, tokens, RAM, failures. Evaluate Groq and Qwen separately; no private desktop context sent to cloud. Targets (not observed): simple >=98%, paraphrase >=95%, typo >=90%, tool and parameters >=95%, supported multi-step >=90%, regression 100%, zero unauthorized dispatch/false verified success/sensitive leaks in tested scenarios. Resource targets after measurements.

## Design requirements
Retain existing Capri personality, memory, avatar, gesture, Supertonic, permission gateway and verified adapters. Fast rules for clear tasks; retrieve relevant tools; LLM proposes typed intent/plan; local policy validates schema, user authorization, current target, consent, scope and capability; execute, observe independently, verify, recover within budget, reply naturally. No automatic retry of uncertain mutations. Task memory ephemeral and separate from personal memory. Cloud only approved public/non-sensitive inputs; private data local by default; never raw tool output to cloud by default. No arbitrary shell, untrusted UI instructions, silent permission expansion, or broad background actions. New grants default OFF, versioned, centralized PC Control, persistent within scope, revocable, new grants after restart; high-impact/outbound/destructive actions require specific authorization. STOP, physical takeover and gesture mutual exclusion across all packages. No repeated confirmation for already authorized ordinary operations. Permission enforcement starts now, not H45.

## Delivery
One consolidated PowerShell suite and manual acceptance per package, incremental developer regression throughout. Preserve failed and partial checkpoints accurately, draft PR until QA. Package 01 first; no new framework/browser features before stabilization evidence. Future work is not already implemented.
