# H39-NE1F13 — Rich Markdown Chat & Separate Natural Speech

Date: 2026-11-29 (Asia/Jakarta)
Base: feature/h39-ne1f12-technical-prose-guard
Branch: feature/h39-ne1f13-rich-markdown-speech
Status: **OWNER-ACCEPTED CHECKPOINT / CLOSED (2026-11-29)**. Native Windows 3-column table rendering confirmed by owner screenshot; Supertonic completed 8/8 chunks (46.30s playback, zero >=1s underruns). CI Windows/Ubuntu Python + .NET 10 RTF smoke 3/3 PASS, Social QA 2/2 PASS. Subjective pronunciation of every symbol and code-cell escaped-newline polish remain unverified/deferred. See [owner acceptance checkpoint](H39_NE1F13_OWNER_CHECKPOINT_20261129.md). No merge/tag/release.

## Automated QA evidence — 2026-11-29

- Rich Markdown/Speech workflow: https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46244488539
- Social conversation regression: https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46244488585
- Tested executable/test head: 3c77d2d2dc6b446480fee48d6168d57215071934. Subsequent documentation-only commits do not change the executable source.
- Synthetic tests and RTF string checks are not a substitute for confirming actual native RichTextBox table appearance, wrapping, scroll, DPI or Supertonic pronunciation on the owner's Windows machine.

## Owner evidence and goal

The owner confirmed H39-NE1F12 largely fixed unwanted tables in technical prose.
However, when explicitly requesting a Python explanation "dalam bentuk tabel",
Capri ChatPanel displayed raw Markdown pipes, separators, bold markers, and
inline HTML lists as plain text. Capri also read formatting symbols aloud
rather than speaking the information naturally.

Desired behavior:
- When the user wants a table, ChatPanel renders table cells visually.
- Spoken answer becomes clean narration, not verbatim Markdown/HTML syntax.
- Guided "Lengkap" replays the ORIGINAL visual answer while TTS receives
  a separate derived spoken representation, without a second Groq/Qwen call.
- All previously agreed local/cloud privacy and tool-consent boundaries remain.

## Architecture and changes

### 1. Native RichEdit renderer (desktop only)

New file: apps/satou-desktop/ChatMarkdownRenderer.cs

The existing ChatPanel uses one in-memory ChatTurn answer and the same
RichTextBox. Presentation-only methods render:
- GFM pipe tables (2–4 visual columns) with native RichEdit RTF row/cell
  borders and shaded headers/body using the Night City colour palette.
  Wider 5–8-column tables are rendered as labelled bullets rather than
  impossible-to-read tiny cells on a narrow ChatPanel.
- Headings, simple inline bold/italic/code, paragraphs and bulleted lists.
- Basic inline HTML list and linebreak tags are converted into text
  separators. Source HTML is never loaded/executed.
- Fenced code is displayed in monospace with its source symbols intact;
  table detection is never attempted inside fenced code.
- RTF control characters, including arbitrary untrusted model braces,
  backslashes and Unicode, are escaped before insertion; no WebView,
  JavaScript, external CSS, URLs or image loading.
- If WinForms rejects native table RTF, readable labelled bullet fallback
  preserves cell contents. ChatTurn still retains the original raw Markdown.

Rendering applies ONLY to answer surfaces, not user prompts, permission
dialogs, character events or tool wiring. All Chat navigation, RichTextBox
scrolling, and current ChatPanel ownership remain unchanged.

### 2. Natural spoken representation (Python only)

New file: satou/voice/markdown_speech_h39ne1f13.py

The formatter recognizes supported GFM pipe tables and turns rows into
spoken statements (e.g. "Nama. Python. Penulis. Guido van Rossum.")
It strips only presentation syntax, emoji remain handled by the existing
text_cleaner, removes HTML list/linebreak tags, reads link LABELS rather
than URLs, and describes fenced code as "Contoh kode tersedia di chat"
instead of pronouncing every brace or punctuation. Unknown prose stays
plain. Parsing is deterministic, bounded, and does not call an LLM.

Integration:
- satou/voice/text_cleaner.py uses the pure Markdown narration before
  existing emoji/URL/whitespace cleanup, so ordinary TTS backends get
  derived spoken text.
