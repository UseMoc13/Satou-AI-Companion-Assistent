# S13-D2A.1 — Grounded dialogue recall and compatibility hotfix

Owner D2A: 15 focused tests passed, WinForms build 5.4s, 386 desktop smoke
checks passed. Full 1334 discovered failed three legacy mock assertions
because local _save_stream_turn calls added backend='chat'. Restore the
original two positional arguments for local/direct streaming saves; only
cloud requires its explicit backend marker to prevent persistent writes.
Existing tests unchanged.

Manual test: with persistence disabled, restart recall failed as expected.
After enabling, both Memory previews contained the appropriate user code
phrase, but LLM responses incorrectly denied access to previous context.
Satou even mentioned "apel hijau" while denying memory. This establishes
storage and suggests a grounding problem; exact real provider input was
not captured in owner logs.

## Changes
- Managed ordinary recall questions with clear "kamu masih ingat..." /
  "do you remember..." intent and at least two topic words can match
  previous user-authored dialogue. Require two overlapping topic words
  and at least half the requested topic words. Rank by overlap, then
  recency. Return a quotation of the matching user's message, not an
  inferred fact, from current character's last 24 active messages.
  Assistant output, prior questions, sensitive-keyword matches and
  command-like messages cannot serve as direct evidence. No new facts
  extracted. No matching evidence or ambiguous language falls through to
  normal LLM processing. Existing deterministic structured fact recall
  and identity routes retain priority.
- The mechanism also works in the same session with persistence off;
  persistence controls restart retention, not ordinary live context.
  No special hardcoded apple/orange values in production code.
- Managed local chat prompts include concise factual metadata about
  the history actually supplied and guidance to use previous user
  messages. Do not interpret assistant messages as verified facts or
  assert that the application has no memory. Current query unchanged.
  Legacy and cloud prompt guidance unchanged.
- Profile output records restored turn counts, number of dialogue
  messages supplied to LLM, and grounded recall route without printing
  memory content. Existing storage, GUI, permissions, model and voice
  unchanged. Clear/disable behavior retained.

## Windows validation

On existing feature/s13-d2a-persistent-context branch:
```powershell
git pull origin feature/s13-d2a-persistent-context
python -m unittest discover -s tests -p "test_dialogue_recall_s13_d2a_1.py" -v
python -m unittest discover -s tests -p "test_voice_concise_s6b.py" -v
python -m unittest discover -s tests -p "test_voice_natural_response_s6g3.py" -v
python -m unittest discover -s tests -q
python main.py --voice --avatar --choose-character
```

11 new tests; expected 1345 discovered, including two existing skips.
No WinForms changes; reuse D2A build. Windows tests pending.

Existing persisted records should remain intact. Ask both characters
the original recall question after restart; compare quoted evidence
and the Memory preview. Try a different subject (e.g. "Jadwal latihan
hari Rabu sore." followed after restart by "Apakah kamu ingat jadwal
latihan sebelumnya?"). Check general followups still use the LLM.
Clear contexts and repeat with new test values. Check terminal profile
counts and direct recall marker. Model-driven fallback is not guaranteed
to answer correctly; broader semantic recall and structured experience
management belong to D2B. No claim of Windows pass until owner tests.
