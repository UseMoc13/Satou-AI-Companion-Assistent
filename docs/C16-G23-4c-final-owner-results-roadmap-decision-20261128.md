# G23.4c owner final test — evidence and roadmap decision

Date: 2026-11-28
Branch: `feature/c16-g23-4c-final-integrity-winsta-audit`
Source: owner-provided console file `Pasted text(20261128-034843).txt`.
Status: owner Windows acceptance **passed**, owner native integrity audit **inconclusive**. No native pointer compatibility fix is established; mouse-universal exploration is parked per agreed decision boundary.

## Owner automated Windows acceptance

- New G23.4c synthetic security: **27/27 PASS**
- G23.4b focus / desktop: **26/26 PASS**
- G23.4a movement evidence: **21/21 PASS**
- G23.4 isolated movement: **12/12 PASS**
- Voice bridge: **9/9 PASS**
- Full G9 offline gesture: **1286/1286 PASS** (`camera=OFF; cursor_moves=0; cloud=OFF`)
- `.NET Satou.Desktop`: build succeeded, **one known CS0649 warning**, no errors
- Avatar smoke: **908/908 PASS** (failures=0)
- These regression results don't establish that Discord, Steam or Ollama accept pointer movement.

## Three owner native G23.4c audit runs

Each of the three logged runs yielded **identical** fixed output:

```text
[G23.4c] self_il=medium target_il=unknown relation=unknown self_elevated=no target_elevated=unknown station_write=available desktop=same focus=stable verdict=inconclusive
```

Observed, supported claims:
- The diagnostic Python process was **medium integrity**, not elevated.
- A **new** process window-station handle requesting WINSTA_WRITEATTRIBUTES could be opened (`station_write=available`); this does NOT prove the original existing window-station handle's effective rights.
- Focus sampled stable and thread / input desktop names matched in the time window checked.
- **All three** target process security token results were `unknown`, including integrity and elevation. This could reflect inability to open a process/token or a native inspection issue. It does **NOT** mean the target is High, Medium, protected, or that UIPI did/did not block input. The output does not name each target app, so app identity remains owner-provided rather than machine-logged.
- No measurable privilege mismatch or station denial was found. There is no affirmative evidence for an actionable configuration correction.
- The user agreed that this is the final bounded effort absent a concrete lead; verdict `inconclusive` is therefore a **no-go for further speculative injection**, not proof the universal mouse is impossible.

## Prior physical evidence motivating the stop

- G23.4a: two owner-confirmed stable Discord runs had `SetCursorPos send_failed error=no_extended_error point=origin/origin` and `SendInput readback_mismatch error=none point=origin/origin`, both `ClipCursor full/full`.
- G23.4b: 3 same-result iterations with `focus=stable input_desktop=same station=present`. The probe did not store HWND or app title.
- Owner-reported gesture success in Firefox, Chrome, Edge, WhatsApp and LINE; failure in Discord, Steam and Ollama on their current setup.
- Fullscreen is not an adequate single causal explanation. Other vendor libraries such as PyDirectInput primarily invoke the already-tested Win32 SendInput API for mouse movement and are not guaranteed fixes.
- No test has proven Discord actively or deliberately blocks movement. This investigation was primarily about *pointer movement confirmation*, not complete click/scroll support or every possible Windows architecture.

## Decision and next project direction

1. **Close/pause G23 cross-app generic mouse compatibility work** with status `NOT ACCEPTED for universal pointer` and `NO VERIFIED ROOT CAUSE`. Do not imply a confirmed UIPI denial; not all unknowns were resolved.
2. **Preserve working cursor** for known-compatible apps; preserve emergency F12, stop/release safety, per-session consent, mapping, camera and privacy guards. No global conversion of input backend to SendInput, no broad admin elevation, no driver emulation, no DLL injection or protected-app bypass.
3. **Advance gesture-to-explicit-actions roadmap** using existing Satou/Capri tool permissions, such as local microphone toggling, avatar actions, authorized app commands/shortcuts and supported Windows UI Automation. Each tool action must require appropriate user consent, and retain dedicated failure handling.
4. Treat further generic pointer work as a *new research initiative only if concrete, independently corroborated evidence* identifies an authorized safe fix. Preserve these G23.4[a-c] results as baseline.
5. **Do not merge experimental probe as a live cursor fix.** Store diagnostics/docs on the feature branch until next integration review.

Source repository docs:
- `docs/C16-G23-4a-owner-physical-results-20261128.md`
- `docs/C16-G23-4b-final-foreground-desktop-audit.md`
- `docs/C16-G23-4c-final-integrity-station-audit.md`
