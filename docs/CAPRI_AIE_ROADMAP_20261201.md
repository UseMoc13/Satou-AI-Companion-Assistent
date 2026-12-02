# Capri Avatar Interaction Engine (AIE)

Owner approved the revised companion roadmap on 2026-12-01. Baseline: CIAE Phase 1 finalization candidate, commit 7daff1b28060418084eeaff34cc803a9ee64b586. Owner log: 231 CIAE + 435 other Python + 390 managed = 1056 automated checks passed; optional local Qwen pilot FAILED (23/28, one unexpected review candidate, no execution/cloud). Native CIAE acceptance pending. Keep that checkpoint, do not merge to main or expand CIAE in this phase.

## AIE-01A — foundation candidate

Existing CompanionBehavior, BehaviorPreferences, CapriVisualAssets, CapriRandomTeleportPolicy and AvatarForm remain authoritative. New CapriInteractionPolicy is a pure presentation admission/priority/duration contract, with default-off context and fixed event enum; it is not wired into the live renderer yet. Durations are proposed presentation lease limits, not implemented timers or guaranteed speech lengths. No OS window/cursor mutation, model request, network, voice change, tool grant or new global hook. Existing gesture and voice ownership stays authoritative. AIE-01B must wire the live owner state, lifecycle cancellation, monotonic cooldowns and Settings, with no duplicated scene scheduler. AIE-01A smoke definitions are pending .NET execution.

### Selected assets

Only capri_sprites_eyemouth.zip for new independent face layers; keep existing body pack intact. Inspected ZIP: 39 eye sprites (paired eyes), 13 mouth sprites, 52 RGBA PNGs, width 1024; heights 339 (13), 341 (29), 342 (10); 8,879,775 bytes total. Eye/mouth atlas metadata includes other pose rows; do not import them. Original capri_sprites_original.zip is not a body dependency. Existing assets(1).zip includes perch_music.png, perch_music_flipped.png, dance.png, idle.png and existing glitch variants. Owner head-pat GIF 471x498, seven frames; optional separate input-transparent overlay, not a body replacement. Need alignment/alpha bounds, actual animation and DPI testing on Windows. Asset README credits VoxtaCapri 0.8.1.0 / ThatModGuy86, requests permission check before reuse. Do not commit third-party images or redistribute until rights confirmed; audit selected local archive only. No binary assets committed. Audit CLI: python scripts/aie_face_asset_audit.py "<local path to capri_sprites_eyemouth.zip>" (read-only, header/hash inventory, not full decoder). Managed smoke: dotnet run --project apps/satou-aie-policy-smoke/Satou.AiePolicy.Smoke.csproj --configuration Release. Build: dotnet build apps/satou-desktop/Satou.Desktop.csproj. Candidate tests/build not run on Windows.

## Approved sequence

- AIE-01 Foundation: independent face asset inventory, integration with existing state/renderer, local settings default OFF, priority/cooldown/cleanup, no regression.
- AIE-02 Head pat: head hitbox, small render-only movement, optional seven-frame hand GIF, tolerance/mood, teleport rejection and cached varied short dialogue; distinguish drag, never capture clicks outside avatar.
- AIE-03 Face renderer: curated eye/mouth pairs, stable canvas/anchors, blink, cursor-relative direction, basic lipsync; separate digital face first, main body only after alignment audit.
- AIE-04 Floating Face / Possessed Mode: visual overlay follows eligible window bounds, z-order, occlusion, DPI, resize, minimize/close/release. No process injection or screenshot; click-through, safe fallback. Multi-eye/peek/face expressions. Visual possession first.
- AIE-05 Mood/Mischief: local simulated mood weights with decays, independent event toggles and cooldowns, no guilt/affection penalty. Reuse existing random scene owner. Teleport near cursor, visual obstruction/fake cursor, peek, hop. Actual window shake/move and cursor movement separate experimental opt-ins, default OFF; restrict to explicitly approved non-sensitive targets and idle situations; authoritative lock, immediate manual takeover/stop; never click, type, close, alter content, bypass permissions or fight user input. No restoration overriding manual movement. Mood is not authorization.
- AIE-06 Greeting / spontaneous dialogue: local varied time-aware startup, event comments and occasional conversation starter, no automatic microphone, no cloud calls for simple reactions, separate voice/text toggles, cooldown and busy suppression. Reuse existing audio-cache and voice queue, no change to Supertonic settings.
- AIE-07 Music Companion: optional Night City dock extension from supported local Windows media session; now playing, user-controlled transport, probabilistic music perch using existing music sprites, stop/pause and dock changes, no microphone or lyric extraction; dance and music possession optional, no beat analysis yet.
- AIE-08 Task reaction: consume trusted CIAE lifecycle/results only; visual glitch at observed target, pending/working/unverified/verified/failure distinct; no new tool grants or model routing.
- AIE-09 Finalization: owner QA, baseline regression, performance, accessibility/reduced effects, cancellation and checkpoint. Windows native tests required before acceptance.

