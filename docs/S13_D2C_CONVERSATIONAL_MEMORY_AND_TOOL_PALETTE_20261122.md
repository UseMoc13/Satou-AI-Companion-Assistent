# S13-D2C revised design — Conversational Auto-Memory + Desktop Tool Palette

Status: **architecture / acceptance plan only**. The features described below are
NOT implemented by S13-D2C1. This note records the owner's Nov 22, 2026
intent before additional changes so we do not accidentally replace it with
a manual-only memory library.

## Owner's intended experience

The companion should NOTICE relevant information in conversation, remember
with opt-in policy, and ask natural, contextual follow-up questions when a
prior detail appears to have changed. Example:

User: "Sekarang aku lagi main Arknights."
Satou: "Oh, sebelumnya kamu main Hollow Knight, kan? Kamu sudah tamat
        atau sedang ingin main game yang berbeda?"
User: "Belum tamat, cuma lagi ingin coba game lain dulu."
Satou: "Jadi Hollow Knight masih belum tamat, dan sekarang kamu sedang
        mencoba Arknights dulu. Boleh kusimpan seperti itu?"

Store only facts the user actually confirmed. "Playing Arknights now" is
a CURRENT ACTIVITY, not by itself proof that Arknights is the new favorite,
Hollow Knight is disliked, or Hollow Knight was completed. Asking about
completion/boredom does not create an answer. Do not assert a temporal claim
like "yesterday" without an evidence timestamp. A failed/ambiguous or
uncertain answer should leave the pending proposal unresolved.

### Storage modes (opt in)

- OFF: no new extraction or prompts; manual Memory Library still works.
- SUGGEST/REVIEW: automatic candidate detection, no permanent write before
  explicit user approval; candidate may be reviewed later.
- CONVERSATIONAL: automatic candidate detection and context-aware
  clarification in normal chat (including spoken replies). A new or changed
  durable personal fact is committed only when the user's confirmation is
  unambiguous. An explicit "don't remember" dismisses/suppresses the
  candidate. Optional separate highly restricted no-conflict auto-save mode
  may be evaluated later; never silently update/delete existing facts.
- Legacy SATOU_COMPANION_AUTO_CAPTURE is older direct-write behavior and
  MUST NOT be confused with the new D2C proposal flow. Migration/replacement
  requires an explicit compatibility plan and tests.

### Necessary schema beyond S13-D2C1

Separate user PERSONALLY STATED source from assistant INFERENCES.
Represent: subject, relationship, object, category, tense/validity interval,
source turn/time, confirmation status, revision/retraction, provenance and
reason. Previous activity is not the same as an active preference. Need
'currently playing game', 'past game', 'completed', 'paused' as distinct
relations. Explicitly preserve history and corrections instead of overwriting
a generic \`likes\` slot. Mark old facts superseded only if the user says
they are no longer true. Contradictory or duplicate facts pause for
clarification; no silent migration of companion_facts or managed_memory.

### State machine

OBSERVED USER TURN
 -> ELIGIBLE CANDIDATE (local only, no assistant/tool/web text)
 -> RELEVANT EXISTING FACTS (bounded; provenance-aware)
 -> [NO CONFLICT] REVIEW PENDING
 -> [POSSIBLE CHANGE] ASK CLARIFICATION (one at a time, not forced)
 -> USER REPLY (context linked by pending-dialogue ID)
 -> VALIDATE (no model-only truth; no inference from question)
 -> CONFIRM SUMMARY (explicit save / edit / reject)
 -> TRANSACTIONAL APPLY (curated memory and event history)
 -> RETRIEVAL for subsequent turns, both character scopes as applicable

If unanswered, a later unrelated turn, busy voice, ESC, restart, character
switch, or timeout should never silently approve. Test pending persistence
with strict TTL; no repeated nagging. One question maximum per conversational
turn and a configurable cooldown. Do not block ordinary help requests merely
because a memory update was detected.

### Evaluation

- "Aku lagi main Arknights": current game activity, **not** favorite.
- Existing Hollow Knight can coexist unless user explicitly replaces it.
- "Belum tamat" links to Hollow Knight ONLY while the specific clarification
  is live. Without that pending context, it must not be globally inferred.
- "Sudah bosan": user-authored reason, not model-generated.
- "Tidak, aku masih suka dua-duanya": preserve both.
- "Jangan simpan": no memory write; suppress repeated proposal.
- "Sebenarnya tadi salah dengar, maksudku Arknights": STT correction alone
  is not confirmation to modify durable memory.
- No prompting based on assistant or web text; do not relay private
  memory to cloud automatically.
- Priority: answer user's active request first; companion follow-up must
  feel conversational, not repeated or interruptive.
- Prevent memory poisoning in tool output and prompt-injection fragments.

## Desktop input and slash tool palette

Current GUI: \`apps/satou-desktop/ChatPanel.cs\`, \`SendCurrent\` explicitly
rejects messages starting with \`/\` and \`!\`. This is a safety boundary,
not just a missing UI control. A proper slash palette CANNOT simply remove
this check or forward slash commands as ordinary LLM input.

Desired minimal chat composer:

    [ Ask Satou…                            ] [Tools ▾] [Send]

Typing \`/\` at beginning of the composer (or clicking Tools) opens a
compact searchable menu. Filter choices while typing, keyboard up/down
navigate, Enter inserts, ESC closes, with tool name, description,
availability, required permission. Clicking/choosing never executes an
action. Existing suggestions include safe, allowlisted:
- /search — consented web search
- /screen find — permissioned UIA/OCR
- /screen crop — permissioned capture / OCR
- /system status — read-only system info
- /workspace files — sandbox-limited listing
- /memory review — local memory review

Some tools are unavailable in the GUI until a strict backend command
contract exists. Do NOT claim full support for existing CLI commands.
Tool catalog must come from one authoritative backend allowlist rather
than hardcoded instructions that can drift from actual permissions.

### Protocol for actual execution (future task)

A typed slash selection builds a dedicated \`tool.request\` JSON command,
not a \`chat.request\`. Backend validates tool id, exact parameters,
current character, request id, permission state, and action. Execution
requires a second explicit confirmation for sensitive screen/files/web/
PC operations; \`Enter\` choosing a suggestion is never consent. A
\`tool.result\` returns success/failure to the GUI; a tool result is
untrusted and never directly becomes an approved personal memory.
Keep existing protections for voice confirmation, stale requests,
cancellation, command injection, and active character switching.

## Roadmap order

1. S13-D2C1.1 — fix incomplete \`Aku suka bermain\` extractor regression.
2. S13-D2C2 — Memory Suggestions GUI (review pending/approve/dismiss).
3. S13-D2C3 — conversational clarification + sourced activity timeline,
   separate from automatic permanent writes.
4. S13-D2D — conflict semantics, provenance, revision quality and cooldown.
5. S13-D2E — desktop Tools button, autocomplete \`/\`, dedicated tool
   dispatch/permission UX, scoped registry and regression tests.
6. S13-D3 — emotion/expression engine consumes safe state but never obtains
   additional memory or tool permissions.

Do not advance to D3 solely because a CLI test passes; validate live
conversational multi-turn behavior and GUI permissions first.
