# H38-A — Proactive Knowledge Follow-up Inbox (foundation)

**Status:** Prototype foundation committed on a separate branch; unverified on
the owner's Windows environment. There is NO automatic web search, no
background LLM worker, no Windows popup or initiated voice conversation yet.

Base branch: `feature/s13-d2d3h31-roadmap-unified-tools-evidence`, which was
a H31–H40 planning-only branch based on H30. This research foundation is
preparation for H32/H38 and must not bypass H31 typed tool/choice contracts.

## Product intent

The owner wants Satou/Capri to *sometimes* initiate conversations naturally:
- If explicitly asked "nanti kabari aku lengkapnya ya", remember the
  specific **current research claim reference**, do local review when
  permitted, and give a one-time follow-up when there is a useful result.
- Occasionally mention a **new source-supported development** in a topic
  already discussed, as an optional invitation, not an unsolicited lecture.
- Occasionally invite casual conversation based on a recurring, allowlisted
  aggregate topic. A repeated topic is NOT evidence of liking it, being
  busy, or having a personal profile fact.
- Do not repeat the same notification each chat turn, at every idle
  tick, after character switches, or after restarting the app.
- Do not fabricate "sudah diverifikasi". One source quote *entails*
  a claim at the quote level, not a guarantee of source truth.

## H38-A implemented scope

`satou/research/proactive_followup.py` contains an opt-in local
`ProactiveKnowledgeInbox` using its own SQLite file
`data/proactive_followups.db`. It stores:
- event key and ID, optional already-existing candidate claim ID,
  allowlisted neutral topic category, event kind, state;
- local evidence review status/version, readiness time, snooze time,
  and delivered acknowledgement time.

It does **NOT** store raw chats, user name, personal memory, screenshots,
credentials, search queries, web result text or verbatim source excerpts.
The existing research-queue privacy pattern is reused to refuse a watched
claim containing obvious credentials, personal email, long identifiers or
Windows personal paths. This is a conservative filter, not complete
privacy classification.

### Explicit vs optional follow-ups

| Event kind | Created only when | Ready to offer |
| --- | --- | --- |
| `requested` | Explicit user request tied to a known `claim_id` | Reviewed, current, source-linked evidence present |
| `discovery` | User opt-in calls `watch(..., requested=False)` | Reviewed, current, source-linked evidence present |
| `social` | Opt-in recurring topic summary (>=3 mentions, >=2 days) | Immediately, but only in mode `balanced` and after idle gates |

`explicit_followup_requested(text)` is a conservative phrase detector
for "nanti kabari", "beritahu nanti", etc. It rejects obvious quote,
negation and example contexts. It cannot identify which claim is
meant. The caller **must** provide an authoritative current claim ID,
never an inferred historical topic or arbitrary user text.

### Evidence readiness is deliberately conservative

`refresh_local_reviews()` checks the **existing**, previously stored
`knowledge_evidence_reviews` records. This path makes **zero**
network/LLM calls and never runs `assess_pending()` itself.

A current review is eligible only if:
- its claim is still a `candidate` in the existing ClaimStore;
- the stored claim, quote, source title and excerpt still match the
  review fingerprint;
- the source link is HTTPS and the local source freshness has not expired;
- `ReviewQualityStore.classify()` has no obvious warning; and
- the judgement is `entails` or `contradicts`.

Statuses: `source_supported`, `source_disputed`, `source_conflict`.
They are **not verified-truth statuses** and no fact is promoted from
candidate. Old `insufficient` or stale reviews do not trigger a
"completed research" message. A future UX may offer to approve a new
web search for missing evidence, but H38-A sends NO web requests.

### Suppression and cadence

The `peek()` function is a read-only preview and defaults to
`mode=off`. The caller must explicitly opt into:
- `requested`: only user-requested notices;
- `gentle`: requested plus rare discovery notices;
- `balanced`: above plus rare topic-based social invitations.

Every notice requires at least **60 seconds** of runtime inactivity,
an idle voice phase, a non-busy UI, both Assistant and Companion enabled,
and local time outside **22:00–07:59**. Fullscreen/gaming detection must
be passed as `user_busy=True` by the future UI; this module does
not inspect the OS.