Visual Effect, Sound Effect, Emotional Voice, Personality & Memory remain subsequent roadmaps; use simple reusable presentation hooks first. No feature beyond the pure AIE-01A contract and archive audit is implemented by this candidate.

## Owner update — 2026-12-02 (AIE-03B accepted)

Owner requested middle-left/right placement and a single Capri representation: body disappears when digital face appears, both have entry/exit animations. Side placement is in AIE-03C. Schedule exclusive body/face transition in AIE-04A before possession: explicit activation, safe hide/recall restoration, animation cancellation and dock availability; no change to diagnostic body visibility now. AIE-03D voice mouth animation and AIE-03E expression state remain before AIE-04A.

## AIE-03F feasibility gate — 2026-12-02

AIE-03E3 accepted by owner (1121 managed assertions, 12 manual checks). Body Calibration Lab compares detached native standing/perch/laydown frames and independent face rectangles. Runtime body overlay is not authorized by the lab; baked facial artwork and pose/frame-dependent registration require clean masks/anchors and owner visual approval. If not feasible, keep body artwork unchanged, finalize digital face engine, and prioritize AIE-04A exclusive representation transitions before possession.

## Owner decision — AIE-03F superseded, 2026-12-02

Separate Body Mode and Floating Face Mode, no further body calibration or embedded eye/mouth integration. AIE-03F compiled and 1157 checks PASS, not manually accepted; archive lab UI, retain historical code/tests. Directly proceed AIE-04A1 exclusive mode with sequential fades, no timeout, dock return/hide and shared voice/face settings. AIE-03G consolidated QA after mode acceptance; AIE-04A2 polish before AIE-04B possession.

## Owner acceptance — AIE-04A1, 2026-12-02

1222/1222 managed assertions PASS, 16/16 manual PASS, native build PASS (existing warning). Exact tested checkpoint: checkpoint/aie-04a1-1222-owner-pass-20261202. AIE-04A2 candidate: refresh settled Floating Face settings without restoring the body; reject refresh during transitions; preserve existing mode if preflight fails. Native and managed QA pending for AIE-04A2. AIE-03G consolidated QA remains pending before AIE-04B possession. Body integration remains superseded.

## Canonical roadmap — owner restatement, 2026-12-02

The owner restated the previously agreed roadmap after AIE-04A2 polish acceptance. This section supersedes earlier numbering, ordering, and the placement of consolidated QA; earlier sections remain historical. Do not silently merge or renumber milestones. Targeted regression remains required for each batch; the comprehensive regression (previously called AIE-03G in historical entries) belongs to AIE Finalization, not a new standalone feature milestone.

| Milestone | Status and scope |
| --- | --- |
| AIE-01 — Interaction Foundation | Complete. |
| AIE-02 — Head Pat | Complete. |
| AIE-03 — Facial Expression Engine | Main features complete (through 03E3). |
| AIE-03F — Body Integration | Superseded by owner decision; no further body calibration or embedded face. Historical policy tests remain. |
| AIE-04A1 — Floating Face Transformation | Owner accepted, 1222/1222 managed, 16/16 manual. |
| AIE-04A2 — Transformation Effects & Interaction | Settled refresh polish sub-batch owner accepted at fc85ab8d (1230/1230 managed, 10/10 manual, Windows build PASS). Additional transformation effects/interaction scope not yet accepted or implemented by that batch. Next: define/complete remaining scope without changing exclusive Body/Floating Face modes; suggested optional visual-only entry/exit effects and safe interaction/recall polish. |
| AIE-04B — Possessed Mode | Owner accepted: B1–B5 complete, 1713/1713 managed and 8/8 final manual checks PASS at e1a7b84c. Visual-only window attachment, teleport, independent subtitles, ambient effects and cleanup. |
| AIE-05 — Dynamic Mood System | Owner accepted: 05A–05F complete, 1974/1974 managed and 6/6 final manual PASS at 6c3ae809. No guilt or affection penalty, no authorization change. |
| AIE-06 — Mischief & Random Interaction | In progress (06A/A1 owner accepted; 06A2 owner accepted; 06B1 native cursor cue candidate): bounded local visual-only random scenes, teleport near cursor, fake cursor/peek/hop, per-event toggles and cooldowns; real OS window/cursor mutations separate experimental opt-ins subject to prior safety conditions. Mood is not authorization. |
| AIE-07 — Task Reaction | Planned: trusted CIAE lifecycle/results only; distinguish pending, working, unverified, verified, failed; no new permissions or routing. |
| AIE-08 — Music Interaction | Planned: supported local Windows media session, user-controlled transport, music perch/dance where appropriate; no microphone or lyrics extraction. |
| AIE-09 — Startup & Proactive Dialogue | Planned: varied local startup greeting/event comments, optional occasional conversation starter, text/voice settings, cooldown and busy suppression; no automatic microphone or unnecessary cloud requests. |
| AIE Finalization — Consolidated QA | Planned: comprehensive Windows native owner QA, Python/CIAE/H36 baseline regression, accessibility/reduced effects, performance, cleanup, checkpoint. |

