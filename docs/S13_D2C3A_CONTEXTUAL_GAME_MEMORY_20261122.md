# S13-D2C3A — Game Preferences & Grounded Conversational Clarification

Branch: \`feature/s13-d2c3-contextual-game-memory\` (base D2C2)
Status: **GitHub implementation; await Windows tests and live voice review**.
Last verified predecessor D2C2: 1445 unit tests, 2 skipped, dotnet build successful.
This change adds 23 conversational tests and replaces/extends 3 earlier
assertions: **1471 tests expected, 2 skipped**, subject to Windows verification.

## Improvements

1. Game preferences are **multi-valued**: “suka Hollow Knight” does not
   contradict “suka Arknights”. D2C1's pending generic Game record is
   preserved, but GUI review displays the deterministic final curated title
   \`Game: Arknights\`. On approval it writes that distinct label. Existing
   legacy and manually created entries are NEVER deleted or overwritten.
   Re-approving the SAME game is still blocked as a duplicate. If any
   title collision occurs (including a long truncated title), manual
   review is required.
2. Optional **conversational clarification** for short, explicit user
   statements such as “Sekarang aku lagi main Arknights.” A verified
   previous *user* statement or local, manually curated/legacy
   preference may cause one natural follow-up about the change. The
   question **never asserts** Hollow Knight is finished, disliked or
   abandoned. “Likes” is never silently promoted to “currently playing”.
3. When the user replies with a constrained, unambiguous clarification,
   Satou summarizes it and asks **“Boleh kusimpan catatan itu?”**. Bare
   “iya” does NOT authorize storage; explicit “ya simpan”, “boleh simpan”,
   “boleh disimpan”, etc. do.
4. After explicit consent only: one transactional shared Memory Library
   \`note\` named \`Aktivitas: Arknights\` and one independent local
   \`confirmed_game_activity\` provenance row are written. The event
   records source character, current game, interpreted mode, previous
   game, previous evidence type (liked/played), completion status
   explicitly given by user (if any), observation and confirmation times.
   No silently migrated legacy facts, no old game preference deletions.
5. All clarification state lives in **process RAM**, is scoped to active
   character, expires after 180 seconds, and is canceled on character
   switch or unrelated text. Prompt initiative is throttled by a 180s
   cooldown, one follow-up per completed turn, and suppressed when the
   model response already ends in a question.
6. Cloud, tools, web results, screenshots, assistant-generated text and
   command overrides cannot create these local dialogue proposals.
   Failed/cancelled model streams never commit a pending question.
   Non-availability or conflict at consent leads to a user-visible
   non-success response and no overwrite.

## Opt-in configuration

Keep memory suggestions enabled:

\`\`\`ini
SATOU_MEMORY_SUGGEST_ENABLED=true
SATOU_MEMORY_CONVERSATIONAL_ENABLED=true
SATOU_COMPANION_AUTO_CAPTURE=false
\`\`\`

\`SATOU_MEMORY_CONVERSATIONAL_ENABLED=false\` by default. This new mode
does NOT reenable the old direct-write \`COMPANION_AUTO_CAPTURE\`. It uses
only the installed local Qwen model, does not send facts to Gemini and
does not upgrade the Google billing tier. Restart the Python runtime
after editing \`.env\`.

## Test on Windows

\`\`\`powershell
git fetch origin
git switch --track origin/feature/s13-d2c3-contextual-game-memory
python -m unittest discover -s tests -p "test_conversational_game_s13_d2c3.py" -v
python -m unittest discover -s tests -p "test_memory_suggestions_s13_d2c1.py" -v
python -m unittest discover -s tests -p "test_memory_suggestions_gui_s13_d2c2.py" -v
python -m unittest discover -s tests -q
dotnet build apps/satou-desktop/Satou.Desktop.csproj
\`\`\`

Manual dialogue (use a test account/temporary dataset or a genuine
existing game memory, never invent fake personal facts in your real DB):

1. Preserve a legacy \`user.likes = Hollow Knight\` (or an existing
   \`Game\` structured note); do NOT delete it.
2. Type “Sekarang aku lagi main Arknights.” in local GUI chat. After
   a completed reply *which does not already ask a question*, Satou may
   append a grounded question about Hollow Knight. If no earlier
   grounded source exists, it should not invent one.
3. Reply “Belum tamat, cuma lagi ingin coba game lain dulu.”. Satou
   should ask “Boleh kusimpan catatan itu?” without writing anything.
4. Reply “Ya, simpan.”. Memory Library should show
   \`Aktivitas: Arknights\` with an explicit confirmed summary. The old
   Hollow Knight fact should remain unchanged.
5. In Memory Review, a separate pending \`Game: Arknights\`
   *preference* can now be approved alongside Hollow Knight (provided
   no exact same-game duplicate). **Preference is not the same as
   current playing status**, and may require a separate opt-in.
6. Try “Jangan simpan”, an unclear response, restart after an unanswered
   question, switching Satou/Capri mid-question, and canceling a voice
   stream with ESC; none should write a fact without explicit consent.
7. Check profile logs: Gemini is not involved for these local requests.
   Do not share private real-memory values or API keys in logs.

## Deliberate limits

This is **D2C3A**, not the full future multimodal/personality memory
system. Only a conservative subset of Indonesian present-game activity
phrases and clarifications is recognized. No general-purpose free-form
LLM fact extraction; no autonomous overwrites of corrected activities;
no in-GUI browsing of activity provenance yet; no cross-topic follow-up
about relationships, health, jobs or private details. The journal
records *when a detail was observed*, not a fabricated time when the
user started or finished a game.

Next: D2C3B broaden safe temporal semantics and add naturalness
evaluation, then D2D provenance/conflict lifecycle and D2E Tools palette.
