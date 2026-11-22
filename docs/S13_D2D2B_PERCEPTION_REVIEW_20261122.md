# S13-D2D2B — Perception Review GUI (2026-11-22)

**Branch:** `feature/s13-d2d2b-perception-review`  
**Base:** `feature/s13-d2d2a-perception-ledger`  
**Status:** committed on GitHub. **Windows Python regression and .NET build/smoke are NOT yet verified for D2D2B.**

## Confirmed previous milestone (D2D2A)

The user verified **30/30 D2D2A tests OK**, **1,588 Python tests OK (2 skipped)**,
**.NET desktop build succeeded**, and **405 desktop smoke checks PASS**. Live
testing of `/perception-stats` confirmed:
- explicit project/student activity generated tentative
  `project_in_progress` and `academic_project`;
- explicit busy-with-project message generated `busy_recently` and
  `busy_with_project`;
- `Aku tidak sibuk lagi` dismissed the two busy impressions while
  preserving project impressions;
- some earlier live turns initially showed no perceptions until relevant
  Topic/Perception settings took effect; after runtime restart, records appeared.

The Qwen response still occasionally claimed **Aurora** was the current project
without explicit identification. **This is separate grounding behavior
from stored dialogue/legacy context**, not an inference from Perception Ledger.
No new Perception Ledger data is injected into Qwen in D2D2B.

## What D2D2B changes

**Settings → Perception Review** is added to managed Satou/Capri desktop
sessions (`python main.py --voice --avatar --character satou`).

- **Muat / Refresh Persepsi:** shows up to five current tentative,
  allowlisted impressions, each with category, evidence code,
  heuristic confidence, mention count, active days, date last
  observed and expiration.
- **Tolak Dugaan Terpilih:** user must explicitly confirm the selected
  impression. The GUI sends its fixed ID, observed date and count.
  The Python SQLite ledger checks the snapshot **atomically** and
  rejects the action when that impression changed since loading.
  The user must reload the list to review changes.
- There is **no GUI approve/promote-to-fact button**; Perception Review
  cannot modify Legacy Facts or Memory Library.
- Whole-ledger deletion is still through `/perception-clear` (requires
  explicit terminal confirmation). The GUI deliberately has no
  one-click erase-all action.
- It remains possible to inspect and dismiss **previously existing**
  impressions after turning off capture.
- Satou and Capri share the same provisional ledger. Character changes,
  busy voice, requests from an unrelated feed, invalid packet IDs,
  malformed JSON or forged values fail closed.
- GUI packets travel through the existing bounded **local JSONL bridge**
  with strict allowlists, no network, LLM action or new cloud API.

D2D2B does **not** generate a Qwen question or change voice/visual
expressions. Natural proactive questions are planned for D2D3, where
dialogue memory grounding must first be evaluated against observed
Aurora/Laravel project-confusion cases.

## Windows validation

Close Satou then:

```powershell
git fetch origin
git switch --track origin/feature/s13-d2d2b-perception-review
python -m unittest discover -s tests -p "test_perception_review_gui_s13_d2d2b.py" -v
python -m unittest discover -s tests -p "test_perception_ledger_s13_d2d2a.py" -v
python -m unittest discover -s tests -q
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke
```

D2D2B adds **13 targeted Python tests**, so **1,601 total Python tests
(2 skipped) is a target only**, not an actual Windows result. The desktop
smoke count is not expected to change from 405, but this has not been run
on this branch.

## Manual UI review

1. Keep the existing Perception Ledger enabled; restart Python after
   changing Settings. Run `python main.py --voice --avatar --character satou`.
2. Say/type `Aku lagi sibuk mengerjakan proyek.` in ordinary local chat.
3. Right-click Settings → **Perception Review** → **Muat / Refresh Persepsi**.
   You should see provisional busy/project signals with details.
4. Select `Mungkin sedang cukup sibuk`, then press
   **Tolak Dugaan Terpilih**. Confirm the dialog. That impression
   disappears after the runtime responds, while the project impression
   remains.
5. Check `/perception-stats` in a regular text-terminal session to
   inspect results. Because active sessions cannot automatically share
   in-process history, do not run two Satou processes writing to the
   same database concurrently during manual testing.
6. Try reloading while the voice model is processing: the request should
   be rejected and nothing written. Try switching Satou/Capri: review
   should require a refreshed list.
7. If you change your mind, `/perception-clear` removes all provisional
   records, but does not modify confirmed memory.

## Scope and limitations

- Heuristic confidence is **not** a probability, diagnosis or assertion
  about the user's emotional state.
- Stored evidence consists only of fixed signal codes and metadata,
  not original messages or project names. It cannot determine whether
  Python, Laravel or Aurora refer to the same project.
- D2D2B does not prevent every hallucination in Qwen's ordinary chat.
  The observed project-name conflation must be addressed as a separate
  memory-grounding improvement, not by promoting guesses into facts.
- The Python runtime and desktop build require local Windows test logs
  to confirm the new bridge and UI compile and behave as expected.