Checkpoint for accepted polish: checkpoint/aie-04a2-1230-owner-pass-20261202 (exact tested commit fc85ab8d5346de6515b89b8c62b4c9c2d026e6ba). Existing CS0649 and RequestsDependencyWarning remain. No full fresh consolidated regression claimed. Visual Effect Engine, Sound Effect Engine, Emotional Voice, Personality & Memory remain subsequent roadmaps, distinct from basic AIE transformation hooks.

## AIE-04A2B candidate — 2026-12-02

Optional face-only scanline, segmented glitch, pixel dissolve and random mode, bounded duration/detail, existing body fade and exclusive modes. Old preferences compatible. Interaction scope preserves existing click-through, dock, voice/subtitle and recovery; no new input handling. Native QA and 1373 expected managed checks pending. See CAPRI_AIE_04A2B_20261202.md. AIE-04B remains next after owner acceptance; canonical numbering above unchanged.

## AIE-04A2C candidate — 2026-12-02

AIE-04A2B accepted at 87ffa648 (1373/1373 managed, 14/14 manual, native build PASS); checkpoint/aie-04a2b-1373-owner-pass-20261202. Owner requested existing recall/teleport effects directed body-to-face and face-to-body, with native leave/arrive sprites. AIE-04A2C candidate implements this reuse with existing preferences and fallback, expected 1399 managed checks pending Windows QA. See CAPRI_AIE_04A2C_20261202.md. Next remains AIE-04B Possessed Mode after acceptance; canonical sequence unchanged.

## AIE-04A2D candidate — 2026-12-02

AIE-04A2C accepted at c2eca691 (1399/1399 managed, 10/10 manual, build PASS); checkpoint/aie-04a2c-1399-owner-pass-20261202. Owner requests probabilistic perch on body return and matching native arrival/departure. AIE-04A2D adds configurable chance (default 50), validated dock seat, matching perch_arrive/perch_leave, existing travel FX and safe idle fallback. Native QA and expected 1419 cumulative checks pending. See CAPRI_AIE_04A2D_20261202.md. Next remains AIE-04B; canonical numbering unchanged.

## AIE-04A2 closed / AIE-04B1 candidate — 2026-12-02

AIE-04A2D accepted (1419/1419 managed, 10/10 manual, Windows build PASS), checkpoint/aie-04a2d-1419-owner-pass-20261202. All transformation sub-batches complete. AIE-04B1 visual-only possession foundation candidate: explicit foreground HWND selection, fixed-size face anchor, follow, conservative foreground/occlusion hide, release and target-loss recovery. 1436 expected managed checks pending Windows QA. See CAPRI_AIE_04B1_20261202.md. Further possession polish before AIE-05. Roadmap sequence unchanged; Body Integration stays superseded. CIAE browser unverified and slow audio noted separately, not a new AIE failure.

## AIE-04B2 candidate — 2026-12-02

B1 owner QA: 1436/1436 managed, 11/12 manual PASS, M05 PARTIAL, native build PASS. checkpoint/aie-04b1-1436-owner-partial-20261202. Owner requests persistent possession across focus/maximize/fullscreen, minimize fallback to Floating Face, and possession effects later. B2 changes foreground-only contract to geometry-based clipped overlay; target loss restores Floating Face if safe. Expected 1448 managed checks pending Windows QA. See CAPRI_AIE_04B2_20261202.md. Next possession-specific transformation effects after B2 acceptance. Main roadmap unchanged.

## AIE-04B3 materialization candidate — 2026-12-02

