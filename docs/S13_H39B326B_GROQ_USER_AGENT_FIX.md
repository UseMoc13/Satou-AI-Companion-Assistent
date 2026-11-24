# H39-B3.26b — Groq HTTP 403 fix: explicit User-Agent

## Evidence

The user confirmed the same Groq account/key can make a successful PowerShell Chat Completions request to openai/gpt-oss-20b. Python urllib minimal and full requests both returned HTTP 403. Thus the GPT-OSS model itself is reachable, and differences in request metadata/transport deserve investigation before changing keys/models.

A public Groq integration report demonstrates that a Python-urllib default User-Agent can be rejected by Cloudflare (HTTP 403 / 1010), whereas a transparent application User-Agent succeeds. Reference: https://github.com/devinilabs/claude-watch/issues/2 . This is a strong hypothesis, NOT proof of the exact user's 403 cause until on-device live verification.

## Change

The existing fixed-Groq preview provider now identifies itself with User-Agent: SatouAI-Companion/0.2 (Groq-Synthetic-Preview) and includes Accept: application/json, on both request variants. It does not impersonate Chrome or other browsers. HTTPS endpoint, existing explicit live opt-in, hard-coded synthetic text, secret masking, no tool access, and all other privacy constraints are unchanged. It adds only an HTTP header correction and regression tests. **Production chat and automatic Qwen fallback remain disabled.**

## PowerShell tests

~~~powershell
git fetch origin
git switch feature/s13-h39b326b-groq-user-agent-fix
git pull --ff-only origin feature/s13-h39b326b-groq-user-agent-fix
python -m unittest discover -s tests -p "test_h39b326*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m scripts.run_h21_validation --mode full --deep
python -m scripts.preview_groq_privacy_h39
~~~

After verifying the API key is still populated in the current local PowerShell (never print it), run one optional live synthetic request:

~~~powershell
python -m scripts.preview_groq_privacy_h39 --live-groq
~~~

If that succeeds, no need to rerun the two-request diagnostic. If it still reports HTTP 403, optionally compare both request shapes:

~~~powershell
python -m scripts.diagnose_groq_http_h39 --live-groq
~~~

The diagnostic transmits at most two occurrences of the exact public synthetic fixture and can consume a few Free tier tokens. The API key must be entered only locally and must not be shared in logs. If still 403, investigate exact error class (e.g., Cloudflare edge vs structured Groq model permissions) with safe allowlisted error identifiers before further changes. Do not dump full headers/error bodies. Do not repeatedly retry while blocked.

## Acceptance

- Offline tests pass; fixed synthetic gateway and existing behavior unchanged.
- One live request succeeds with visible token usage, or a sanitized error remains for further diagnosis.
- Do NOT claim success for Groq production routing or fallback until a separate, consent-aware integration is developed and validated.
