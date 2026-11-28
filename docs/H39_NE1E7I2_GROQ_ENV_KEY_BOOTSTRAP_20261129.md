# H39-NE1E.7I.2 — Local Groq Key Bootstrap for Explicit Synthetic Benchmark

Date: 2026-11-29
Branch: `feature/h39-ne1e7i2-groq-env-key-bootstrap`
Base: `feature/h39-ne1e7i1-groq-diagnostics-scoring-fix`
Status: CODE + TESTS COMMITTED; OWNER WINDOWS QA & LIVE FIXED-SYNTHETIC GROQ QA PENDING

## Root cause confirmed from the owner's Windows log

On H39-NE1E.7I.1, the owner confirmed:
- 23/23 focused unit tests PASS.
- Offline 60-case fixed baseline succeeds; `CLOUD_CALLS=0`.
- `python -c "import os; print(bool(os.environ.get('GROQ_API_KEY')))"` returned `False` in the PowerShell session.

The project's `.env.example` defines `GROQ_API_KEY`, and `satou/settings.py` loads the project-root `.env` with `python-dotenv`. The standalone `scripts/evaluate_groq_memory_shadow_h39ne1e7i.py` does **not** import that settings module and therefore had no `.env` loading. Thus the desktop may have a configured key even when a separate terminal benchmark cannot see it.

**No claim that Groq authentication, ZDR, or semantic quality was already verified.** There may still be separate provider/request errors after this fix.

## Implementation

- Add `_bootstrap_local_groq_key()` to the synthetic-only evaluator.
- It runs **only** after both `--live-groq` and `--consent-fixed-synthetic` and `--case` or `--group` are validated, and only when using the real provider, not injected test senders.
- Existing process `GROQ_API_KEY` wins. Otherwise parse project-root `.env` with dependency `python-dotenv`, and import **only** its Groq key into this Python process's environment; other `.env` values are not imported into `os.environ`.
- It never prints key values, paths, `.env` contents, cloud prompts or raw provider exceptions. Console shows only a closed status label `GROQ_KEY_SOURCE` with allowed values `process_environment`, `local_env_loaded`, `not_configured`, `python_dotenv_unavailable`, `local_env_unreadable`.
- The only file read by this new opt-in code is the local project `.env` configuration. It does not read memory stores, history, profile or any private user document.
- No configuration file is created; if `.env` lacks a key the original `provider_missing_api_key` failure remains fail-closed and unscored.
- Six additional focused tests ensure offline mode never reads `.env`, malformed opt-in is rejected before key access, the key loads correctly, other secrets do not become environment variables, existing process key takes priority, and mocked transport needs no key.
- No change to Groq URL, ZDR, provider request format, model, automatic memory, production desktop/assistant, screen/camera, user history or tool permissions. Still fixed 60 **synthetic** inputs, no personal text.

## Owner Windows QA

From PowerShell at repository root:

```powershell
git fetch origin
git switch --track origin/feature/h39-ne1e7i2-groq-env-key-bootstrap

python -m unittest discover -s tests -p "test_h39ne1e7i_groq_memory_shadow.py" -v
python -m scripts.evaluate_groq_memory_shadow_h39ne1e7i --diagnostics
```

Expect **29** focused tests, offline `CLOUD_CALLS=0` and unchanged baseline.

Then run **one optional real Groq request using a fixed synthetic sentence only** (not memory/personal conversations), ensuring Groq ZDR remains enabled in the correct organization:

```powershell
python -m scripts.evaluate_groq_memory_shadow_h39ne1e7i --live-groq --consent-fixed-synthetic --case a01 --diagnostics
```

Look for `GROQ_KEY_SOURCE=local_env_loaded` if `.env` has a valid-looking `GROQ_API_KEY`, or `process_environment` if it was already exported. If neither is available, `GROQ_KEY_SOURCE=not_configured` and `provider_missing_api_key`. When Groq responds, the case can be scored as `model_abstained_negative` or `false_positive`, or marked unscored for invalid response. **Do not confuse any provider failure with negative classification success.**

Keep the API key out of terminal logs, screenshots, issue reports and chat. Do not commit the private `.env` file or run `Get-Content .env` in a shared terminal.

Future milestones: 7I independently measure Groq on fixed synthetic negatives and novel positives; 7J build source-bound user consent and correction controls; only then 7K selected-memory retrieval. No real personal memory to cloud as part of 7I.2.