B2 accepted at b637bf44 (1448/1448 managed, 12/12 manual, build PASS), checkpoint/aie-04b2-1448-owner-pass-20261202. B1 visibility/recovery issues resolved. B3 first effects batch reuses face masks and preferences: target reveal, manual dissolve and floating reveal, with immediate loss/priority fallback and B2 clipping retained. Expected 1474 managed checks pending Windows QA. Directed travel/ribbons, source dissolve on entry and additional window effects deferred; see CAPRI_AIE_04B3_20261202.md. Next possession polish before AIE-05. Canonical sequence unchanged.

## AIE-04B3A candidate — 2026-12-02

B3 accepted at 1487b8cb (1474/1474 managed, 12/12 manual, Windows build PASS), checkpoint/aie-04b3-1474-owner-pass-20261202. B3A adds source dissolve, optional directed existing teleport FX and destination reveal in both directions; B2 loss and clipping retained. Expected 1501 checks pending native QA. See CAPRI_AIE_04B3A_20261202.md. Next B4 multi-eye, peek and subtitle, B5 finalization; no main roadmap renumbering.

## AIE-04B3B candidate — 2026-12-02

B3A owner QA 1501/1501 managed, 11/12 manual PASS, M02 FAIL. Owner notes missing exit route and disconnected dissolve. checkpoint/aie-04b3a-1501-owner-partial-20261202. B3B synchronizes existing FX gather and departure, retains path across hidden relocation, delays destination reveal toward reform, and avoids own Settings visibility veto on manual release while clipping route against local UI. Expected 1528 checks pending native QA. See CAPRI_AIE_04B3B_20261202.md. B4 remains planned; main roadmap unchanged.

## AIE-04B3C candidate — 2026-12-02

B3B owner QA 1528/1528 managed, 8/10 manual PASS, M02/M03 FAIL; entry/timing pass, exit missing. checkpoint/aie-04b3b-1528-owner-partial-20261202. B3C hides Settings on explicit settled release, defers 250ms, supports same-anchor local Ribbons and instruments route eligibility, frame submission and cancellation/handoff. Expected 1548 checks pending Windows QA. See CAPRI_AIE_04B3C_20261202.md. B4 remains planned until exit accepted; roadmap sequence unchanged.

## AIE-04B3D candidate — 2026-12-02

B3C owner QA 1548/1548 managed, 4/6 manual PASS, M01/M05 PARTIAL; release/minimize return route not visible. checkpoint/aie-04b3c-1548-owner-partial-20261202. B3D removes ordinary focus/source-occlusion veto on explicit exit, adds detached recall fallback and confirmed-minimize recall from last valid anchor. Entry unchanged; unrelated fullscreen and priority guards retained. Expected 1578 checks pending Windows QA. Owner runtime diagnostic log still needed for exact cause; see CAPRI_AIE_04B3D_20261202.md. B4 remains planned; main roadmap unchanged.

## AIE-04B3D accepted / B4A candidate — 2026-12-02

B3D owner 1578/1578 managed PASS, M01–M05 PASS, Windows build PASS, manual release and minimize teleport visible. checkpoint/aie-04b3d-1578-owner-pass-20261202. B3 transformation complete; earlier partial batches superseded. B4A reuses caption pipeline with target-bounded subtitle placement, whole-caption occlusion protection, existing preferences and surface lifecycle. Expected 1590 managed checks pending Windows QA. See CAPRI_AIE_04B4A_20261202.md. B4B multi-eye/peek, B4C border glitch and B5 finalization remain planned. Main roadmap unchanged.

## AIE-04B4A1 candidate — 2026-12-02

B4A owner 1590/1590 managed, 6/7 manual PASS, M04 PARTIAL; build PASS. checkpoint/aie-04b4a-1590-owner-partial-20261202. B4A1 adds Screen Bottom default, Inherit Floating Face, and Follow Window, retaining other subtitle preferences and teleport lifecycle. Expected 1607 checks pending Windows QA. See CAPRI_AIE_04B4A1_20261202.md. B4B next after acceptance. Voice routing/latency and STT detection observations tracked separately; roadmap sequence unchanged.

## AIE-04B4A2 + B4B candidate — 2026-12-02

B4A1 accepted at 9dab0464 (1607/1607 managed, 6/6 manual, build PASS), checkpoint/aie-04b4a1-1607-owner-pass-20261202. Owner requests independent customizable subtitle settings alongside next features. Combined candidate adds separate possessed caption profile and opt-in bounded idle Multi-eye/Peek using existing face renderer. Expected 1636 checks pending Windows QA. See CAPRI_AIE_04B4B_20261202.md. Next B4C border glitch, B5 finalization, AIE-05. Canonical sequence unchanged.

