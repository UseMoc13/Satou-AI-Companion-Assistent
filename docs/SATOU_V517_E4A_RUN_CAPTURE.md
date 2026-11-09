# Satou v5.17-E4a — explicit one-case benchmark capture

This additive helper does not change E4's offline, read-only scoring/comparison commands. It addresses manual transfer of public benchmark metadata to an existing E4 scorecard.

- The default invocation only lists pending/completed cases from an allowlisted existing scorecard. No Ollama access, no writes.
- Explicit "--run --case-id" invokes local Ollama for the requested public case only, using the same pinned cross-family sampling manifest from the scorecard.
- "--show-answers" separately opts into printing the real public response to the terminal. Inspect the console before sharing; **never benchmark private chat, credentials, personal data or local knowledge**.
- "--save" separately opts into replacing existing scorecard data with status, elapsed time and response SHA-256 prefix only. No answer text, model ranking, verification verdict or human judgments are stored.
- The scorecard must already exist with a pinned digest. The helper does NOT verify the digest against the currently installed model; confirm the tag/digest from Ollama before running. Already recorded cases cannot be overwritten.
- No model download/stop, cloud, web, STT/TTS, database, router, or GPU sensor calls. One case at a time; no automatic 14-case GPU batch.
- Do not run concurrent capture processes against the same scorecard. Content is checked before replacing it, but there is no interprocess lock.

## Windows protocol

~~~powershell
cd C:\Users\William\Desktop\Satou-AI-Companion-Assistent
git fetch origin
git switch --track origin/feature/v5-17-e4a-safe-benchmark-capture
git pull --ff-only

# Existing scorecard from E4 must already be present locally:
python -m scripts.e4_run_capture --scorecard e4_review_qwen35_2b.json

# Run only the next unfinished PUBLIC fixture, show actual response and
# save machine-produced metadata while leaving all human verdicts unreviewed:
python -m scripts.e4_run_capture `
  --scorecard e4_review_qwen35_2b.json `
  --case-id fact_unknown_game `
  --run --show-answers --save

# Confirm prior fact_hollow_release and new fact_unknown_game are recorded:
python -m scripts.e4_run_capture --scorecard e4_review_qwen35_2b.json

# Focused synthetic OFFLINE tests, followed by regression:
python -m unittest discover -s tests -p "test_v517_e4a_run_capture.py" -v
python -m unittest discover -s tests -v
~~~

Future runs: select a remaining case ID from the offline listing. Human judgments are still entered separately in the existing E4 review protocol and only compared when both model scorecards contain real paired reviews.

All tests supplied with this helper use synthetic public examples and mock the provider; they do not prove factual accuracy or Windows GPU safety. No automatic recommendation of a best model is authorized.
