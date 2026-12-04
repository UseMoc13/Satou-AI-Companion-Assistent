# H39-B3.27a — Groq Off Means Qwen-Only, and Social Prompt Polish

## Motivation from live H39-B3.27 validation

- 14/14 B3.27 tests; 219/219 H39; H21 full 2610 tests (2 skipped), all tests passed.
- Groq live character dialogue is functional; privacy fallback successfully routed a screenshot-related question to `qwen-local-privacy`.
- The previous `/groq-mode off` returned to the legacy `gemma3:4b` model, which violates the user's chosen Groq primary -> Qwen3.5 4B local architecture.
- Groq responses tended to be over-formal and ask repetitive follow-up questions; the short PUBLIC character prompt now explicitly prioritizes responsive, nonrepetitive social replies. This must be judged in a live A/B; no quality claim yet.

## Exact opt-in terminal semantics

- `/groq-mode on`: enable Groq remote chat for eligible typed plain-text turns, after opt-in env flag and valid API key format. Existing cloud history is cleared. **Cloud messages leave your device.**
- `/groq-mode off`: immediately disable Groq, clear its in-process history and switch **only ordinary typed turns** to local Qwen3.5 4B (`qwen-local-manual`). It does not activate CPU-only Gemma. No cloud requests are made in local-only mode.
- `/groq-mode reset`: clear Groq session and return to original legacy routing (which on some installations can use `gemma3:4b`). Use this ONLY when the legacy route is desired.
- `/groq-mode status`: shows `route=groq`, `route=qwen-only`, or `route=legacy` and counts; no prompts or credentials printed.
- A trusted `/dual-mode assistant` or `/dual-mode companion` after Groq-off can supersede Qwen-only mode. It is never inferred from dialogue/model output.
- All of the above are terminal-text opt-in only, not voice, avatar, memory, files, screen, or camera; existing tool permission boundaries remain untouched.
- `!local`, `!fast`, `!cloud` are legacy explicit overrides and do NOT follow this opt-in route. Avoid accidental legacy model use during benchmarks.
- The conservative privacy gate still sends generic screenshot concept questions to local Qwen. This overblocking is intentional until we can distinguish tool/sensor intent reliably.

## PowerShell verification

~~~powershell
git fetch origin
git switch feature/s13-h39b327a-groq-local-mode-polish
git pull --ff-only origin feature/s13-h39b327a-groq-local-mode-polish
python -m unittest discover -s tests -p "test_h39b327*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m scripts.run_h21_validation --mode full --deep

# The GROQ_API_KEY value must already be set locally; never print or share it
$env:SATOU_GROQ_CHAT_ENABLED="true"
python main.py --character satou
~~~

Within Satou terminal:

~~~text
/groq-mode on
Halo Satou.
Aku sedang bosan, temani aku ngobrol sebentar.
/groq-mode off
/groq-mode status
Halo, ini sesi Qwen lokal.
/groq-mode reset
/groq-mode status
/exit
~~~

Check the labels `[groq]`, `[qwen-local-manual]`; do not send real secrets or private identity information in Groq chat. Repeat for Capri if desired.

## Next

- Character/personality human quality review, independent Satou/Capri test sessions.
- Better task-vs-concept privacy differentiation without sending local screen/camera/file payloads.
- More complete rate-limit handling using Retry-After and daily quota estimation.
- Voice/GUI and long-term memory must wait for an explicit local privacy consent bridge.

Mock/unit tests are not a claim of live success; real confirmation requires on-device logs.