## AIE-04B4C candidate — 2026-12-02

B4A2/B4B accepted at 0a962546 (1636/1636 managed, 9/9 manual, Windows build PASS), checkpoint/aie-04b4b-1636-owner-pass-20261202. B4C adds opt-in idle Window Border Glitch with four bounded edge strips, geometry clipping, smooth pulse and deterministic cleanup; shared ambient scheduler with Multi-eye/Peek. Expected 1667 managed checks pending Windows QA. See CAPRI_AIE_04B4C_20261202.md. Next B5 consolidated possession QA, then AIE-05. Canonical milestone order unchanged.

## AIE-04B4C1 candidate — 2026-12-02

B4C accepted at 712db43f (1667/1667 managed, 8/8 manual, build PASS), checkpoint/aie-04b4c-1667-owner-pass-20261202. Owner requests effect settings. B4C1 adds RGB palette, duration, opacity, independent/inherited detail and shared ambient delay range with legacy defaults. Expected 1693 checks pending Windows QA. See CAPRI_AIE_04B4C1_20261202.md. B5 finalization next, then AIE-05; canonical sequence unchanged.

## AIE-04B5 candidate — 2026-12-02

B4C1 accepted at 19fcbbd4 (1693/1693 managed, 6/6 manual, Windows build PASS), checkpoint/aie-04b4c1-1693-owner-pass-20261202. B5 hardens target minimize identity, clears disposed route state and queued-release ambient resources, and exposes read-only lifecycle ownership diagnostics plus targeted resource/transition QA. Expected 1713 checks pending Windows owner QA. See CAPRI_AIE_04B5_20261202.md. No new visual scope. Next AIE-05 after B5 acceptance; full Python/CIAE/H36 regression remains in AIE Finalization, canonical sequence unchanged.

## AIE-04B accepted / AIE-05A candidate — 2026-12-02

B5 accepted at e1a7b84c (1713/1713 managed PASS, 8/8 manual PASS, Windows build PASS), checkpoint/aie-04b5-1713-owner-pass-20261202. Screenshots show healthy attachment and detached floating snapshots. Possessed Mode complete; quantitative resource data not supplied, comprehensive regression remains in AIE Finalization. AIE-05A adds default-OFF session-only simulated mood weights, bounded synthetic events, cooldown and decay to Calm, read/reset Settings diagnostics. No actual expression, voice, ambient or authorization integration yet. Expected 1745 checks pending Windows owner QA. See CAPRI_AIE_05A_20261202.md. Next B expression integration, C trusted interactions, D ambient behavior, E settings, F finalization. Main milestone order unchanged.

## AIE-05B candidate — 2026-12-02

05A accepted at a081e6e5 (1745/1745 managed, 6/6 manual, build PASS), checkpoint/aie-05a-1745-owner-pass-20261202. 05B adds local idle-only mood expression mapping with Auto Expression opt-in, existing activity/pat/speech priority, cached assets, decay tick in exclusive face, and restores chosen base on Calm/OFF. Expected 1786 checks pending Windows QA. See CAPRI_AIE_05B_20261202.md. Body animation, real events, voice and ambient changes remain out of scope. Next 05C. Canonical sequence unchanged.

## AIE-05B1 candidate — 2026-12-02

05B owner accepted at a2d7f81b (1786/1786 managed, 6/6 manual, Windows build PASS), checkpoint/aie-05b-1786-owner-pass-20261202. Owner requests calm animated base instead of sustained idle mood expressions, contextual speech accents and dock Recall short right-click mode switching. B1 implements neutral auto base, bounded local playback phrase accents with existing lip-sync, and short right-click Body/Face using saved settings; Shift+right hide, long hold emote retained. Expected 1814 checks pending Windows QA. See CAPRI_AIE_05B1_20261202.md. Next 05C; canonical sequence unchanged.

## AIE-05C candidate — 2026-12-02

05B1 accepted at 7c426205 (1814/1814 managed, 6/6 manual, Windows build PASS), checkpoint/aie-05b1-1814-owner-pass-20261202. 05C adds bounded admitted local Head Pat/Rub and validated recording/processing phase events, read-only local counters, retains calm idle and contextual speech expression. Expected 1839 managed checks pending Windows QA. See CAPRI_AIE_05C_20261202.md. Benign teasing refusal and response verbosity tracked for later personality/natural dialogue work. Next 05D. Canonical milestone order unchanged.

## AIE-05C1 corrective candidate — 2026-12-02

