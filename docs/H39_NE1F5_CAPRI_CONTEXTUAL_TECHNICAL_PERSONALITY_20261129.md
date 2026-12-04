# H39-NE1F.5 — Capri Contextual Technical Personality & Voice Response

Date: 2026-11-29 (Asia/Jakarta)
Branch: `feature/h39-ne1f5-contextual-technical-personality`
Base: `feature/h39-ne1f4c-dock-response-tts-safety`
Status: **offline QA PASS Windows/Linux and .NET 10 PASS**; real owner Qwen/Supertonic content acceptance PENDING.

## Source-of-truth user QA

H39-NE1F.4C owner Windows acceptance confirmed:
- `sedang duduk di dock` produced a natural one-sentence **local** Capri acknowledgement, with marker `[H39-NE1F4C] typed Capri dock acknowledgement backend=local`.
- `jelaskan optimasi database PostgreSQL secara rinci` stayed `qwen-local-privacy` because the conservative Groq filter blocks `database`. This behavior is intentional; no private data was sent to Groq.
- With Smooth Local Long Reply OFF, 6 Supertonic chunks played. `synth=17.72s`, `playback=41.25s`, `elapsed=46.65s`, `first_audio=5.35s`, `underruns_ge_1s=0`, `peak_wait_ms=4`, `synth_vs_playback=0.43x`. Single-run data do not prove a general audio speed guarantee.
- Despite fluid TTS, the **content** of Qwen's PostgreSQL answer was still too playful, verbose and filled with odd metaphors (e.g. cars, overconfident introductions) rather than leading with actionable technical diagnostics.

## Actual root of technical-style mismatch

In `satou/core/groq_chat_gateway_h39.py`, all user text blocked by the strict privacy guard uses local `_local_fallback`. Before NE1F.5:
- Qwen always got Capri's generic public persona: `Lincah, playful, hangat, sedikit jenaka...`, plus a selected general tone.
- All local turns used fixed `num_ctx=2048`, `max_tokens=160`, `keep_alive="10m"`, whether a greeting or a request for a detailed PostgreSQL explanation.
- The TTS path then spoke the generated answer verbatim. No TTS setting can repair weak answer content.

## Implemented scope

1. **New deterministic local turn classifier** `satou/core/capri_technical_style_h39ne1f5.py`:
   - Narrow requirement: clear explanation/debug/optimization task **and** technical domain (SQL/database/PostgreSQL/Python/PHP/programming/API/security/etc.), with explicit detail markers for deep mode.
   - `technical`: instructs Capri to be direct, clear and low on emoji/flattery/jokes; fixed bounded local generation budget **192 tokens** (previously 160).
   - `technical_detailed`: stronger guidance (diagnostic-first, actionable steps, trade-offs, SQL EXPLAIN/ANALYZE/BUFFERS when appropriate, no invented benchmarks), local cap **320 tokens**.
   - Ordinary social, hobby mentions, unclassified/long/quoted/multiline inputs and Satou retain the old **160-token** local fallback behavior.
   - This does **not** claim the 4B model will always obey instructions or be fully accurate. 320 tokens remain a finite budget; lengthy multi-part reports may still require follow-up.
2. **Only the existing local Qwen branch changes**:
   - After verifying Ollama loopback `127.0.0.1:11434`, add a single FIXED PUBLIC local system hint for the selected technical mode, while passing the original exact user text in the separate user role.
   - No new LLM calls, no cloud upload, no screen/file/memory access, no tools, no altered Groq opt-in or manual-consent policy.
   - The original reply text still goes intact to ChatPanel and Supertonic; never truncate or silently summarize spoken technical content.
   - Groq persona A/B/C, normal casual talk, and Satou's separate identity/tone are unchanged.
3. **User-controlled safe switch**:
   - `SATOU_CAPRI_TECHNICAL_STYLE=adaptive|off` with default `adaptive`.
   - In **Settings → AI Models → Capri · Local Technical Personality**. Save and restart to apply. `off` keeps the previous local Qwen prompts and 160-token budget.
   - SafeEnvSettings native UI validation allows exactly `off` and `adaptive`; the switch is not a cloud or tool permission.
