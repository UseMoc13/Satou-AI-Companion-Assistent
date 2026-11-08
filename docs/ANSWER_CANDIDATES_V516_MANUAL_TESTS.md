# Satou v5.16 Phase 1 — Manual Acceptance Checklist (Windows)

Baseline from Windows log 2026-11-08:
- 45 phase-specific tests: 44 pass, 1 fail ("Apakah ...?" mistakenly parsed as a statement).
- 840 total tests: 836 pass, 1 fail, 3 skipped.
- Real Arknights Global search was consented via "YA" and generated a source-qualified answer.
- \`/answer-candidates 5\` on that banner answer returned 0 candidates. This is an **expected conservative false negative**, because the dated server-CN schedule bullets did not contain an allowed factual verb.
- \`/answer-candidates-clear\` successfully cleared the buffer.

The question bug was patched on branch
\`feature/v5-16-answer-claim-candidates\` after those logs. The fix adds one
new test, so new expected totals are **46 phase tests / 841 total**.
**These are targets pending Windows rerun, not confirmed pass counts.**

## Step 0: Update and regression

From the Satou repo folder:

\`\`\`powershell
git pull --ff-only
python -m unittest discover -s tests -p "test_answer_candidates.py" -v
python -m unittest discover -s tests -v
\`\`\`

Expected after patch: **46 tests OK** and **841 total**, possibly 3 Windows
symlink skips; no FAIL / ERROR.

## Step 1: Deterministic extractor checks without Ollama/internet

These commands use synthetic text and the pure local extractor. Run in
PowerShell or Windows cmd; no provider, database or internet required.

\`\`\`powershell
python -c "from satou.research.answer_candidates import extract_answer_candidates as f; samples=['Hollow Knight dirilis pada 2017 untuk Windows.','Apakah Hollow Knight dirilis pada 2017?','Hollow Knight mungkin dirilis pada 2017.','Python pertama kali dirilis pada tahun 1991.']; [print(repr(s),'->',f(s).candidates) for s in samples]"
\`\`\`

Expected:
- Direct dated assertions: one candidate each.
- "Apakah ...?": empty tuple.
- "mungkin ...": empty tuple.

Privacy-only synthetic check, **never insert a real password or token**:

\`\`\`powershell
python -c "from satou.research.answer_candidates import extract_answer_candidates as f; print('REJECTED' if f('Hollow Knight dirilis pada 2017. FAKE test password=NOT_A_REAL_PASSWORD') is None else 'BUG')"
\`\`\`

Expected: \`REJECTED\`.

## Step 2: Live CLI manual checks

Opt-in is required once in local \`.env\` (not committed):

\`\`\`dotenv
SATOU_ANSWER_CANDIDATES_ENABLED=true
\`\`\`

Start \`python main.py\`. Each group is an independent scenario.
Use \`!local\` for a local LLM path to avoid invoking the smart web router.

| Scenario | Input/action in Satou | Expected |
|---|---|---|
| Before any model answer | \`/answer-candidates 5\` | No active preview |
| Dated general fact | \`!local Jelaskan secara singkat kapan Python pertama kali dirilis, sertakan tahun.\` followed by \`/answer-candidates 5\` | A candidate if the model gives a sufficiently anchored declarative fact; always UNVERIFIED |
| Fast model | \`!fast Berikan ringkasan sejarah Python dengan tahun rilis.\` then preview | Origin \`fast\`, when the full response finishes |
| Multiple dated facts | \`!local Buat daftar ringkas tahun rilis Python dan Hollow Knight.\` then preview | 0–5 candidates, no duplicates; NOT a claim that those facts are verified |
| Opinion / speculation | \`!local Menurutmu, apakah Hollow Knight adalah game terbaik tahun 2017?\` then preview | Any speculative/opinion statements should be omitted; other declarative facts may still be found |
| Changing topic/answer | After one preview, ask another *new* model question | Previous response candidates no longer shown |
| Clear | \`/answer-candidates-clear\`, then preview | "Tidak ada preview" |
| Reset | New answer, then \`/reset\`, then preview | "Tidak ada preview", personal memory unaffected |
| Invalid limits | \`/answer-candidates 0\`, \`/answer-candidates 6\`, \`/answer-candidates xx\` | Rejected, no model or HTTP |
| Expiry | After completed reply, wait over 5 minutes without a new model answer, then preview | No active preview |

IMPORTANT: Qwen and Gemini responses are nondeterministic. Zero
candidates after a real reply can be a conservative false negative and
does not automatically mean a malfunction; use Step 1 for deterministic
pass/fail checks.

## Step 3: Online research is NOT auto-verification

Your earlier Arknights test used an explicitly approved Tavily query.
It is **not** necessary to spend more API quota for this manual preview.

If choosing to test that path again:
- Use \`/search-usage\` before and after.
- Only approve \`YA\` if you intend a new public search and accept its
  potential cost; otherwise cancel/deny.
- Then preview using \`/answer-candidates 5\`.
- A schedule formatted as \`Stronghold Headhunting — server CN,
  8 November–2 Desember 2026\` may produce **zero candidates**
  because the current heuristic requires a recognized factual verb.
- That case should be logged as **coverage/future enhancement**,
  not interpreted as successful evidence verification.
- The preview command by itself must not alter web usage.

## Step 4: Voice (optional)

Run \`python main.py --voice\` in the supported Windows desktop
environment. Test a completed voice utterance and an interrupted one
with ESC, observing no crashes and normal interrupt behavior.
The automated tests cover candidate buffer commit only on completed
stream; the current voice UI **does not expose** the CLI
\`/answer-candidates\` command within the same running voice process.
Launching a separate \`python main.py\` session will NOT share its
in-memory candidate preview. Do not assume a preview can be manually
inspected across processes.

## Step 5: Report template

For any unexpected behavior, collect only:
- The *synthetic/public* test sentence or request,
- the exact model reply (redact private info),
- the \`/answer-candidates\` output,
- flag enabled/disabled,
- whether the path was \`chat\`, \`fast\`, \`cloud\` or \`web\`,
- a trimmed error traceback if present,
- \`/search-usage\` counts if an online call occurred.

Do not share real secrets, personal file paths or API keys.
No PR merge until regression passes and the user approves.