05C at 0cb45bfd: 1839/1839 managed PASS and Windows build PASS, M01–M06 PARTIAL (owner blocked by mood appearing OFF after Settings close). Checkpoint/aie branch: checkpoint/aie-05c-1839-owner-partial-20261202. 05C1 separates mood session identity from presentation visibility, clears on actual character change, refreshes Settings snapshot on reopen, and preserves explicit OFF/new-process OFF. Expected 1858 checks pending Windows QA. See CAPRI_AIE_05C1_20261202.md. 05D is deferred until native retest succeeds.

## AIE-05D candidate — 2026-12-02

05C1 accepted at 87a29ec1 (1858/1858 managed, 5/5 manual, Windows build PASS), checkpoint/aie-05c1-1858-owner-pass-20261202; prior 05C partial superseded. 05D biases existing enabled Possessed Mode Multi-eye/Peek/Border choices and wait within user bounds by simulated mood. OFF/Calm uniform, fixed interval unchanged, no new effects, permissions or expression changes; sampled diagnostics show last wait and choice. Expected 1910 checks pending Windows QA. See CAPRI_AIE_05D_20261202.md. Next 05E settings, then 05F finalization. Canonical milestone order unchanged.

## AIE-05E candidate — 2026-12-02

05D accepted at b4698e5d (1910/1910 managed, 6/6 manual, Windows build PASS), checkpoint/aie-05d-1910-owner-pass-20261202. 05E adds validated sensitivity, decay, shared cooldown, event boosts, ambient influence toggle and explicit startup preference, saving only settings locally (no mood state/history). Expected 1950 checks pending Windows QA. See CAPRI_AIE_05E_20261202.md. Next 05F finalization, then AIE-06. Canonical milestone order unchanged.

## AIE-05F candidate — 2026-12-02

05E accepted at e17d034b (1950/1950 managed, 6/6 manual, Windows build PASS), checkpoint/aie-05e-1950-owner-pass-20261202. 05F validates configuration before local save, explicitly clears runtime on shutdown, and adds read-only mood lifecycle diagnostics and targeted regression checks. Expected 1974 checks pending Windows owner QA. See CAPRI_AIE_05F_20261202.md. No scope expansion; full Python/CIAE/H36 regression remains in AIE Finalization. After 05F acceptance, next AIE-06 visual-only Mischief & Random Interaction. Canonical order unchanged.

## AIE-05 accepted — 2026-12-02

05F accepted at 6c3ae809 (1974/1974 managed PASS, 6/6 manual PASS, Windows build PASS); checkpoint/aie-05f-1974-owner-pass-20261202. AIE-05 complete. AIE-06 scope discussion next, not yet implemented. Canonical milestone order unchanged.

## AIE-06A candidate — 2026-12-02

Owner requests continuation after AIE-06 scope discussion. Local default-OFF session-only shadow scheduler on existing ticks, Body and standalone Face candidates, idle/fullscreen/activity guards, bounded wait/lease/cooldown, no new rendering or OS actions. Expected 2003 managed checks pending Windows QA. See CAPRI_AIE_06A_20261202.md. Proposed sub-batches B cursor interaction, C peek/hide, D fake cursor/clone/glitch, E movement/scene, F mood integration, G settings/preview, H finalization. Existing legacy Random Events and Possessed ambient unchanged until actual effect ownership integration. Canonical AIE-07–09 and consolidated finalization order unchanged.

## AIE-06A1 build hotfix — 2026-12-02

06A at 22a09450: 2003/2003 managed PASS, desktop build blocked by CS0103 (incorrect possession transition field name). Corrected to possessionFxStarted in the existing guard. No feature expansion; 2003 checks and Windows build/manual retest pending. AIE-06B deferred until 06A acceptance. See CAPRI_AIE_06A_20261202.md.

## AIE-06A2 candidate — 2026-12-02

06A1 accepted at cba9f935 (2003/2003 managed, 6/6 manual, Windows build PASS), checkpoint/aie-06a1-2003-owner-pass-20261202. Owner requests separate Settings category and preview for faster QA. 06A2 moves controls into Capri-only Mischief / Random, adds persisted bounded scheduler timing and candidate toggles, isolated immediate mode/event selection preview. Expected 2041 checks pending Windows QA. Preview is not an animation; 06B–E add native previews with effects. 06G retains advanced tuning consolidation; canonical sequence otherwise unchanged. See CAPRI_AIE_06A2_20261202.md.


## AIE-06A2 accepted / AIE-06B1 candidate — 2026-12-02

