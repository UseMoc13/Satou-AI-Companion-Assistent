# S13-D2D1 — Privacy reply / false-save-claim hotfix (2026-11-22)

Status: **committed to branch; Windows regression pending**.

## User-provided real reproduction

In a Satou text terminal session, these turns produced correct Topic
Engagement counters (Proyek 2, Perkuliahan 1, Pemrograman 2):

```text
Aku sedang mengerjakan proyek Python untuk kuliah.
Aku sedang memperbaiki bug Laravel pada proyekku.
Aku sedang mengerjakan proyek Python, tapi jangan diingat.
```

Counters did **not** increase for the third message: D2D1 storage veto worked.

But Qwen3.5 4B then answered that the information was already saved
and treated Laravel / Aurora / Python as one ongoing university project,
including an unjustified "only one project" assumption. That message
was **unverified model output**, not proof of a newly committed memory
record. It was wrong and misleading.

## Cause

Existing `no_memory_requested()` suppressed durable writes to
Character Memory, Memory Suggestions, Legacy Facts, interaction logs
and D2D1 topic counts. However, ordinary requests still reached Qwen
with retrieved memories and past dialogue. A no-save instruction was
therefore incorrectly handled as a question for the language model,
which hallucinated a successful save and project associations.
Additionally, this turn was appended to the *RAM session history*
even though it was excluded from durable storage.

## Fixes

- A **plain statement with an explicit veto** now gets a short
  acknowledgment **directly from local deterministic code**, without
  consulting Qwen, memory retrieval, or previous character dialogue.
  It is shown in chat/voice but is not added to session history,
  Topic Engagement, Character Memory, memory suggestions, or logs.
- If the same message contains an **actual technical question or task**,
  Qwen is still allowed to respond. For that one turn its prompt is
  **isolated from old facts and conversation history**, with strict
  instructions to avoid unverified project associations and not claim
  successful memory writes. A post-generation guard replaces any
  affirmative fabricated saved-memory claim with a safe fallback.
  The response is not persisted or counted.
- Streaming voice responses to such requests are **buffered before
  being yielded** so a false claim is not spoken before validation.
  This may increase first-audio latency *for privacy turns only*.
  Regular streaming behavior is unchanged.
- A no-save veto during an active game clarification continues to
  cancel the pending activity as before; it cannot be approved later.
  The no-save turn also no longer enters RAM dialogue history.
- General persona guidance warns that an unnamed project in the
  current turn does not establish an identity with an old, named project
  in memory, and that "only project" claims need explicit user evidence.
- **No existing stored memory, project record, or prior conversation
  entry is silently deleted, edited or reclassified.** The change
  blocks new writes for veto turns; older chat entries are untouched.

**Scope caveat:** A chat UI can still display the visible message.
The memory guard governs new persistent/summarized data and the
assistant's in-process history, not screenshots, terminal scrollback,
previously saved conversations, backups, or other external copies.
Regex-based output guards cover known saved-memory claims, not every
possible invented detail. This remains a narrow reliability patch,
not completion of the future Perception Memory stage.

## Windows tests

Stay on the current `feature/s13-d2d1-topic-engagement-tracker` branch:

```powershell
git pull --ff-only origin feature/s13-d2d1-topic-engagement-tracker

python -m unittest discover -s tests -p "test_privacy_ack_s13_d2d1.py" -v
python -m unittest discover -s tests -p "test_natural_auto_memory_s13_d2c3b.py" -v
python -m unittest discover -s tests -p "test_topic_engagement_s13_d2d1.py" -v
python -m unittest discover -s tests -q
```

Previous verified suite: **1,545 tests, OK (2 skipped)**.
This patch adds **13 focused tests**, for an expected
**1,558 tests (2 skipped)** when no other tests are added.
That is a test count target, not verified Windows result.

Manual replay:
1. Activate Topic Awareness and restart if not already enabled.
2. Run normal chats about project Python and Laravel; topic counters
   rise as before.
3. Say `Aku sedang mengerjakan proyek Python, tapi jangan diingat.`.
   Satou should say it will **not add a new memory**. It must not
   claim the fact was already saved or assert an Aurora/Laravel link.
   The topic counters should not increase.
4. Ask `Bagaimana cara debug Laravel? Tapi jangan diingat.`. The
   request should still be answered using the current message only.
   There is no automatic new Character Memory/history write.
5. This does not prove *old* hallucinated or unrelated records were
   deleted; review existing Memory Library / Character Memory separately.

## Later milestones

D2D2 will add tentative perception hypotheses and explicit evidence
without treating topic frequency as liking or a proven relationship
between projects. D2D3 may add natural low-frequency clarification,
but must preserve these opt-out and source-grounding protections.