- satou/voice/engine.py applies the narration explicitly for the
  Supertonic/Piper token-to-TTS streaming branch, which bypasses the
  regular text_cleaner.
- For technical F9 requests, including explicitly requested tables, the
  reply is completed BEFORE streaming TTS rather than speaking raw
  model-token Markdown without being able to parse complete table rows.
- The displayed original is published unchanged before any speech
  transform. Guided choices are resolved against the same cached original.
  No second model completion is requested for "Lengkap".

ChatPanel also marks completed rich-Markdown answers for visual stability:
live TTS partial text still drives audio/lip-sync but cannot replace an
already-final formatted table with flattened spoken words while playback
is in progress.

### 3. CI and synthetic smoke

New synthetic Python QA: tests/test_h39ne1f13_markdown_speech_render.py
New standalone linked renderer smoke:
- apps/satou-markdown-render-smoke/Program.cs
- apps/satou-markdown-render-smoke/Satou.Markdown.Render.Smoke.csproj

New workflow: .github/workflows/h39-capri-rich-markdown-speech.yml
https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/workflows/h39-capri-rich-markdown-speech.yml

Tests include Markdown tables with nested HTML list tags, unicode and
RTF metacharacters, excluded code fences/escaped pipes, prose/emoji
regression, long bounded answers, Guided full narration, privacy paths,
and .NET 10 Windows desktop build plus pure RTF layout smoke.

## Windows owner acceptance checklist

1. Close Capri, fetch origin, switch to the new NE1F13 branch, launch
   Start-Capri-Full.cmd.
2. Keep Settings > Voice > Capri · Typed Chat Speech=guided.
3. Ask "jelaskan Python secara rinci dalam bentuk tabel". ChatPanel should
   show a real two-column table with header + cells, not lines full of
   vertical bars or Markdown heading/strong syntax. Inspect narrow and
   wide ChatPanel sizes and Night City theme.
4. Hover/scroll through the answer; check it remains selectable and does
   not overlap subsequent chat text or the avatar/dock.
5. Listen to Capri: "Nama. Python. Penulis. Guido van Rossum..." rather
   than pipes/asterisks/HTML tags. Table content is factual claims made
   by the original model, NOT independently verified.
6. If Guided asks, click "Lengkap" or say it via F9 (respecting uncertain
   Mic confirmation). The ChatPanel should still contain the formatted
   original table; audio should read the derived clean narration.
7. Ask "jelaskan Python secara rinci" without requesting a table. NE1F12
   still converts unwanted model Markdown tables into bulleted prose;
   this new renderer should format those bullets/heading cleanly.
8. Include a fenced code example containing a vertical bar or asterisks.
   It should remain recognizable in Chat, while TTS may announce that
   the code is available in Chat rather than spelling syntax.
9. Verify casual conversation, private technical queries, Groq opt-in,
   Satou persona, "chat_only", "smart_summary", cancel/ESC, and the
   uncertain-Mic Guided popup-priority flow remain unchanged.

Commands:
    python -m unittest discover -s tests -p "test_h39ne1f13*.py" -v
    dotnet build apps/satou-desktop/Satou.Desktop.csproj --nologo
    dotnet run --project apps/satou-markdown-render-smoke/Satou.Markdown.Render.Smoke.csproj --nologo

## Limitations / nonclaims

- The renderer is a deliberately limited Markdown/RichEdit subset, not a
  full CommonMark browser. Native RichEdit table layout and clipboard
  behavior require actual Windows owner acceptance. Wide tables fall
  back to bullets; nested arbitrary HTML is never rendered as HTML.
- A spoken full table may still take a long time: this removes symbols
  but does not generate a true semantic summary or truncate requested
  "Lengkap" content.
- The user's example claimed an out-of-date Python version as "latest".
  Formatter and renderer are NOT fact-checking. The correctness, currency,
  and production safety of the source model's claims remain separate.
- Existing privacy routing, Groq payload restrictions, tool permissions,
  on-disk history and model memory are unchanged.
- CI tests are synthetic, do not call real Groq/Qwen/Whisper/Supertonic,
  and cannot replace native visual/audio verification.