06A2 accepted at d5c9be31 (2041/2041 managed, M01–M06 PASS, Windows build PASS), checkpoint/aie-06a2-2041-owner-pass-20261202. 06B1 initial native cursor cue and isolated visual preview: Body/Face teleport cue, Body chase cue, bounded click-through overlay and cancellation, no actual avatar/pointer relocation. Expected 2060 checks pending Windows build and native QA. See CAPRI_AIE_06B1_20261202.md. AIE-06B remains in progress; 06C–H and canonical sequence unchanged.


## AIE-06B1.1 corrective candidate — 2026-12-02

06B1 owner: 2060/2060 managed PASS, Windows build/startup PASS, visual testing blocked; checkpoint/aie-06b1-2060-owner-partial-20261202. Move quick native preview to top, isolate manual demo from automatic pose/idle/mask, add owner z-order and paint callback diagnostics; keep automatic guards and safety limits. Expected 2067 checks pending Windows retest. 06B2 deferred until visual acceptance. See CAPRI_AIE_06B1_20261202.md.


## AIE-06B1.1 accepted / AIE-06B2A candidate — 2026-12-02

06B1.1 owner accepted quick visual preview at 0173cff7 (2067/2067 managed, M01–M04 PASS, native build/startup PASS), checkpoint/aie-06b1-1-2067-owner-pass-20261202. 06B2A adds explicit actual avatar teleport preview, safe cursor-adjacent landing and existing Body native teleport, standalone Face relocation, cancellation and diagnostics. Expected 2079 checks pending Windows QA. Actual chase and automatic avatar movement remain deferred to subsequent 06B batch; canonical sequence unchanged. See CAPRI_AIE_06B2A_20261202.md.


## AIE-06B2A accepted / AIE-06B full candidate — 2026-12-02

06B2A owner accepted at 0dcf60ab (2079/2079 managed, M01–M05 PASS, native build/startup PASS), checkpoint/aie-06b2a-2079-owner-pass-20261202. Owner requests complete milestone updates. Remaining 06B delivered together: actual Body cursor chase, standalone Face fade teleport, session-only actual automatic movement opt-in, scheduler/lifecycle guards, consolidated settings and native QA. Expected 2104 managed checks pending Windows retest. See CAPRI_AIE_06B_20261202.md. 06B acceptance pending; next 06C Peek & Hide after owner QA. 06D–H and canonical roadmap unchanged.


## AIE-06B fixed Face anchor correction — 2026-12-02
Owner 2104/2104 managed, build/startup PASS at 2527f0b4; manual full acceptance pending. Mandatory rule supersedes prior standalone Face relocation: Face Only remains fixed at user-configured anchor, no drag, no random authoritative position changes. Body retains physical movement. 06B replaces Face teleport with detached 1.5s crossfade projection and automatic return by disposal; expected 2121 checks pending Windows QA. 06C Peek/Hide uses detached Face illusions or local clipping, 06D clones/glitches/fake cursor visual only, 06E real exploration Body only and Face projection exploration, 06F mood cannot override anchor, 06G projection tuning only, 06H anchor invariance and cleanup QA. Explicit user-configured placement and explicit Possessed Mode remain separate; no random possession authorized. See CAPRI_AIE_06B_20261202.md.


## AIE-06B accepted / AIE-06C full candidate — 2026-12-02
06B accepted at e85169bc (2121/2121 managed, M01–M06 PASS, Windows build/startup PASS), checkpoint/aie-06b-2121-owner-pass-20261202. 06C consolidated candidate: Body/Face screen and window edge clipped projections, local Hide & Reappear, direct previews, automatic Peek selection for both modes, fixed anchor, geometry/activity and lifecycle guards. Remote effects are visual illusions, not window manipulation or Body locomotion. 26 new checks target 2147 pending Windows QA. See CAPRI_AIE_06C_20261202.md. Next 06D Fake Cursor, Clone & Glitch after acceptance. 06E–H unchanged.


## AIE-06C accepted / AIE-06D full candidate — 2026-12-02
06C accepted at 7f13aba0 (2147/2147 managed, M01–M07 PASS, Windows build/startup PASS), checkpoint/aie-06c-2147-owner-pass-20261202. Full 06D candidate: labeled Fake Cursor, up to two detached native Avatar Clones, subtle local Digital Glitch for Body/Face, independent toggles, preview and automatic guarded visual scheduler. Face fixed anchor retained; Body/Face primary position unchanged by these effects. Mask extends to 255 preserving old format; clone/glitch default OFF. 34 added checks target 2181 pending Windows QA. See CAPRI_AIE_06D_20261202.md. Next 06E after acceptance, then 06F–H unchanged.