4. **Lightweight non-mutating synthetic diagnostic flags**:
   - `showy_opening` for overhyped intro, `offtopic_analogy` for a narrow set of unrelated metaphors, `postgres_no_diagnostic_anchor` for answers lacking a few diagnostic terms.
   - These are rough *QA indicators*, **not** proof of factual error or correctness. With Performance Logs ON, the runtime prints only fixed categories, e.g. `[H39-NE1F5] Capri local technical style=technical_detailed; qa=none`. Never logs actual prompt or answer.
   - Mode does not rewrite, block, regenerate, or postprocess a model answer.

## Testing and privacy gates

Focused synthetic/offline tests in `tests/test_h39ne1f5_contextual_technical_personality.py` cover:
- Indonesian technical and detailed prompts; excluding social, quotes, commands and long messages.
- Dynamic 160/192/320 Ollama limits, default and strict OFF, Satou isolation.
- Real _local_fallback wiring, `127.0.0.1` endpoint lock and unchanged full answer text.
- Blocked `database` text never reaches Groq, with NO local memory leakage.
- Only fixed diagnostic labels exposed; no logging of user/provider text.
- Native UI settings key and two-valued validation.

CI on Windows/Linux Python + Windows .NET:
https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/workflows/h39-capri-technical-personality.yml

No actual Groq call or Supertonic ONNX assets in CI. Do not claim better technical answers or improved TTS latency until owner acceptance.

## Automated verification — 2026-11-29

Final tested executable source commit: `fa7db16955f3a3d9235a77256bdfe5077a780f50`.

GitHub Actions: https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46230511886

| Gate | Result |
| --- | --- |
| Windows Python (NE1F5 + legacy Qwen/Groq + avatar/voice/memory) | **137/137 PASS** |
| Ubuntu Python (same groups) | **137/137 PASS** |
| Windows .NET 10 WinForms Settings build | **PASS** |
| Real Groq/Ollama API inference, live Supertonic audio, personal content export | **0 / 0 / 0** |

The first CI attempt caught a minor mismatch between an expected phrase
and the general technical hint. The implementation's fixed public wording
was clarified and the final offline Windows/Linux suite passed. Subsequent
documentation-only commits do not change tested executable code.

This outcome verifies the **routing, configuration and prompt contracts**,
not the factual correctness of Qwen 4B's future answers or its actual
audio duration on the user's Windows machine.

## One short owner validation

Close Capri, switch to the new branch and launch:
```powershell
git fetch origin
git switch --track origin/feature/h39-ne1f5-contextual-technical-personality
.\Start-Capri-Full.cmd
```

In **Settings → AI Models**, ensure `Capri · Local Technical Personality=adaptive`, Save, restart if changed.

Chat text tests:
1. `jelaskan optimasi database PostgreSQL secara rinci` — verify backend `qwen-local-privacy`, console `technical_detailed`, fewer forced jokes, and mention `EXPLAIN (ANALYZE, BUFFERS)`, query plan, indexes and trade-offs as appropriate.
2. `jelaskan Python` — verify `technical` mode; answer direct and not overly formal.
3. `aku bosan nih` — verify casual Groq dialogue and playful tone **unaffected**.
4. `sedang duduk di dock` — verify local-only acknowledgement still works.
5. Optionally turn `adaptive` OFF and repeat (1) to compare. Restore based on actual response quality.

Observe total Supertonic elapsed and `synth_vs_playback`; code does not change ONNX steps, playback speed, WAV trimming or the current Smooth Local Long Reply default OFF. **This is content improvement, not a new TTS performance tweak.**

## Next stage (only after owner audio/text acceptance)

If technical replies still prioritize personality over correctness, audit the small Qwen model's effective response budget and test a stronger, single-turn technical persona for local-only questions. Avoid automatic cloud routing of private/database questions; cloud context opt-in remains separate, and automatic memory extraction remains NO-GO.
