# Capri Avatar Control Engine (ACE) — roadmap agreed 2026-12-02

Owner agreed to expand avatar commands, Body poses, Floating Face expression/illusion control, Possessed Mode direct transfer and window control, and animated mass window actions before AIE-07. Baseline AIE-06 accepted at 83300892, 2377/2377; documented baseline 4f1517bb1ee40a1e1fefad0c60ad3cf16c1edce7. ACE implementation remains isolated on feature branches until owner acceptance.

| Milestone | Scope |
|---|---|
| ACE-01 | Avatar Command Foundation: local catalog, explicit natural intent, slash/chat/voice after review, mode guard, manual consent, Settings and preview |
| ACE-02 | Advanced Body Control: targeted movement/perch, duration, repeat, bounded action sequence |
| ACE-03 | Floating Face Expansion: eye/mouth controls, expressions, multi eye, digital accessories, morph/fragment/scan/dissolve/echo and presets; fixed anchor invariant |
| ACE-04A | Possession Command & Target Selection: exact app/active window/context resolution, ambiguity handling |
| ACE-04B | Window Transfer Engine: direct transfer while possessed, previous target, visual travel, fallback |
| ACE-04C | Physical Window Control: explicit move/resize/maximize/minimize/restore/snap/monitor/focus using CIAE authority |
| ACE-04D | Possessed Window Reaction: geometry and focus changes, cursor proximity, resize, minimize, close recovery |
| ACE-04E | Possessed Mischief: shake, dodge, breathing, heartbeat, glitch, visual-only default |
| ACE-04F | Autonomous Possession: follow active, random authorized transfer, patrol, task-based transfer; default OFF |
| ACE-04G | Advanced Visual & Physics: multi-eye, corruption, surveillance eye (no camera), living window, ghost and bounded visual physics; real movement separately opt-in |
| ACE-04H | Mass Window Interaction & Animation: verified sequential close/minimize/restore/maximize, exclusions, sequential possession/clone/digital wave/domino/collapse/sweep, stop and partial reporting |
| ACE-04I | Window Layout & Undo: grid/cascade/split/stack/monitor transfer; reversible geometry snapshots and identity checks |
| ACE-04J | Advanced Possessed Customization & Final QA: per-effect preferences, permission separation, preview, lifecycle/checkpoint |
| ACE-05 | Avatar Action Intelligence: multi-step planner, contextual target, capability registry, completion verification and priorities |
| ACE-06 | Customization & Preview: categories, palette, favorites, shortcuts, optional gesture bindings and choreography presets |
| ACE-07 | Final QA & Checkpoint, cross-feature regression and consolidated release candidate |

## Non-negotiable design constraints
- Fixed standalone Floating Face anchor; only detached visual projections may move. Explicit mode switch/possession is separate.
- Local avatar command dispatch does not grant desktop/CIAE/cloud tools. Model can eventually propose structured actions but cannot grant permissions or manufacture results. Voice is reviewed by human F8.
- Window mutation uses separately approved CIAE path; automatic physical/window transfer default OFF; explicit per-window identity checks, exclude system/Capri windows, stop on manual takeover. No screenshots or content needed for geometric overlays.
- Mass close requires one explicit confirmation for a frozen list of eligible windows (including exclusions). Use normal close, never force kill or automatically discard unsaved changes. If save prompt/unsaved state is unknown, stop or skip safely, report partial. Restore minimized windows differs from reopening closed apps; closed documents/session not guaranteed recoverable.
- Every sequential step waits for verified completion or bounded timeout. Animation never proves success. Preserve user changes during undo; no automatic restore over new user movement.
- Settings grouped by category, direct previews, saved checkpoints/docs, owner Windows QA before each acceptance.
- After ACE-07 resume AIE-07 Task Reaction, AIE-08 Music Interaction, AIE-09 Startup & Proactive Dialogue, AIE Final QA, then Visual Effect Engine / Sound Effect Engine / Emotional Voice / Personality & Memory.

ACE-01 candidate adds 22 commands, 53 exact aliases, local session consent default OFF, read-only help/status, F8-reviewed voice IPC with bounded queue, shared Settings/radial/chat dispatcher. No arbitrary target resolution, sequence, mass operations, new face expressions, or physical window controls yet.


