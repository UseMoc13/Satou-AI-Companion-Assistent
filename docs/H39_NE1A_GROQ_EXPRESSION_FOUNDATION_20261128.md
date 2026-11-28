# H39-NE1A — Groq desktop consent preflight and Capri reply expression

**Date:** 2026-11-28 (Asia/Jakarta)
**Branch:** `feature/h39-ne1a-groq-expression-foundation`
**Base commit:** H39-D1 `16e633479d55280d24c8dcda4750bffe175ac1c7`.
**Status:** CODE COMMITTED / Windows integration and owner UX acceptance PENDING. No release, merge, or tag.

## Objective and compatibility

Continue from the G25-accepted Gesture and H39-D1 foundation, without silently enabling cloud or redesigning existing Capri UI. The established terminal-only `satou/core/groq_chat_gateway_h39.py` already implements explicit opt-in, conservative per-text privacy blocking, isolated Groq session history, and Qwen fallback. **It is not a production desktop chat route**; `satou/voice/engine.py` currently serves GUI chat via the existing local assistant response path. This milestone must not bypass terminal-only trust or the local/remote privacy boundary.

## Changes

1. `satou/core/groq_desktop_preflight_h39ne1.py`: immutable, pure decision contract for **future** authenticated desktop control. Enables a non-authorizing `on` candidate only with explicit fresh human UI confirmation, enabled feature, managed session, Capri Companion mode, idle voice, no pending user turn/tool approval and no gesture activity. `off` and read-only `status` remain available from trusted UI even while another flow is busy. A positive result is explicitly **not consent or permission** and performs **zero** network requests, GUI actions or model calls. A future IPC adapter MUST separately authenticate its sender, own the real approval, recheck runtime state before enable, and route each text turn through the established cloud privacy guard. Dataclass fields are hints to that authority, not credentials.
2. `apps/satou-desktop/CompanionBehavior.cs`: two low-priority bounded local-only reply expressions (`chat.reply.final` = attentive, `chat.reply.error` = concerned). Existing enabled-preferences, voice-idle, cooldown and animation-priority rules remain authoritative.
3. `apps/satou-desktop/AvatarForm.cs`: emit one reaction when Capri's **completed** passive answer changes, not on partial streaming updates. Suppress while hidden or blocked by fullscreen modal/chat/overlay rules. No personal answer text is passed to `TriggerVisual`; it receives a fixed event name. Existing answer bubble, mic, gesture, pose and F12 behavior are unchanged.
4. Repair three **identified obsolete test assertions only**: UI-R2B and UI-R2C now check Capri short right-click Quick Input versus Satou ChatPanel instead of the removed universal `if (shortClick) OpenChatPanel();` string; H35-E3 now checks the current explicit GUI exit-code + voice-survives message, with local diagnostics path. These are test-only updates; no legacy behavior was restored.
5. Add 15 pure Python admission preflight tests and 5 source-contract expression tests.

## Evidence and limits

- Independent isolated synthetic run of the exact new Python preflight module/tests in the working sandbox: **15/15 PASS** (Python 3.13, non-Windows, no live network, camera, voice, file, memory or OS input).
- The new 5 C# source-contract tests have been committed but have **not yet** run against the complete GitHub checkout on Windows. The same applies to H35/UI-R and full H21 regression after the three test fixture fixes.
- Owner's prior Windows logs, **before** these changes: H39-D1 **18/18** Python; G9 **1587/1587**; .NET build succeeded with existing CS0649 warning; desktop smoke **989 checks, 0 failures**. Separate later owner regression discovered **4978 tests, 6 failures, 6 skipped**, H35 **81 tests, 1 failure**, UI-R **73 tests, 4 failures**. The pasted excerpt identifies only **two specific old UI assertion failures and one H35 diagnostic assertion failure**; other failures are **not** assumed fixed. Keep earlier evidence immutable and re-run test suites before acceptance.
- No actual desktop Groq toggle, authenticated `groq.control` IPC, cloud message switching or permission change has been added; Groq remains terminal-only and opt-in. No new memory, device data or conversation content can be uploaded through this milestone.
- Python 3.11–3.12 and .NET 10 native Windows verification are still required.

## Windows validation (owner)

Run in your existing repo root; preserve untracked local backups/data and G25 evidence.

~~~powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/h39-ne1a-groq-expression-foundation

python -m unittest discover -s tests -p "test_h39ne1a*.py" -v
python -m unittest discover -s tests -p "test_h35*.py" -v
python -m unittest discover -s tests -p "test_ui_r*.py" -v
python -m scripts.run_h21_validation --mode full --deep
python -m satou.control.gesture_qa_bundle_g9 --offline

dotnet build --no-restore apps/satou-desktop/Satou.Desktop.csproj
dotnet run --no-restore --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
~~~

Manual GUI cases after all tests: Capri short right click still opens Quick Input, Satou opens ChatPanel; long right click still opens radial menu, no tool auto-exec; Capri finished answer gives one subtle attentive expression with no partial-update spam; error answer yields concerned expression; voice recording/speaking, disabled reactions, static mode, settings/modal, hidden avatar do not force animations; normal gesture F12 and mic handoff remain unaffected. Do not test Groq via GUI yet: there is intentionally no owner-approved desktop activation.

## Next steps

**NE1-B — Trusted desktop Groq control and bounded chat integration:** a clearly labelled, user-clicked UI opt-in with full privacy warning and revocation; versioned validated owner-bound IPC, no slash/text/LLM activation path, no secret leakage, no cloud memory/file/screen, strict per-turn privacy guard, session reset on character switch, explicit Qwen local fallback, and source/provider indicator. Add simulated 401/429/timeout/cancel/stale-state tests before native Windows and human acceptance. No automatic prompt routing or voice-triggered cloud access.

**NE1-C — Natural dialogue QA:** use existing Groq A/B/C public persona prompts and synthetic/owner-reviewed conversations; measure repetition, relevance, first-audio delay, character consistency and awkward follow-ups before raising initiative frequency. **NE1-D** can then connect already-available trusted expression metadata/voice status to more expressive animations without model-generated UI commands.
