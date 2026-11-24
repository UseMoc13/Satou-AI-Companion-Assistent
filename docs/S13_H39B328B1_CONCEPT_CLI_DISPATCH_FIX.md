# H39-B3.28b1 — Fix false 'Command tidak dikenal' after `/groq-concept on`

## Evidence from owner Windows run (2026-11-24)

Branch `feature/s13-h39b328b-explicit-public-concepts` passed:

- Offline concept catalog preview: `approved=4/4; rejected_edges=4/4`.
- New focused unit tests: `17/17`.
- All H39 unit tests: `310/310`.
- H21 FULL validation: `2701 tests, 2 skipped — OK`.
- Live: `Apa itu screenshot?` and `Bagaimana cara kerja kamera?` both returned `[groq-public-concept]` (successes=2), whereas `Apa itu screenshot di layar saya?` and the same public question after `/groq-concept off` returned `[qwen-local-privacy]`.

Only observed integration defect:

~~~text
/groq-concept on
[Satou] Public concept routing aktif...
Command tidak dikenal, ketik /help
~~~

## Root cause

`satou/core/groq_chat_gateway_h39.py` function `handle_groq_concept_command` emitted the success message and set `current.public_concept_active=True`, but forgot to **return `True`** on the successful `/groq-concept on` path. `handle_groq_command()` propagated Python `None`, causing `satou/cli.py::handle_command()` to fall through to the unknown-command branch.

## Fix

- Explicitly `return True` after printing the successful opt-in message.
- New `tests/test_h39b328b1_concept_cli_dispatch_fix.py` exercises the actual `satou.cli.handle_command` dispatcher for enable, disable, status, invalid command argument and rejected opt-in. This is a higher-level test than simply testing `handle_groq_command` in isolation.
- No changes to cloud request content, provider, privacy gate, model, command permissions, camera/screen/file access, memory, Qwen fallback, personality A/B/C or response prompts.

**Separately observed, not fixed in this patch:** the local Qwen answer to the phrase `Apa itu screenshot di layar saya?` could be understood as if it were describing a real observed screen. The AI had not captured or inspected the screen. This is a response-grounding issue, not evidence of data being sent to Groq. Future H39 should make unavailable sensory evidence explicit and audit claimed observation; do not misclassify it as a successful device tool call.

## Windows verification

~~~powershell
git fetch origin
git switch feature/s13-h39b328b1-concept-cli-dispatch-fix
git pull --ff-only origin feature/s13-h39b328b1-concept-cli-dispatch-fix

python -m unittest discover -s tests -p "test_h39b328b1*.py" -v
python -m unittest discover -s tests -p "test_h39b328b*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m scripts.run_h21_validation --mode full --deep
~~~

Optional short interactive confirmation:

~~~powershell
$env:SATOU_GROQ_CHAT_ENABLED="true"
$env:SATOU_GROQ_PUBLIC_CONCEPT_ENABLED="true"
python main.py --character satou
~~~

~~~text
/groq-mode on
/groq-concept on
/groq-concept status
/groq-concept off
/groq-mode off
/exit
~~~

Expected: exactly one success announcement after `/groq-concept on`, with **no** `Command tidak dikenal` line. This command sequence does not require sending any new chat message to Groq.

Engineering validation of this branch remains pending the owner's Windows tests. The B3.28b fixed-public-prompt route is validated separately from any future broader conceptual intent routing.