## ACE-01A accepted / ACE-02 candidate — 2026-12-02
All six UI retests PASS at a176610e, exact checkpoint checkpoint/ace-01a-ui-owner-pass-20261202. Full ACE-01 command QA remains combined with ACE-02. Owner requested persistent avatar permission default ON until manually disabled; local preference now persists. ACE-02 implements bounded Body sequence, repeat hop, timed dance/sleep, verified native walk/teleport/transient progress, selected foreground ledge and safe cursor target, activity cancellation and Settings previews. 36 new managed checks target 2465; 9 combined Python test methods pending Windows QA. Named application resolution, arbitrary coordinate movement and cross-mode sequencing not yet implemented. See CAPRI_ACE_02_20261202.md. Next ACE-03 after owner acceptance.


## ACE-02 accepted / ACE-03 candidate — 2026-12-02
ACE-02 full owner acceptance: 2465/2465 managed, Python 9/9, M01–M08 PASS, Windows build/startup PASS at 8406b739; checkpoint/ace-02-2465-owner-pass-20261202. Combined ACE-01 runtime acceptance complete. ACE-03 adds 27 standalone Face actions/42 aliases, local chat/slash/reviewed voice and Settings preview, timed exact layer cache, expression/gaze/blink/wink, multi eye, scan/fragment/dissolve/echo/morph/expansion and contextual symbols, fixed anchor and base restoration. 56 managed checks target 2521 and 13 combined Python test methods pending owner native QA. No new custom preset persistence, arbitrary duration, detached clone command, or Possessed window control in this milestone. See CAPRI_ACE_03_20261202.md. Next ACE-04A.


## ACE-03 accepted / ACE-04A candidate — 2026-12-02
ACE-03 full owner acceptance 2521/2521 managed, Python 13/13, M01–M08 PASS, Windows build/startup PASS at 99653836; checkpoint/ace-03-2521-owner-pass-20261202. ACE-04A implements named process/numbered snapshot target resolution from Body or Face, existing foreground picker, guarded pending transform and attach, local chat/slash/reviewed voice/Settings, ambiguity and identity revalidation. 34 managed checks target 2555 and 17 combined Python methods pending native QA. No title/content reading or app activation, no direct attached transfer, physical window mutation or mass control. See CAPRI_ACE_04A_20261202.md. Next ACE-04B.


