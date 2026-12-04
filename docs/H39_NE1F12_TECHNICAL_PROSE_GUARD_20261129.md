# H39-NE1F12 — Technical Prose Output Guard (Capri)

Date: 2026-11-29 (Asia/Jakarta)
Branch: feature/h39-ne1f12-technical-prose-guard
Base: feature/h39-ne1f11-guided-context-replay
Status: **GitHub Actions 3/3 PASS** (Windows/Ubuntu Python 3.12 + Windows .NET 10 desktop build); native owner Windows text/audio acceptance PENDING.

## Verified CI evidence

Run: https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46242912642

- Windows Python 3.12 formatter, F9, Guided, privacy and prior regression suites: **PASS**.
- Ubuntu Python 3.12 same selected suites: **PASS**.
- Windows .NET 10 WinForms desktop build: **PASS**.
- Additional Social Dialogue QA: https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46242912646 — **PASS**.
- Tested code/test head: 023aec1802829373ce1015c4ddc7bf983775f785. Following commits are documentation-only, not executable code changes.
- CI uses synthetic responses and mocks; it does not prove real Whisper transcription, Supertonic latency, or model factual correctness on the owner's laptop.

## Owner finding

Even after NE1F11's soft Qwen technical style update, a detailed question
("jelaskan Python secara rinci") returned an HTML-br-filled Markdown pipe
table with columns Topik / Penjelasan Singkat / Contoh/Highlight. Choosing
"Jelaskan secara lengkap" replayed the SAME unwanted table. Qwen's prose
preference in the prompt alone was not a reliable format contract.

## Implementation

Added satou/core/capri_technical_prose_h39ne1f12.py, a pure Python,
network-free, deterministic GFM pipe-table-to-bullet presentation pass:

- Apply only when the current typed Capri prompt is locally classified as
  a technical explanation by the pre-existing NE1F5 classifier.
- Do NOT transform when the user explicitly requests a table, such as
  "jelaskan Python secara rinci dalam bentuk tabel".
- Recognize only Markdown tables with a header row, at least two columns,
  a valid dash/colon divider and actual data rows.
- Preserve values from all nonempty cells without inventing facts; first
  column becomes a bulleted bold heading; other columns become nested
  labelled points. HTML <br> inside cells becomes a semicolon separator.
- Ignore fenced code blocks (including SQL/Python pipe expressions),
  escaped pipes and inline-code pipe delimiters. Non-tables and
  malformed tables remain untouched. Input scanning is length-bounded.
- No extra model call or AI "summary"; if the model makes inaccurate
  claims, those claims remain inaccurate, now in more readable formatting.

Integrated into the owner-side typed chat engine BEFORE publishing the
original result to ChatPanel, BEFORE opening the in-RAM Guided session,
and BEFORE the Supertonic TTS step:

1. Groq-active or Qwen-privacy-local typed Capri path (full answer returned).
2. Legacy Qwen-local typed Capri fallback path (assembled reply_stream answer).
   The legacy model-to-audio streaming shortcut is bypassed only for
   technical turns that require deterministic formatting, to prevent
   speaking an unformatted table before the complete reply is ready.
3. Direct F9 technical explanation after normal Whisper confirmation/tool
   gates: both Piper/Supertonic live token streams are bypassed only if
   deterministic prose formatting is required. The complete local answer
   is formatted BEFORE the matching ChatPanel result and spoken audio.

Therefore the text shown in Chat, the cached Guided answer, and the
subsequent "Lengkap" replay use the SAME formatted text. All other
Capri social replies and Satou assistant routes retain their prior
behavior. Existing Groq privacy checks, permissions, Mic confirmation,
F9 Guided selections, and cloud-consent boundaries are not changed.

## Windows owner acceptance

1. Stop Capri, fetch and checkout the new branch:
   feature/h39-ne1f12-technical-prose-guard.
2. Start .\Start-Capri-Full.cmd; keep
   Settings > Voice > Capri · Typed Chat Speech = guided.
3. Type "jelaskan Python secara rinci" several times. Regardless of
   whether Qwen emits a supported Markdown pipe table internally, it
   should appear in Chat as prose/bullets, never the unwanted Markdown
   table rows. The content itself can vary and may still be inaccurate.
4. Choose "Jelaskan secara lengkap", "Lengkap" or the matching Guided
   button. The replay should contain those same bullet sections, not
   a table or an unrelated acknowledgement, and should not invoke the
   provider a second time.
5. Ask "jelaskan Python secara rinci dalam bentuk tabel". An explicitly
   requested table should be preserved.
6. Ask "aku bosan nih" to verify social replies remain unchanged.
7. Ask for an explanation including a fenced SQL/Python code block with
   a pipe expression, or paste an explicit table request. These must not
   be converted inside code fences.
8. Ask "jelaskan Python secara rinci" with F9 (after the usual
   transcript confirmation). The native voice ChatPanel answer and audio
   should contain the same bullet version, not a Markdown table.
   Verify the low-confidence Mic review remains unchanged.
9. Check subjective Supertonic readability, first-audio latency and long
   guided replies directly on Windows. A complete-response formatting
   pass can delay first audio for technical explanations in the legacy
   streaming path; no latency improvement is claimed.

## Automated QA

New tests: tests/test_h39ne1f12_technical_prose_guard.py.
CI workflow:
https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/workflows/h39-capri-technical-prose-guard.yml

Checks:
- Representative Python Markdown table with <br> cells and labels
- Explicit table requests and nontechnical/Satou opt-out
- Fenced code, inline-code pipes, escaped pipes and malformed tables
- Formatter idempotence and bounded input handling
- One-shot typed Capri Groq/Qwen route publishing the same formatted
  answer to Chat and Guided; local legacy route and TTS parity
- Confirmed F9 technical answer with live streaming enabled: waits for the
  complete answer, formats once, and shares it with voice ChatPanel and TTS
- Regression suites NE1F5–NE1F11, Groq privacy, voice playback and
  Windows .NET 10 desktop build

Commands:
    python -m unittest discover -s tests -p "test_h39ne1f12*.py" -v
    python -m unittest discover -s tests -p "test_h39ne1f11*.py" -q
    dotnet build apps/satou-desktop/Satou.Desktop.csproj --nologo

## Explicit limitations

- The guard is scoped to recognized technical explanation turns and
  supported Markdown pipe tables; free-form HTML tables, ASCII art tables,
  or unrecognized intents may still pass through unchanged.
- It makes formatting predictable but cannot correct hallucinated
  Python versions, invented PostgreSQL settings, stale factual details,
  or unsafe database commands. Never run unverified generated SQL in
  production. A separate factuality/source-grounding milestone is needed.
- The transformation is not semantic summarization and cannot recover
  model text truncated by its own generation token budget.
- All automated tests are synthetic; owner Windows voice and visual
  acceptance remains pending.