## AIE-06D accepted / AIE-06E full candidate — 2026-12-02
06D accepted at f6c14745 (2181/2181 managed, M01–M08 PASS, Windows build/startup PASS), checkpoint/aie-06d-2181-owner-pass-20261202. Full 06E candidate implements guarded Body Hop (42px/900ms), native local Pose (1800ms), bounded Body exploration (96px/1800ms), sequential Face projection exploration (2400ms, primary fixed/visible), direct previews, scheduler and cleanup. Automatic Body movement requires existing session opt-in; visual-only Pose/Face does not. Exploration mask bit 256, compatible 0..511, default OFF. 40 added checks target 2221 pending Windows QA. See CAPRI_AIE_06E_20261202.md. Next 06F mood integration after acceptance; 06G–H unchanged. No new climbing/bouncing or random possession.


## AIE-06E accepted / AIE-06F full candidate — 2026-12-02
06E accepted at 0f87c471 (2221/2221 managed, M01–M08 PASS, Windows build/startup PASS), checkpoint/aie-06e-2221-owner-pass-20261202. 06F full candidate: read existing six simulated mood profiles, weighted compatible saved candidates, bounded mood-biased scheduling interval, session bias ON/OFF, current/last selection diagnostics, isolated Body/Face distribution preview. No renderer, anchor, authorization, cooldown, lease, persisted schema or existing mood changes. Mood/ambient/bias OFF falls back uniform. 46 additional checks target 2267 pending Windows QA. See CAPRI_AIE_06F_20261202.md. Next 06G Advanced Customization then 06H finalization.


## AIE-06F accepted / AIE-06G full candidate — 2026-12-02
06F accepted at 4ad7fd5e (2267/2267 managed, M01–M07 PASS, Windows build/startup PASS), checkpoint/aie-06f-2267-owner-pass-20261202. Full 06G candidate implements independent persisted Body/Face profiles (15 supported), bounded duration/strength, Body chase speed and hop/explore distance, clone/echo count, illusion accent, per-effect mood weight blend and base probability; weight zero disables mode-specific automatic candidate, legacy global mask still applies. New section selector and saved-profile preview, original preview groups retained. Native Body teleport timing and global cooldown/idle unchanged; mood cadence remains 06F. Fixed anchor and all permissions retained. 41 new checks target 2308 pending Windows QA. See CAPRI_AIE_06G_20261202.md. Next 06H consolidated finalization and lifecycle QA after acceptance.


## AIE-06G accepted / AIE-06H final candidate — 2026-12-02
06G accepted at 47fee043 (2308/2308 managed, M01–M08 PASS, Windows build/startup PASS), checkpoint/aie-06g-2308-owner-pass-20261202. Full 06H final candidate: exclusive resource ownership, unified cleanup, active-only 100ms watchdog, blocked dispatch/stop lease cleanup, top-level health diagnostics and Stop All, 69 new checks including 32 managed stress cycles (target 2377). Fixed Face anchor remains invariant; no new effects or permissions. See CAPRI_AIE_06H_20261202.md. AIE-06 final closure pending Windows owner QA; subsequent planned milestone AIE-07 Task Reaction. No main merge.


## AIE-06 final closure — 2026-12-02
All eight Random Mischief milestone groups (06A/A2, B, C, D, E, F, G, H) accepted. Final code baseline 833008922f7620772468b244dc303e06279506d3; 2377/2377 cumulative managed PASS, M01–M08 final owner PASS, Windows build/startup PASS. Checkpoint checkpoint/aie-06-final-2377-owner-pass-20261202. Fixed Face Anchor, opt-in physical Body movement, 15 persisted effect profiles, mood-weighted selection, resource watchdog and cleanup retained. No native quantitative performance measurements supplied; no new asset variants, climbing/bouncing, random possession, RGB split or general multi-eye claimed. No main merge. Canonical next milestone AIE-07 Task Reaction (trusted CIAE lifecycle/results only), then AIE-08 Music Interaction, AIE-09 Startup & Proactive Dialogue and consolidated AIE final QA. The earlier original numbering is superseded by the canonical roadmap.

## Approved ACE extension — 2026-12-02
Owner approved Avatar Control Engine and expanded Possessed window control/transfer/animated mass window interaction before AIE-07. See CAPRI_ACE_ROADMAP_20261202.md. ACE-01 candidate on feature/ace-01-avatar-command-foundation: 22 local actions, 53 aliases, explicit session opt-in, chat/slash/radial/settings and F8-reviewed voice; 52 new managed checks (target 2429) and 4 Python unit tests pending owner QA. AIE-06 accepted checkpoint retained. No physical window control or mass close implemented yet.