## ACE-04A functional PASS / ACE-04A1 dialogue repair candidate — 2026-12-02
Owner M01–M08 PASS, 2555 managed, 17 Python, Windows build/startup at 6fb1981e; exact checkpoint/ace-04a-2555-owner-pass-with-ux-notes-20261202. Owner reported unique Firefox ambiguity, unrelated options, bare number misrouted to Groq, and requested more natural pose/mode/possession commands and responses. Insert ACE-04A1 before ACE-04B: bounded expanded enumeration, separate unique/incomplete/multiple resolution, match-only contextual list with 60s expiry and bare chat number selection, 119 extra local phrase aliases (Python/C# parity), reviewed voice explicit numbered choice, natural status receipts and verified named attachment/cancellation update. 38 managed checks target 2593, 21 Python tests combined. Native QA pending. Unrestricted semantic recognition and TTS local receipts not included; evaluate structured intent fallback at ACE-05. Direct transfer remains next after repair acceptance.


## ACE-04A1 build PASS / ACE-04A2 current-window control candidate — 2026-12-02
Owner 2593 managed/21 Python/build/startup PASS at 77de1f4e, checkpoint/ace-04a1-2593-build-pass-context-notes-20261202, natural attachment verified in example but concise possession and implicit window verbs fall through model. ACE-04A2 pulls forward scoped maximize/minimize/restore/close for currently possessed HWND, separate persisted permission default OFF, close confirmation, exact app matching with limited typo aliases, observed native state, local chat/explicit reviewed voice/slash/settings. Narrow native path is separate from generic CIAE; no new CIAE grant or cloud authority; advanced CIAE integration remains ACE-04C. 37 managed checks target 2630 and 25 Python methods total, native QA pending. Minimize/close keep existing release to Face. No direct transfer, arbitrary model semantics, mass actions, or bare voice context yet. Next ACE-04B after acceptance. See CAPRI_ACE_04A2_20261202.md.


## ACE-04A2 functional evidence / ACE-04A3 audio candidate — 2026-12-02
2630 managed/25 Python/build/startup PASS at fd191b78, checkpoint/ace-04a2-2630-owner-pass-audio-notes-20261202. Owner verified scoped window controls and requested spoken reusable feedback. ACE-04A3 adds 19 fixed local cue IDs, verified terminal response speech, existing Supertonic cache fingerprint and cancellable owner worker; 18 additional managed checks target 2648 and 29 Python methods total. Existing CIAE speech unchanged; no arbitrary text cached, no new permission. Busy audio may be skipped; native audio QA pending. Known typo outside possession clarifies rather than providing force-kill advice. See CAPRI_ACE_04A3_20261202.md. Next ACE-04B.


## ACE-04A3 accepted / ACE-04A4 Audio Bank candidate — 2026-12-02
Owner M01–M06 PASS, 2648/2648 managed, 29/29 Python, Windows build/startup PASS at 164ee4d4; checkpoint/ace-04a3-2648-owner-pass-20261202. Attached cue first playback observed 6581 ms MISS vs 35 ms HIT. Owner requests settings to listen to and delete damaged cache for regeneration. ACE-04A4 inserts local Audio Bank review before ACE-04B: ACE/CIAE WAV listing, preview through existing VoiceEngine, confirmed per-file deletion, immediate regenerate for current recognized fingerprints, next-use regeneration, invalid WAV diagnostic. Older hashes without a current match remain unlabeled; no arbitrary path, no cloud, no transcript cache. Candidate Windows QA and automated execution pending. See CAPRI_ACE_04A4_20261202.md.


## ACE-04A4 automated PASS / ACE-04B transfer candidate — 2026-12-02
Owner log at a8667abe: 2648/2648 managed, 34/34 Python, Windows build/startup PASS; manual audio bank QA not reported. Checkpoint/ace-04a4-2648-build-pass-manual-pending-20261202. Owner requested continuation. ACE-04B candidate supports direct named/indexed possession transfer and session-local previous target with existing travel/dissolve/reveal pipeline, retaining standalone anchor. Wait for exposed target without mutating Windows or releasing source prematurely; revalidate source/target identities, no queued success audio. Existing finite attached cue reused. No auto transfer, foreground transfer picker, activation, geometry changes or new grants. Native QA pending for both milestones. 12 new managed assertions target 2660 and 3 Python methods target 37. See CAPRI_ACE_04B_20261202.md. Next ACE-04C after native review.


## ACE-04B1 compile hotfix
Owner log at 1d741c4f: Python 37/37 PASS; .NET smoke and desktop build blocked by CS0136 in TryParse (duplicate local app), startup not launched. Renamed transfer-block local to transferApp; no semantic change. Existing CS0649 warning unchanged. Native rebuild and manual QA pending; targets 2660 managed and 37 Python remain unchanged.


## ACE-04B1 build PASS / ACE-04C1 geometry candidate — 2026-12-02
Owner log at a7efa892: 2660/2660 managed, 37/37 Python, Windows build/startup PASS. Cached attached and close speech observed, transfer and Audio Bank manual checklist not complete. Owner requested continuation. ACE-04C1 extends existing separately approved local possessed-window path, not CIAE authority: bounded move 100 px, geometric half-screen snap, center, size 320–3840 by 240–2160 within current work area; normal windows only, no foreground activation, raw bounds verification, generic cached success cue. No automatic restore, monitor transfer or shared CIAE input-lock integration yet. Next ACE-04C2 after review. Target 2675 managed/41 Python, unexecuted. See CAPRI_ACE_04C1_20261202.md.


## ACE-04C1.1 — Command UX & voice feedback candidate
Owner reported ACE-04C1 successful (2675 managed, 41 Python, build/startup PASS). Insert UX batch before C2: Capri-prefix natural command suggestions in main ChatPanel, bounded local aliases from existing avatar catalogs and curated examples for possession/window/CIAE. Click/Tab fills only; Enter sends draft normally. Compact editor hides transcript/header, preserves draft/history; restores for history/tool approval/voice review. Existing legacy syntax remains accepted; global mandatory prefix and comprehensive CIAE catalog deferred pending routing audit. Generic finite cached avatar acknowledgement/info/stop cues, delayed until avatar animation owner idle; existing window/possession result path unchanged. 23 cues, 14 new assertions target 2689 managed, 41 Python. Native QA pending. See CAPRI_ACE_04C1_1_20261202.md.


## ACE-04C1.1A compact and catalog UX correction
Owner retest 59f7c778: 2689 managed/41 Python PASS, build/startup PASS, manual UX PARTIAL. Owned nonactivating suggestion popup independent of editor layout, below/above placement, diverse scrollable catalog on Capri prefix, token search and aliases. Compact drag grip and horizontal resize, separate session width, fixed one-row height. Existing slash/permission paths retained; no router change. 10 new assertions target 2699, Python 41. Native QA pending. Next unified router after acceptance.


## ACE-04C1.1B selection hotfix
Owner retest d70bf428: 2699 managed/41 Python PASS, build/startup PASS; recommendation click failed to populate input. Native mouse activation suppression at popup/list, natural row selection before native focus handling, shared validated draft-only selection for mouse and keyboard, deferred outside-focus dismissal. 5 new managed checks target 2704, Python 41 unchanged. Native event ordering requires owner retest. No changes to command execution or permissions.


## ACE-04C1.2A — Addressed command boundary candidate
Owner retest 0ffd3028: managed 2704, Python 41, build/startup PASS; manual popup selection pending. Shared natural prefix detection, strict live ACE typed/reviewed voice and recognized CIAE typed/reviewed voice boundaries. Known unaddressed actions receive a local reminder, no execution. Slash, explicit UI tools, task stop, active numbered possession choices retained. CIAE contextual action requests require prefix, suggestions and capability questions remain read-only. Expanded local examples and ACE normalizer aliases; no dynamic registered catalog yet. Named CIAE/ACE voice scope parity, other routes and audio completion pending. Targets 2719 managed/45 ACE Python. Native and broader CIAE tests not run.


## ACE-04C1.2A.1 lifecycle and natural feedback candidate
Owner retest 78d30b27 automated 2719/45 PASS, build/startup PASS; compact reopen and action feedback partial. Logical grip visibility independent of parent, reapply on show, session-local compact position and width. Shared finite local avatar text/cue, rotating variants and deliberate silence for expressive actions (one of three slots), failures/structural actions audible; info includes detail below spoken summary. Verified window receipt shares existing cue phrase. Detailed possession/PC error and summary audio remains for subsequent audit. 50 cues, 11 new managed checks target 2730, Python 45 methods with text parity assertion. Native testing pending; no new cloud calls. Next C1.2B then C1.3.

## ACE-04C1.2A.2 smoke linkage hotfix
Owner retest 0266b039: manual checklist PASS, Python 45/45 PASS, desktop build/startup PASS. Managed smoke CS0103 due to missing linked CapriChatPanelModePolicy source. Add source link only; no runtime feature changes. Target remains 2730 managed checks, pending owner rerun. Next C1.2B Dynamic Command Catalog after managed test acceptance.


## ACE-04C1.2B — Dynamic registered command discovery candidate
Owner retest 14857254: 2730 managed PASS; close smoke linkage hotfix. Main ChatPanel natural recommendation uses same bounded Generic Launch Settings reader, projects only local registered names and kind, fresh revalidation on click/Tab; all 128 registered aliases browsable, exact search priority and distinct static/dynamic entries. Existing CIAE launch authorization, startup receipt, fingerprint and tool consent remain unchanged. Registered window suggestions deliberately deferred until ACE/CIAE route parity; curated additional suite examples, not full dynamic tool metadata. No new model calls or IPC. 15 managed checks target 2745; Python 45 unchanged. Native QA pending; next C1.3 response settings/possession CIAE feedback, route/catalog parity before closure.


## ACE-04C1.3A — Action Response Settings candidate
Owner retest bb9b0d22: 2745 managed/45 Python PASS, M01–M06 PASS. Add persisted local ACE feedback mode (silent/minimal/natural/always), natural default for absent file, corrupt preference fails silent; text retained, final audio dispatch gated. Settings Avatar Control section with save and two no-action previews (expression and permission failure sample). Mode changes clear pending local cue; no interruption of already-dispatched playback. No changes to CIAE, ordinary chat, F8, permissions, audio bank or tool routing. 19 managed checks target 2764, Python 45 unchanged. Next C1.3B text/audio completion and C1.3C context; native QA pending.

## ACE-04C1.3A.1 — Speech Before Action candidate
Owner retest 8c2aaff1: 2764 managed/45 Python PASS, M01–M06 PASS with dance interruption note. Preselect finite acknowledgement before local animation/body sequence; silent branch immediate, voiced branch waits for correlated playback completion and idle, then rechecks context and executes once. No second voice acknowledgment on success. Cancel on failed/rejected/cancelled playback, timeout, new turn, mode/permission/session change, stop or unsafe context. Existing verified window/possession result path unchanged. 12 managed checks target 2776, Python 45 unchanged; runtime IPC and Windows QA pending.

## ACE-04C1.3B — Unified result feedback candidate
Owner accepted speech-first 2776/45 and 6/6 manual PASS. Possession and window result helpers select existing finite cue as first chat sentence, target and choice details remain local text. CIAE typed/confirmed-voice executed results use shared display/speech pair; sensitive data remains chat-only, speech summary prepended. Existing permissions, action ordering, cache vocabulary and CIAE speech settings unchanged. 9 managed checks target 2785; 5 new ACE Python tests target 50. Broader CIAE regression and Windows native QA pending. Next contextual action response.

## ACE-04C1.3B.1 — Smart command autocomplete candidate
Owner accepted 7039763d (2785 managed, 50 ACE Python, 7 CIAE, 6/6 manual). Merge canonical ACE semantic keys, retain aliases as lookup keywords, split distinct PC operations, one registered launch row per name. Local possession app-name discovery on explicit target prefixes via bounded eligible-window scan, fresh selection validation. Shared paint-only suffix preview in main/compact and right-click Quick Input; Tab fills, Enter submits typed draft, no preview during voice correction. 15 new managed checks target 2800; two older alias-display expectations updated, no deleted checks. Python unchanged. Windows native paint/keyboard QA pending. Next contextual feedback.

## ACE-04C1.3C — Flexible address and contextual feedback candidate
Owner accepted 320cd8d2: 2800 managed, 50 ACE Python, 7 CIAE audio, all six manual PASS. Preserve comma/no-comma and address casing for canonical and possession suggestion drafts; shared Quick Input and main editor use same search. Local session mood maps Happy/Playful, Curious/Focused, Sleepy to three action-specific response styles, Calm/OFF legacy. One of three existing variant slots uses mood-specific wording without altering silence policy, action, consent, outcome or speech-first receipt. 12 finite cues (62 total), preview uses real session mood and Settings shows style. 24 additional managed checks target 2824; Python counts unchanged. Freeform conversation personality integration deferred; no cloud or prompt parsing. Next C2 or contextual follow-up after QA.

## ACE-04C1.3C.1 — Settings syntax hotfix candidate
Owner 1cf1ed39 automated 2824/50/7 PASS; desktop build and launcher FAIL due to extra closing parenthesis at SettingsForm.CapriAvatarCommand.cs:54. Correct event subscription only, no policy, action, audio or router changes. Preserve automated evidence; current Windows build/runtime/manual acceptance pending. Next ACE-04C2 after successful retest.

## ACE-04C2A — Bounded multi-monitor window control candidate
Owner accepted 5a0d333d with successful build/startup and 5/5 manual; prior 2824/50/7 PASS. Add bounded Capri monitor listing, deterministic primary-first ordering, numbered selection requires fresh unchanged list (60s); primary can be targeted directly. Move only attached normal window, preserve raw size and relative offset with clamping, no activation/no z-order/no resize, destination topology and identity rechecked before request and during observation. Existing permission and reviewed voice scope retained. Settings list/number/primary controls and canonical examples. 21 managed checks target 2845, four ACE Python tests target 54, 7 CIAE unchanged, 62 ACE cues unchanged. Native build and multi-monitor QA pending. C2B verified focus separate.

## Consolidated delivery plan — owner request 2026-12-03
Owner retest ee6547dc 2845/54/7 and build/startup PASS; physical monitor transfer NOT TESTED (single monitor). Save checkpoint preserving pending hardware QA. Reduce micro-milestones; group related features into larger batches, with one acceptance round per batch. Advanced Window Control (C2B focus + C3 scoped layout/status + I one-step same-monitor undo), Living Possession (D/E/F bounded reactions, mischief and autonomy), Advanced Visual Interaction (G/H effects, physics and multi-window), ACE Finalization (remaining I/J, ACE-05/06/07 intelligence/customization/regression), then AIE/Companion Finalization. Scope later batches subject to actual implementation and QA; no automatic acceptance.

Advanced Window candidate: explicit current-window focus with native restrictions and observation; read-only status; five layout presets, one-step verified geometry undo 120s on same monitor with exact after-bounds and identity/work-area guards. No multi-monitor undo or focus restoration. Existing permissions; 23 managed checks target 2868, 4 ACE Python target 58, 7 CIAE audio unchanged, 63 ACE cues. Windows build/runtime not run here.

## Living Possession (ACE-04D/E/F) combined candidate
Owner accepted advanced batch 2868/58/7 and 6/6 manual. Add dedicated transfer destination reveal and reuse existing clipped teleport route when source/destination exposed and safe; preserve original standalone anchor. Window move/resize/focus-gain reactions use only enabled existing visual effects, 450ms stabilization and 5s cooldown. Session opt-in foreground follow (OFF by default, 8s stable target, 60s cooldown, no window mutations or activation), existing identity/permission and activity checks. Settings controls and status; no new cloud calls/audio cues. 23 managed checks target 2891; Python 58/7 unchanged. Native visual and lifecycle QA pending. Next advanced visual interaction and finalization.

## Living Possession — Restore & Focus extension
Owner accepted 589585be (2891/58/7, build/startup, 6/6 manual). Explicit name/index/previous selection now includes ordinary minimized windows, with empty geometry inventory label; never relax actual attachment, focus, or geometry identity filters. With existing Window Control permission, one restore and one native focus request, observe verified foreground and valid exposed target before attachment. Already attached target may be focused without reattaching. 8s activation deadline within 20s selection, no forced foreground or repeated calls, third-party foreground change cancels. Autonomous follow unchanged (no activation). 15 managed assertions target 2906; Python 58/7 unchanged; native runtime QA pending. Next advanced visual batch.

## Batch 5 — Advanced Visual Interaction (ACE-04G/H foundation)
Owner accepted 6fabba74: 2906/58/7, build/startup and 6/6 manual PASS. Session-local optional elastic Soft/Bouncy, bounded damped in-surface drawing, move/resize reaction and preview; one visual-only previous-window echo after explicit verified transfer or preview, 1200ms lifetime, 15s wait cap, no second controllable attachment, identity/exposure/work-area and UI clipping guards. Existing teleport, motion static, activity protection and native control unchanged. Both OFF at startup. 25 additional managed checks target 2931; Python 58/7 unchanged. Native rendering/build QA pending. Next ACE finalization, remaining richer physics/multi-window interaction subject to QA; no simultaneous multiple controlled HWNDs.

## Batch 6 — ACE Finalization candidate
Owner accepted c9fc7a92 (2931/58/7, build/startup and 6/6 manual). Persist only elastic profile, echo and window reactions in bounded local preferences (missing file preserves previous defaults, corrupt fails visual-off; save failure leaves live values unchanged). Auto follow remains session-only opt-in. Add read-only static canonical command guide, expanded help, consolidated status and stop; clear stale target choice/voice references, visual preview/echo/border and pause ambient effects 5s on stop. Reset visual preferences does not reset permissions, auto follow, response mode, memory or CIAE. 22 new managed assertions target 2953; Python 58/7, cue bank 63 unchanged. Native build/runtime and full integrated QA pending. Deferred: physical monitor transfer, full physics and simultaneous controlled targets, broader CIAE parity/QA. Next Companion Finalization after owner acceptance.

## Batch 6 accepted / Batch 7 Companion Finalization foundation
Owner accepted 9be4742a (2953/58/7, 6/6 manual, build/startup). Add one bounded private local dialogue pair for exact follow-ups; clear on public topic, external answer, reset and persona change. Invalidate obsolete Groq history; no truncated long Capri response retained. Extend follow-up aliases, emotional tempo neutral guards and manual memory uncertainty/volatility/conflict checks. 14 new synthetic tests and regression script. No cloud permission changes, auto-memory, new model or audio assets. Native/model QA pending; remaining SFX, broader retrieval and performance stabilization.