The shared inbox cap is **two delivered notices per rolling 24 hours**
and **at most one unsolicited notice per rolling 24 hours**.
Requested notices are chosen before discoveries, and discoveries
before social invitations. Per-claim and per-week idempotency prevents
repeating the same item. `snooze` and `dismiss` are explicit.

A future UI will:
1. Check `peek()` during *eligible* idle periods.
2. Display a non-modal chip/toast with `Buka / Nanti / Abaikan`.
3. Call `mark_delivered()` **only once the notice was actually shown**.
4. When clicked, fetch the source-linked detail and create a short
   character-appropriate answer with traceable citations and honest
   uncertainty. A popup teaser alone is NOT proof of source truth.
5. Suppress notifications during recording, gameplay/fullscreen,
   streaming, active tasks, character switch, and quiet time.

`nudge_text()` currently provides a small, **deterministic** set of
neutral sample invitations without private names or factual claims.
It is NOT yet a fluent LLM composer. H38-C will use bounded
persona-aware generation with novelty/cooldown checks, factuality
gating, and a final structured message contract; never trust free-form
model output as an authorization command.

## Local validation (no live side effects)

From repository root on H38-A:

```powershell
python -m unittest discover -s tests -p "test_h38a_*.py" -v
python -m unittest discover -s tests -p "test_*.py" -q
```

Manual local-only preview using an **existing candidate claim ID**:

```powershell
python -m scripts.proactive_followup_h38a --status
python -m scripts.proactive_followup_h38a --watch-claim 1
# These next commands read existing reviewed sources; they do not
# call the model or start a new browser request.
python -m scripts.proactive_followup_h38a --refresh
python -m scripts.proactive_followup_h38a --preview --mode requested --character capri
```

If claim 1 is absent, the watch command refuses safely. If the claim
has no existing current Evidence Review, refresh reports zero ready
items. This is correct and must not be "fixed" by inventing scores.
`--preview` simulates idle hour 14 and NEVER marks a notice delivered.

The program changes only additive local SQLite metadata; source and
review rows remain under their prior schema. Do not upload private
`data/*.db` or `.env` files to GitHub.

## Follow-on implementation gates

**H38-B — Idle local evidence worker (opt-in):**
- Only after H32 has a stable approved research path.
- Reuse `ClaimStore.extract_pending`, `EvidenceReviewStore.assess_pending`,
  and `ReviewQualityStore` in bounded stages during idle with low
  priority and measured CPU/GPU/RAM cost. OFF by default.
- Pause at first user interaction, microphone record/playback,
  screen search, game/fullscreen, high CPU/VRAM and application exit.
- Never issue an unattended HTTP request, auto-approve an outbound
  query, upload memory, or silently persist a model-verdict as truth.
- Derive useful event readiness only after a fresh/valid review completes.

**H38-C — Windows GUI + voice/character handoff:**
- Connect the one-shot inbox to the existing WinForms event loop.
- Expose settings Off / Requested / Gentle / Balanced; quiet hours,
  cooldown and dismiss/forget controls.
- Provide source-linked summaries on click, not autonomous fabricated
  announcements. A deferred "nanti kabari" is always an opt-in
  follow-up scoped to a specific research task/claim.
- Integrate with H31 structured chat choices and slash menu, H32
  sourced answer and H39 naturalness tests. Never invoke existing
  CLI slash commands by concatenating untrusted text.
- Measure actual Windows interruptions, alert fatigue, duplicate
  delivery, latency and response quality.

**H38-D — Natural variation and preference learning (optional):**
- Distinguish social outreach, researched follow-up and new finding.
- Rotate wording without copying stale suggestions; avoid fixed
  "Hei, informasi ... sudah terverifikasi" phrasing.
- Human review of relevance/interruptions; adapt only user-approved
  preferences, not inferred emotions or sensitive traits.

### Explicit non-goals of H38-A

No asynchronous work occurs just because a file was imported.
No autonomous chat messages, WinForms popups, voice TTS, background
polling or automatic web queries are wired in this increment.
Do not report those features as completed. The 25 new tests are
synthetic local SQLite/mock regression tests; Windows acceptance pending.
