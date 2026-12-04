# H39-B3.27b — Chat quality and truthful backend identification

## Why this stage exists

Real Windows results from H39-B3.27a: 22/22 focused tests, 227/227 H39 regression tests, 2618 H21 validation tests (2 skipped), all passed. Groq and Qwen-only routing worked on both Satou and Capri.

Human dialogue review nevertheless found the following issues:

- Satou responded to 'Aku sedang bosan...' with a generic follow-up 'Apa kabar hari ini?' instead of engaging with the user's statement.
- Capri replied to boredom with a multiple-choice topic menu rather than a natural companion reply.
- Qwen-only model-status questions were answered by the LLM, sometimes refusing to identify its backend or inventing irrelevant personal experience.
- Capri was addressed as 'Satou' in one test; the response did not clearly preserve its own active character identity.

## Design

1. For narrow, first-person questions about the current runtime model (for example 'Halo, sekarang kamu menggunakan model apa?'), a deterministic local runtime handler responds directly. No Groq or Ollama call occurs, no tool permission changes, no history mutation, and no personal context is read. The explicit `/groq-mode status` command also displays the configured model identifier for its active route.
2. Keep public, distinct Satou/Capri persona instructions under 550 characters. Speak Indonesian naturally, address the user message specifically, do not use routine follow-up questions or unsolicited menu lists. On boredom turns, use one predefined public behavioral hint; the user's actual text is **not copied into the system hint**.
3. Correct character-name mix-ups gently in the prompt; never claim device or memory access without actual tool evidence.
4. Every cloud message still passes the existing conservative Balanced Privacy filter. No screenshots, camera frames, files, memory or tool results are uploaded. No changes to voice or avatar.

**Important limitation:** prompt tuning makes desired behavior more likely but does not guarantee response quality. Human review is required. This stage does not introduce answer rewriting, forced canned small-talk replies, artificial retries, streaming or model switching by the LLM.

## PowerShell validation

~~~powershell
git fetch origin
git switch feature/s13-h39b327b-dialogue-grounding
git pull --ff-only origin feature/s13-h39b327b-dialogue-grounding
python -m unittest discover -s tests -p "test_h39b327*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m scripts.run_h21_validation --mode full --deep
~~~

## Interactive A/B test (nothing secret)

Use the valid Groq key stored locally, not in GitHub, logs, or chat:

~~~powershell
$env:SATOU_GROQ_CHAT_ENABLED="true"
python main.py --character satou
~~~

Type:

~~~text
/groq-mode on
Halo Satou.
Aku sedang bosan, temani aku ngobrol sebentar.
Halo, sekarang kamu menggunakan model apa?
/groq-mode off
Halo, sekarang kamu menggunakan model apa?
/groq-mode status
/exit
~~~

Repeat using `python main.py --character capri`, and optionally greet Capri with 'Halo Satou.' to check whether the personality corrects the name in a friendly way.

Expected backend label for exact status question is `[local-runtime-status]` (no cloud/local model call, no additional token charge). Natural plain turns should remain `[groq]` while Groq is on and `[qwen-local-manual]` after off. `/groq-mode reset` still restores legacy routing explicitly.

Check character-specific voice and empathy, continuity on short dialogues, absence of fake memory/device/tool claims, lack of repetitive empty questions, and correct runtime status. Avoid sending real secrets or personal information to Groq; text-level privacy filtering is heuristic.

## Rollback

Switch back to feature/s13-h39b327a-groq-local-mode-polish or disable SATOU_GROQ_CHAT_ENABLED. This stage makes no persistent memory format changes or new external permissions.
