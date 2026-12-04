# H39-NE1F11 — Guided Full Replay & Context Safety

Date: 2026-11-29 (Asia/Jakarta)
Branch: feature/h39-ne1f11-guided-context-replay
Base: feature/h39-ne1f10-mic-review-popup-priority
Status: **CI PASS 3/3** (Windows and Ubuntu Python 3.12 + Windows .NET 10); native owner Windows UI/audio acceptance PENDING.

Verified CI: https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46241978885

- Python Windows/Ubuntu: PASS (new replay, bounded display, privacy and legacy regression tests).
- WinForms .NET 10 Windows build: PASS.
- Social dialogue quality regression: PASS at https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46241978934.
- Tested source head: e1eb7cee8f59abdf35bfc0bb6f8514cc5c050f9b; following edits are documentation-only. CI does not verify real audio or visual placement.

## Owner findings

In H39-NE1F9, asking "Jelaskan secara lengkap" after an earlier Python explanation sometimes generated a NEW off-topic response about Hollow Knight; choosing "Penjelasan Lengkap" showed a short "Oke, aku bacakan..." confirmation INSTEAD of the original detailed explanation in the latest answer. Long technical text sometimes contained Markdown tables, inaccurate PostgreSQL SQL and cut-off sections.

Three root causes/limitations were identified:
1. The Guided exact-choice vocabulary did not recognize "jelaskan secara lengkap/dengan lengkap" and passed it into normal model routing.
2. The full Guided resolution explicitly set displayed=short acknowledgement but spoken=cached answer, hence the latest ChatPanel/bubble was not the original explanation.
3. Python and WinForms truncated display around 4,000 characters; responses longer than the original Guided cap did not start an interactive session. The model itself can also produce questionable technical claims, which is a separate factuality problem.

## Implementation

### Grounded full replay (not a new inference)

Recognize exact short choices "Jelaskan secara lengkap", "Jelaskan dengan lengkap", "Penjelasan Lengkap", "jelaskan lebih lengkap", "bacakan penjelasan lengkapnya" etc, preserving existing numbered and yes/no aliases. For a valid Guided session, full choice now displays AND speaks the same original cached answer, rather than replacing the latest answer with an "Oke" acknowledgement. ChatPanel still retains the previous turn; the replay appears as a duplicate answer in the new turn rather than rewriting history. This is intentional and source-preserving. No Groq/Qwen call, tool dispatch or memory lookup happens for the choice.

If a short context-dependent full-request phrase arrives without an active, unexpired Guided session, answer with a fixed LOCAL clarification asking which topic to continue. Do NOT send the ambiguous request to Groq/Qwen, preventing a stale unrelated topic from being invented. Both Chat and confirmed F9 use the guard, after the existing Whisper review gate. Full explicit requests with a named topic still follow the normal provider privacy routing.

### Stable full replay UI and accurate backend label

The trusted Python owner marks only a resolved full choice with a display-only guided_replay=true flag in the existing chat.result payload. ChatPanel stores this on the appropriate ChatTurn. During speaking/sync reveal, the full original remains visible; voice.partial chunks still update lip sync but do not replace the final answer. Other non-replay reveal settings remain unchanged. The marker does not originate from model text or permit a tool or network request. Guided replay/context clarification are labelled local rather than a new Qwen inference.

### Bounded long reply display

- Python MAX_GUI_RESULT_CHARS changed from 4000 to 12000 code points, with a matching in-memory Guided session cap of 12000.
- WinForms accepts up to 24000 UTF-16 code units to account for surrogate pairs; actual Python publisher remains limited to 12000 Unicode code points.
- TTS voice.partial subtitles use the same bounded 12000 cap; uncertain-Mic review preview/questions retain their existing lower 4000 cap.
- GUI is still bounded. Replies beyond 12000 code points can be truncated. A future paged/streamed long-content UI would be a separate milestone.

### Technical content readability

The existing local Qwen technical-detailed guidance now prefers paragraphs and bullets instead of unsolicited Markdown tables, and warns not to invent SQL statements or settings names. This is NOT a correctness guarantee. PostgreSQL production operations and all commands still require independent validation.

### Unchanged safety boundaries

Original Groq opt-in/strict privacy filter, tool permissions, Mic confirmation and NE1F10 modal priority, response timeouts and in-memory session TTL (240 seconds) are unchanged. No cloud request for replay and no new persistent personal data.

## Windows owner acceptance

1. Close Capri; fetch and switch to feature/h39-ne1f11-guided-context-replay; run Start-Capri-Full.cmd, and select Settings > Voice > Capri · Typed Chat Speech = guided.
2. Ask "jelaskan Python secara rinci" or "jelaskan optimasi database PostgreSQL secara rinci". A 5k–10k answer should still trigger Guided, and display beyond the former 4k bound.
3. With Guided pending, type "Jelaskan secara lengkap." The latest answer should now contain exactly the previous full explanation, not only "Oke, aku bacakan..."; its TTS should read the same text without a second Qwen/Groq call.
4. Repeat with "Penjelasan Lengkap", direct "Lengkap" button, and F9 with confirmed transcript. Test "cuplikan" then "iya".
5. If the session expires (>4 minutes), type the same ambiguous phrase. Capri should ask which topic instead of using unrelated model history.
6. Check the original Mic uncertain-transcript confirmation and Guided popup priority while using F9.
7. Inspect long technical replies and Markdown tables visually. No SQL/correctness guarantee; do not run generated database-changing commands directly in production.

## Tests

    python -m unittest discover -s tests -p "test_h39ne1f11*.py" -v
    python -m unittest discover -s tests -p "test_h39ne1f10*.py" -q
    python -m unittest discover -s tests -p "test_h39ne1f7*.py" -q
    dotnet build apps/satou-desktop/Satou.Desktop.csproj --nologo

CI: https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/workflows/h39-capri-guided-context-replay.yml

## Limits

- In Guided mode "lengkap" means replay/read the original answer, not generate an expanded answer. For a new explanation, include an explicit topic or detail to explore.
- The new turn duplicates full text in history, rather than linking the existing turn. This avoids an outdated status replacing the latest answer without changing UI data ownership.
- 12000 characters is a bounded display length, not unlimited; actual model responses may still stop sooner due to their generation budget or quota.
- The small Qwen model can hallucinate facts and commands. Voice/GUI testing and database correctness are separate.
