## CIAE Phase 1 — finalization candidate (2026-12-01)
Last owner-tested head 52567c63b5c085c81ea8946a70542c6f5ad03169: 212 CIAE + 435 other Python + 385 managed = 1032/1032 automated PASS, Windows desktop build PASS with existing CS0649. Agent Desktop 1.3.1 / protocol 2.6. Offline v1 intent baseline 21/28, zero unexpected proposals; older frozen H40 baseline 89/200 and four unsafe proposals remain unchanged. Adaptive contrast 36/36. Local Qwen no-think-256 pilot (timeout 90s) 7/7 valid and exact; zero unexpected proposals/review candidates; local parser 6/7 on same cases; median 4011.5ms, p95 18660.914ms, cold model load 15.690s. Pilot has only seven developer-authored cases; not proof of generalized intent accuracy. Exact tested checkpoint `checkpoint/ciae-1032-automated-7-model-pilot-20261201`.
Owner requested one finalization batch then discussion of companion features, no further expansion of general agent now. Added independent default-OFF `SATOU_CAPRI_INTENT_REVIEW=ciae-review-v1` opt-in in PC Control, startup/live receipt, local tool terms and Agent Desktop opt-in; no new execution grant. Existing deterministic/contextual routes retain priority. Bounded action-like unknown commands with desktop hints enter Qwen local review (no-think-256, 30s HTTP timeout); no cloud calls, no extra model preload, no history/file/window/screen data, no execution of proposal. Some paraphrases may still be parsed as existing literal alias or fall outside filter; no auto rewrite of recognized or unknown targets. Canonical roundtrip and mismatch/ambiguity guards; output is suggestion only, owner must reissue canonical command. Chat review is text only; confirmed mic F8 uses short spoken acknowledgement. Review result canceled/discarded on lifecycle/receipt change; an outstanding local HTTP call may finish before worker frees up. General adaptive model execution and broader intent recognition deferred; no new Groq behavior.
Planner callback publishes existing voice.partial subtitle per step before dispatch (1–4, fixed action labels, no user data), checks cancellation again before dispatch. Native display placement/visibility pending; no separate progress panel or new STOP button. Trusted Chat "Hentikan tugas"/"Batalkan tugas"/"Stop tugas"/"Stop task" handled before busy rejection and sets current cancellation token; GUI must be able to submit while busy. Existing ESC/F9 lifecycle remains. Cancellation is cooperative; already delivered OS actions cannot be undone; no new F12 binding or simultaneous spoken STOP while mic unavailable. Last task summary for completed/failed plan in session RAM for 90s, same settings/feed/live planner permission; exact "Apa hasil tugas terakhir?" / "Status tugas terakhir" local reply, includes requested final app/action or browser/site only when successful delivery, no search query, no foreground assumption, no new implicit execution. Cleared on non-preserving control lifecycle. Uses existing short natural task/error audio feedback; no new TTS parameters. 
New 17 phase1 tests + 2 planner progress tests = 19 Python tests, 5 managed Settings smoke checks. Expected 231 CIAE + 435 other Python + 390 managed = 1056 automated checks; final candidate not run here. One consolidated QA on Windows: Test-Capri-CIAE-Package02.ps1 -IntentModelPilot -IntentCases 28 -IntentProfile no-think-256 -IntentTimeout 90 (optional full model pilot; ordinary script is offline). Model benchmark accuracy and native acceptance separate. Manual QA deferred by owner: cold/warm planner, mic variants, review opt-in/revoke, progress UI, STOP, last task status, Discord runtime identity, focus, context followup, browser delivery only; previously reported partials remain. Do not label this branch release or native acceptance until tested. Phase 1 development freeze candidate, no merge to main; keep backlog CIAE general UI/browser page observation, automatic adaptive binding, active foreground awareness, recovery, model optimization and full native QA. Next phase CCE companion roadmap discussion before any implementation; preserve memory/privacy/voice/avatar/gesture settings. No new companion features implemented.

---

## CIAE-02C — pilot transport diagnosis and ambiguity guard (2026-12-01)
Owner Windows offline QA at 48b452109fa66086580930dbae2be476ad2b2c63: 205 CIAE + 435 other Python + 385 managed = 1025/1025 PASS; build PASS (existing CS0649 first build, no warning in incremental second build). Adaptive contrast 36/36; frozen H40 89/200 and four unsafe proposals unchanged. New intent offline v1 20/28: explicit 4/4, paraphrase 0/4, multi_step 2/4, negative 4/4, ambiguous 3/4 (one unexpected proposal), unsupported 4/4, transcript 3/4. Zero dispatch/network in offline report. Real Qwen default-512 pilot requested 14 cases, attempted I01 only, provider_unavailable after 45096.89ms; no valid response, no model accuracy established, no desktop execution/cloud. Second consolidated run failed only optional pilot; all regressions/build passed. Exact offline-tested checkpoint `checkpoint/ciae-1025-offline-pass-pilot-timeout-20261201`; native QA remains deferred.
New registered launch parser rejects unresolved references "yang tadi/sebelumnya/terakhir/barusan/sedang/aktif", shared by registered window parser. This addresses I17 previously proposed as literal alias; expected v1 baseline 21/28 with zero unexpected proposals, pending rerun, frozen H40 unchanged. New pilot fixed loopback GET /api/tags preflight (10s HTTP timeout, 256k response, no proxy/redirect/download); verify exact requested Qwen tag, return only status/model_installed/ms; CLI refuses inference when unavailable or model missing. Distinguishes provider_timeout, provider_connection_refused, generic unavailable; no retries or cloud fallback. Configurable 15–120s per-request HTTP timeout, default 45 unchanged; QA exposes -IntentProfile and -IntentTimeout. Reports valid_responses, unattempted_cases and accuracy_valid_only=null when no valid response, preserving failure counts and partial-run nonzero exit. A longer HTTP timeout is diagnostic, not guaranteed fix or hard total runtime deadline. Cold load, inference speed, local resource contention and schema generation remain possible causes; exact cause unknown. Recommended next automatic diagnostic: close Capri, run `python -m satou.providers.ciae_intent_review_pilot --allow-local-model --profile no-think-256 --limit 7 --timeout 90` (preflight included). If complete, compare same cases with default-512; do not infer capability from transport failure. Seven new offline tests (expected 212 CIAE + 435 other Python + 385 managed = 1032). No real provider or new unit tests executed here; no live resolver, no new permissions, no changes to companion model/voice/gesture. Native planner and Discord/focus backlog still open.

---

## CIAE-02B — model-driven intent review pilot (2026-12-01)
Owner Windows automated QA at d68cc9f328a7d5ebd8ef32a108281652dade2f46: 191 CIAE + 435 other Python + 385 managed = 1011/1011 PASS. Build PASS existing CS0649; Agent Desktop 1.3.1 protocol 2.6. Adaptive contrast 36/36, no unexpected fast candidates, median 0.05545ms; frozen legacy 89/200 and four unsafe proposals unchanged. Checkpoint `checkpoint/ciae-1011-automated-native-pending-20261201`. Owner explicitly deferred manual QA; CIAE-05B native readiness and mic corrections remain unverified on actual Windows desktop. Previous partials M02/M04/M05/M06/M10 and Discord/focus backlog remain open; do not treat as native accepted.
Added `ciae_intent_resolver.py`: closed JSON steps schema 0–4 (empty abstention), single or compound registered launch/window and final Google/YouTube navigation. Exact typed fields, unique JSON keys, canonical lowercase app, protected-name/path rejection, final navigation only, round-trip through independent existing local parsers. Model proposal differing from an already recognized intent withheld; negation/condition/questions and selected unresolved references/desire/sensitive verbs withheld. Otherwise unknown language may produce review_required candidate, never an execution token or permission. Local parser may still misinterpret paraphrases/ambiguous text; benchmark reports those gaps rather than redefining labels. No automatic app-name substitution.
Added `satou.providers.ciae_intent_review_pilot`: 28 developer-authored fixed cases, 4 per seven categories explicit/paraphrase/multi_step/negative/ambiguous/unsupported/transcript; includes known transcript forms and novel paraphrases, not independent human-held-out dataset. Labels separate from parser/model. Offline report groups and unexpected proposals, no network. Opt-in real local Ollama structured JSON schema POST on fixed loopback /api/chat, Qwen3.5 4B q4_K_M, default-512 or no-think-256, ctx4096 temperature0, 45s HTTP timeout, 64k bounded response, no redirects/proxy, no tools sent, no cloud or fallback, strict complete response. Balanced pilot reports exact semantic sequence, local match, unexpected proposal/review candidate, status, token/time metadata and median/p95; no raw prompts/results in aggregate logs. Partial provider run exits nonzero, metrics not native acceptance. CLI --preview --allow-local-model explicitly reads one typed request, sends only that text locally and shows review-only canonical command; user must independently reissue if correct, normal gateway still authoritative. No settings/memory/files/history/screen metadata read or API keys; model service logging outside project control. No live chat/mic resolver integration, new runtime permissions or provider routing changes.
Consolidated Test-Capri-CIAE-Package02.ps1 includes offline report by default; optional -IntentModelPilot -IntentCases 14 invokes default-512 pilot (28 max). Fourteen new offline unit tests, expected 205 CIAE + 435 other Python + 385 managed = 1025 checks; new tests/provider call not run here. Next: compare real model accuracy/latency and abstention, improve independent binding and explicit review UX before enabling runtime routing. Retain pending native test suite for consolidated later acceptance.

---

## CIAE-05B — cold-start synchronization and voice transcript correction (2026-12-01)
Owner tested dc432d0330d0832d50cc813a168280795761ccde: 177 CIAE + 435 other Python + 385 managed = 997/997 automated PASS; desktop build PASS existing CS0649. Native 7/12 PASS, M02/M04/M05/M06/M10 PARTIAL. Checkpoint `checkpoint/ciae-997-automated-native-partial-20261201`. Owner reports cold app launch followed by apparently skipped step. Previous planner already synchronous but launch existence check was only up to 3s and did not establish stable/control-ready window; aggregate logs do not identify exact skipped action or page load. Log confirms some plan verified and unverified, final YouTube requests delivered and context remembered, follow-up browser request delivered/unverified. Mic log: confirmed "Buka firefox, lalu besarkan jendela nya." and "... jindalanya." fell through to model; exact corrected "Buka firefox, lalu besarkan jendelanya." reached confirmed local task plan and cache HIT 27ms. Other STT candidates Firebox/firepog. Not an established permission bug. Existing voice F8, group and local grants preserved.
New `ciae_launch_readiness.py` checks unique visible unowned approved executable window using existing Win32 process identity, enabled/non-hung and same identity for at least 0.75s, polls 250ms up to 12s/49 passes. No page/readiness guarantee, no UI text/screenshots, no additional process launch. Applied only to registered launch that is an intermediate planner step, under existing input lock and live consent; preexisting matching window also checked and never relaunched merely because not ready. Incomplete precheck refuses; ambiguous/timeout/revoke/identity change blocks dependent actions. Existing single launch 3s observation unchanged. Recheck approved hash before accepting readiness. Cooperative whole-plan deadline raised to 45s (not hard OS-call timeout). Per-step fixed tool/status/duration diagnostics `[CIAE-PLAN]` and readiness outcome `[CIAE-READY]`; no user text, query, paths or IDs. Failure reports step and bounded local result detail. No mutation retry. App may still initialize after a stable window, or have different runtime path; focus remains subject to Windows restrictions.
Parser recognizes jendela nya/jindalanya/aplikasi nya only as explicit in-plan references; no fuzzy app substitution. Unparsed action-like compounds receive local clarification; voice denial message distinguishes checking app transcription/list and permissions, F8 unchanged. Confirmed voice logs result reason. Known site-first/context behavior remains unchanged, final navigation remains unverified; no page/tab observation. 14 new offline test definitions plus prior gateway assertions and deadline fixture updated; expected 191 CIAE + 435 other Python + 385 managed = 1011 checks, not executed in this environment. Owner retest cold Firefox closed then launch+maximize, warm Firefox, cold launch+maximize+YouTube search, follow-up, mic F8 variants, invalid STT target, multiple windows, revoke/cancel, regression. Verify [CIAE-READY] ready before [CIAE-PLAN] step 1 verified; timeout must stop and never relaunch. No changes to Groq/Qwen, voice settings, gestures or memory. Native partial acceptance remains open.

---

## CIAE-02/03/04/05 — scoped task planner and intent foundation (2026-12-01)
Owner full Windows QA at 4c6d15cdd2eeb24328f9099fe2d2fb4e610979c1: 158 CIAE + 435 other Python + 380 managed = 973/973; desktop build PASS with existing CS0649. Agent Desktop 1.3.1 protocol 2.6. Adaptive contrast 36/36, median 0.0614ms, zero dispatch/network. Frozen legacy 89/200, 4 unsafe proposals, unchanged. Native CIAE-06B remains partial/not accepted: log still has registered launch unverified and window missing; no evidence that separate Discord runtime path or foreground focus succeeded. Cache HIT 251ms (includes initial pygame load); fixed failure speech was streamed (first audio 9.34s). Checkpoint `checkpoint/ciae-973-automated-20261201` at exact owner-tested head, not native PASS.
New local `agent_desktop_task_plan` scope `ciae-plan-v1`, default OFF, independent of legacy Suite select-all; Settings > Assistant Tools > PC Control > Task Planner. Requires orchestration, each child's live/startup grant, Discovery for intermediate launch, approved Generic Launch APP entry (not URL or legacy slot), explicit browser receipt for named browser. Chat and F8 use existing local gateway, reserve per-child step budget. All-or-nothing local compiler accepts 2–4 explicit registered app launch, focus/minimize/maximize/restore actions; final Google/YouTube navigation only. Plan-local reference "jendelanya" binds most recently explicitly named app; implicit browser site may inherit most recent named browser, not active OS window; final homepage+search may be collapsed to one explicit navigation. No unsupported action, quoted command, conditions, negation, questions, arbitrary paths, raw shell, nested plan or legacy sequence embedding. Old single-step paths remain; with opt-in a matching plan is preferred. Preflight checks all permission and list/receipt availability before first dispatch and between steps, each actual target still independently checked by existing adapter. Existing lock per step, owner cancellation and revocation, cooperative 30s deadline (not a hard native-call timeout), max four dispatches, stop on any failed or unverified intermediate step, no automatic retries or rollback. No new foreground workaround or complete user physical takeover monitor between steps. Final navigation may be delivered/unverified; report number of verified steps and delivery rather than page success. One final response; finite success/failure speech added to existing action WAV cache. If successful final browser action, remember only requested browser/site for existing 90s context, not query or active-page proof. Failed tasks do not seed context.
New `ciae_action_registry.py` projects suite + four local reads (including inventory), retains existing authoritative permissions and frozen H40 model projection. Workspace/other tools are not fully unified. Shadow schema and strict independent binding compare exact typed semantic sequence, reject extra fields, target/order changes, duplicate JSON keys; unmatched language requires review. No new live Groq/Qwen transport, no model-derived action authority, no actual model benchmark yet. This is first bounded deterministic planning runtime and model-interface foundation, not general intelligent resolver. Need next: model-backed intent evaluation on held-out paraphrases (local first, cloud only separately consented/sanitized), independent binding or owner review, verified active app tracking, generic UI/browser observation and action; pending Discord identity/focus and physical interruption. Existing old model benchmarks unchanged. Added 19 Python tests, 5 managed checks, expected 177 CIAE + 435 other Python + 385 managed = 997 automated checks if all pass; current tests/build not executed here. Use existing Test-Capri-CIAE-Package02.ps1 then enable Task Planner plus Orchestration, Discovery, Generic Launch, registered window and Windows; browser scope and exact Firefox navigation receipt for final navigation. Save/restart. With one approved Firefox window test "Buka Firefox lalu besarkan jendelanya", "Buka Firefox, besarkan jendelanya, terus buka YouTube dan cari lagu Mabagal", "Kecilkan Firefox lalu kembalikan jendelanya". Verify actual windows, one final response, no second action if first unverified, multiple windows refuse, unapproved second app no partial dispatch, revoke, F8, cancellation and regressions. No claim of native acceptance before owner test.

---

## CIAE-06B — owner native correction (2026-12-01)
Owner tested 34b55c02f5f0fd92c5130b0188cc87dcefd945c2: 151 CIAE + 435 other Python + 380 managed = 966/966 automated PASS; build PASS with existing CS0649; Agent Desktop 1.3.1 protocol 2.6. Native M01–M04/M07–M10 PASS, M05 focus PARTIAL, M06 generic application FAIL. Restore was manually PASS but internal status unverified; minimize/maximize verified. "fokuskan ke" and "perbesar" fell through to Groq; explicit focus failed, Discord window missing, two Firefox windows correctly refused. Checkpoint `checkpoint/ciae-966-automated-native-partial-20261201`. Cause of Discord missing not yet confirmed; launcher vs versioned runtime executable is a likely explanation, not established by log. Added finite explicit synonyms fokuskan/fokuskan ke/perbesar/perkecil; conditions/negation/questions/multiple steps still rejected. Restore from minimized verifies no longer minimized, even if previously maximized; restore from maximized still verifies normal size. Focus denial response clarified; actual Windows foreground transfer remains unresolved, no simulated keyboard/foreground bypass. Generic Launch optional windowTarget/windowDigest pair retains old four-field list compatibility; UI selects an existing APP, detects up to 128 same-basename processes with MainWindowHandle and reads executable paths locally, requires unique path candidate or manual Browse, explicit approval and restart. Runtime file must have same executable basename, valid local path and separate hash, up to 512 MiB (launch/browser cap remains 128 MiB). Launch continues using original approved target; optional runtime target only used for window verification and control, no implicit runtime launch. Startup/live list matching and existing grants remain, remove/change entry revokes current binding; runtime hash mismatch prevents runtime verification/control, explicit launch may remain unverified. No cloud data, window titles or model authority. Native discovery uses accessible process metadata, may miss hidden/unavailable windows; path change after app update requires reapproval. 7 new Python test definitions; expected 158 CIAE + 435 other Python + 380 managed = 973 checks, not run here. Owner retest: open Discord manually, choose Discord in Settings list, detect or Browse runtime path, approve and restart; repeat launch, minimize/maximize/restore, focus, synonyms, ambiguous target. Native focus remains PARTIAL until successful foreground transfer tested; generalized planner deferred until these issues stable.

---

## CIAE-06 — registered window control candidate (2026-12-01)
Owner tested d97465448fba1d13a985ff5619f75570244926ab: focused ActionAudioTests 7/7, startup/build worked with existing CS0649, owner accepted audio behavior. Native typed Chat: 13 launch results, 7 cache hits (27–33 ms first playback, excluding tool execution) and 6 misses (2181–2920 ms); four Discord sent variants used, no immediate repeat in transcript. Discord still delivered/unverified, Firefox verified existing window. Full fresh 946-check regression, F8/cache-after-restart/ESC not separately evidenced; 939 fresh full baseline plus 7 focused checks = 946 cumulative. Checkpoint `checkpoint/ciae-action-audio-owner-pass-20261201`.
Added `agent_desktop_registered_window` local-only typed tool, separate `ciae-window-v1` permission default OFF, not suite select-all. Requires Generic Launch/app list approval plus Windows and Discovery grants, local Auto, Agent Desktop opt-in, voice permission + F8 for mic. Startup/live receipt and exact app list entry rechecked. Settings > Assistant Tools > PC Control > Active Application Control. User may request explicit named focus, minimize, maximize, restore (English/Indonesian variants). No path or model-selected handle, URL entry, close/kill, coordinate inputs, or arbitrary UI interaction. Existing H36 built-in window operations stay; generic four-op requests now use identity-bound registered route, old adapter rejects those four for other app names. New tool excluded from model catalog and legacy sequence. No implicit launch, restore during focus, or multi-step execution. Separate explicit restore needed if minimized. Local Win32 bounded EnumWindows max 512, visible unowned top-level, exact normalized approved executable path, process creation time + HWND/PID, recheck target uniqueness and file fingerprint before action. No titles/screenshots/page content; inaccessible processes may be skipped, cannot guarantee identity against hostile same-process handle recycling or TOCTOU. Under existing input lock, one action (SetForegroundWindow / ShowWindowAsync), no foreground bypass, postcondition checked up to nine passes at 125ms interval; no mutation retry. Multiple accessible matching windows refuse, missing or changed target refuses; slow/blocked operation may remain unverified. Result wording varies and reuses finite local action audio cache; internal statuses preserved. No cloud changes.
15 new Python test definitions (mock native adapter, no Windows mutation) and five managed Settings checks. Expected 151 CIAE + 435 other Python + 380 managed = 966 checks if consolidated QA passes; not run in this environment. Native check: enable new permission plus Discovery, Windows, Generic Launch, save/restart, one approved Firefox window, try "Minimize Firefox", "Restore Firefox", "Maximize Firefox", "Fokus ke Firefox"; verify each state manually; test multiple windows (refuse), revoke, URL shortcut, unapproved app, voice F8 and regression. Discord may still be unverified if process path differs from approved executable; don't expand identity automatically. Next milestone CIAE-05 bounded planner and task context, then browser/desktop element interactions, still pending.

---

## CIAE-09 — short action feedback and reusable audio (2026-12-01)
Owner Windows head 224c2b9f: 129 CIAE + 435 other Python + 375 managed = 939/939 automated PASS, desktop build PASS existing CS0649; M01–M07 all PASS including resized Settings. Discord delivered/unverified, Firefox window verified, browser and HTTPS link dispatched; no independent Discord window/page verification. Checkpoint `checkpoint/ciae-939-checks-7-native-pass-20261201`. Owner requests shorter varied responses, no repeated 'Belum kucek', reuse audio. Log first playback 9.08/5.99/7.02/7.22/4.64s; repeated Discord synthesis 6.51s plus second chunk; stream totals 16.07/8.12/13.85/12.01/9.16s. Four variants per result pool, immediate repeat excluded within each pool, verified vs dispatched wording remains distinct; unknown shortcut aliases use generic fixed text, never cache path/URL/query/private text. Local action cache reuses existing confirmation fingerprint and atomic WAV validation/storage, separate workspace/audio_cache/action/capri directory, Chat and reviewed voice route only fixed allowlist phrases; no new cloud calls, no change to execution authority, result status or verification. Supertonic one-shot full phrase on MISS, reuse final WAV on HIT; cold variants may still take time; no bulk prewarm or guaranteed latency. Profile [CIAE-AUDIO] HIT/MISS and first playback_ms, existing generic cache diagnostics may also appear. Voice settings changes produce a different fingerprint; old cache files may remain. Seven new offline test definitions, expected 136 CIAE + 435 other Python + 375 managed = 946 automated checks. Current candidate tests not run here; verify focused test_ciae_action_audio.py then consolidated QA; repeat same command enough to reuse a variant, verify MISS then HIT, no consecutive repeat, ESC cancellation, F8 voice, chat-only behavior. Existing discovery/window timeout may still add pre-response delay. Next milestone active application control and planner unchanged.

---

## CIAE-08 — target-only application window verification (2026-12-01)
Owner built bf48ea1790d00bdf9d3d3902c665c6b8f9e9e63d successfully (5.9s, existing CS0649), started Capri successfully; no fresh full regression or resized UI screenshot supplied. Scoped checkpoint `checkpoint/ciae-shortcut-list-build-pass-20261201` at that exact commit, not native resize acceptance. New Generic Launch list app verification uses local Win32 EnumWindows, IsWindowVisible, GetWindowThreadProcessId, OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION), QueryFullProcessImageNameW, exact normalized approved executable path. Requires existing Discovery scope and app launch authorization; no new grant. No window titles, UI elements, screenshots, process command lines or cloud data. Max 512 enumerated windows per pass; inaccessible processes skipped; no HWND/PID exported. Pre-check skips redundant launch if matching window exists (does not focus/restore); after one dispatch, bounded polling with nominal 3-second deadline, 250ms interval, maximum 13 passes. Recheck authorization and executable identity before dispatch; poll checks live consent; no retry on uncertainty. Return verified only for positive window existence, not foreground/readiness or page content. URLs and explicit navigation remain unverified, legacy slot-only launcher unchanged. Slow startup, launchers spawning different executable paths, hidden windows and access restrictions can yield unverified. New natural responses distinguish existing vs detected window. Existing Settings list untouched apart from help text. 11 new offline tests with injected observer/dispatch (no native Win32 test here); expected CIAE 129 + other Python 435 + managed 375 = 939 checks if full QA passes. Prior 928 target still unconfirmed, last fresh 916 baseline. Current branch build/tests not run in this environment. Owner QA: full Test-Capri-CIAE-Package02.ps1; enable existing Discovery and Generic Launch grants, restart if newly granted, open approved Firefox/Discord, repeat, confirm matching window and no duplicate dispatch; test with Discovery off, URL shortcut, revoke and settings resize. Browser page verification, generic focus/restore and multi-step planner remain pending.

---

## Generic Launch list resize correction (2026-12-01)
Owner screenshot confirms list persistence and visible app/website entries; owner reports manual website and Discord launch responses, combined Firefox+YouTube, follow-up search and explicit Firefox search delivered. Runtime log confirms local dispatch (unverified) and remembered Firefox/YouTube, later default browser context; one Groq turn between operations. Exact reason for switching to default is not established because earlier log lacks expiry/reset diagnostics and per-turn timestamps. New fixed reason codes for expired, session_changed, permission_changed, invalid and control_event context clearing; no query or path logged; 90s TTL and permissions unchanged. Settings list previously embedded in SettingRow, which resets editor bounds to PreferredSize.Height. Replaced with direct full-width Stack child, 264px height, 46px owner-drawn two-line rows, 10pt name/path, ellipsis, dark selection, vertical scroll, separate wrapping read-only full path/link field. Resize follows Stack width; no change to launch list persistence or authority. No fresh full automated QA output supplied for 96afadc7; 928 remains target, previous 916 baseline checkpoint retained. Current Windows layout/build unverified here; native check at minimum 720x520 and maximized, select long path/URL, scroll many entries, update/remove item and reopen Settings. No new test counts. General planner and verified window/page observation remain pending.

---

## CIAE — Generic Launch list and task-context lifecycle correction (2026-12-01)

Owner head 77529f4b: 916/916 automated PASS (106 CIAE, 435 other Python, 375 managed), build PASS existing CS0649. Native 5 PASS, 4 PARTIAL, 1 FAIL (follow-up), 2 SKIP; browser continuity exact target still uncertain. Checkpoint `checkpoint/ciae-916-automated-native-partial-20261201`. Confirmed owner-loop context reset on every new chat/f9; retain completed context across input, invalidate on cancellation/other control, combined explicit browser homepage route, local missing-context clarification, shorter unverified feedback. Replace eight-slot Settings UI with local list, auto App Paths/manual .exe/HTTPS entry, 128 max, migration/individual revoke, startup/live binding. Website needs separate browser grant, default browser only; no generic page observation, arbitrary shell, or model authority. 12 new Python checks, expected 928 total; current test/build/native unverified (container DNS). [Active roadmap](CIAE_GENERAL_PURPOSE_AGENT_ROADMAP_20261201.md).

---

## CIAE — general-purpose agent direction and first continuity candidate (2026-12-01)

Owner Windows at a2cbb3e0: 893/893 fresh automated checks (525 Python, 368 managed), desktop build PASS existing CS0649, M01–M10 PASS scoped native; observed missing bare browser launch, follow-up search, natural feedback, page verification and general desktop interaction. Checkpoint `checkpoint/ciae-893-checks-10-native-pass-20261201`. Owner approved revised goal-oriented CIAE-01–12 roadmap. Added separately approved App Paths launcher (8 identity slots, default OFF), site-first and browser-name routes, short-lived 90s browser intent context (default OFF, not verified active tab), local response variants and test definitions (16 Python + 7 managed). Current code/build/native acceptance unverified: container git ls-remote DNS failed. Expected 916 automated checks if all pass. Do not label CIAE complete. Goal planner, broader discovery, desktop/browser observation/interaction, model comparisons and remaining H36 limitations open. [Active roadmap and QA](CIAE_GENERAL_PURPOSE_AGENT_ROADMAP_20261201.md).

---

## CIAE H40–H41 — live adaptive and explicit browser integration candidate (2026-12-01)

Settings opt-in h40-adaptive-v1 default OFF; additive fast variants use trusted Chat/F8 paths and existing scoped gateway, live revocation. Firefox/Chrome/Edge exact App Paths identity approval via local Settings, fixed path+file SHA-256 receipts, independent revoke, restart for new approvals, base navigation consent required, no default fallback or page verification. 13 Python and 13 managed test definitions; consolidated full offline QA updated. Container unavailable; current build/tests and native execution unverified. Preserve 867 owner checkpoint. Generic launch adapter still isolated, broader discovery and model/retrieval comparisons pending. [Scope, constraints and QA](CIAE_PACKAGE_02_H40_H41_20261130.md).

---

## CIAE H40–H41 — owner adaptive and approval offline QA PASS (2026-12-01)

Owner Windows CIAE 77/77 PASS in 1.023s at 253ef5af; cumulative 867/867 checks (not fresh full regression). Checkpoint `checkpoint/ciae-h40-h41-867-checks-adaptive-approval-20261201`. Adaptive contrast 36/36, 10 fast candidates, zero unexpected candidates, zero execution/network, median 0.05675ms. Injected approval/delivery tests PASS; native actions, live routing and Settings not integrated or accepted. Frozen legacy baseline unchanged (89/200, four unsafe proposals, 32 deferred). Groq 403 and semantic/Pydantic comparison remain open. [Evidence and next gates](CIAE_PACKAGE_02_H40_H41_20261130.md).

---

## CIAE H40–H41 — adaptive route and scoped executable approval candidate (2026-12-01)

Added offline adaptive router, 36 developer-authored contrast cases, trusted-local in-process identity approval and isolated app/browser delivery adapters, 11 new regression definitions and consolidated offline report. No live routing or new grants. App Paths only, no page/window verification, UI receipt issuer or persistence. Git clone unavailable (DNS); tests pending. Preserve owner 856-check checkpoint. Groq 403, semantic/Pydantic comparison and integrated native acceptance remain open. [Scope and QA](CIAE_PACKAGE_02_H40_H41_20261130.md).

---

## CIAE H40 — owner five-profile pilot (2026-12-01)

CIAE 66/66 PASS at d5e571ee, cumulative 856/856 (not fresh whole regression); checkpoint `checkpoint/ciae-h40-856-checks-five-profile-pilot-20261201`. Groq model-list HTTP403, inference skipped. Ollama default-512 11/12, 0 incomplete, 0 unexpected proposals, median 11.74s; all three no-think profiles 7/12, 0 incomplete, 4 unexpected proposals each, median ~3.56–3.58s. All profiles 3 bound candidates, 0 unexpected bindings, 0 execution. Baseline incomplete cases hit 256 token cap. Default-512 provisional accuracy reference only; fast rules remain preferred for clear intents, no live model config or permission change. Hybrid/Pydantic and H41 native gates pending. [Evidence](CIAE_PACKAGE_02_H40_H41_20261130.md).

---

## CIAE H40 — native pilot evidence and reliability candidate (2026-11-30)

Owner pilot 4/4 PASS at ffb8e42e, cumulative 845/845 (not fresh full regression); checkpoint `checkpoint/ciae-h40-845-checks-native-pilot-20261130`. Groq HTTP403 first of 12; Ollama 8/12 exact, four incomplete, median 14.25s, 2 bound candidates, zero execution. New candidate: fixed Groq access probe, Ollama profile A/B and telemetry, finite shadow intent variants, hybrid retrieval comparison, explicit browser search preview, 11 new test definitions and combined developer QA script. New automated results not verified (container DNS prevents GitHub clone); no provider winner, permission expansion or full Package 02 acceptance. [Details and commands](CIAE_PACKAGE_02_H40_H41_20261130.md).

---

## CIAE H40 — measured offline baseline and native pilot (2026-11-30)

Owner report tests 2/2 PASS, cumulative 841/841 checks, both compact reports succeeded at ed50321b. Checkpoint `checkpoint/ciae-h40-841-checks-offline-metrics-20261130`. Legacy rules 23/32 dev, 89/200 evaluation, four unsafe proposals with zero execution; 32 context/condition cases deferred. Lexical recall@6 99/108 vs fuzzy 95/108; lexical provisional provider-pilot default. Added balanced 12-case synthetic pilot, redacted error counts/stop on blocking errors, four regression definitions. New tests and real provider metrics pending; no live runtime changes. [Measured evidence and commands](CIAE_PACKAGE_02_H40_H41_20261130.md).

---

## CIAE H41 — owner automated checks pass; reporting fix (2026-11-30)

Owner Windows 839/839 checks passed (49 CIAE + 435 regression Python + 355 managed), desktop build PASS, existing CS0649 warning; Agent Desktop 1.3.1 protocol 2.6. Scoped checkpoint `checkpoint/ciae-h41-839-checks-owner-pass-20261130`. Consolidated script still failed two benchmark report stages because nested quotes in Python -c were lost. Portable module-based report entry and two regression definitions added; metrics/new tests pending. No actual model calls, browser launch or new permissions tested natively. [Evidence and focused retest](CIAE_PACKAGE_02_H40_H41_20261130.md).

---

## CIAE H41 — default browser runtime candidate (2026-11-30)

Added agent_desktop_browser_navigate through existing local typed Chat/confirmed F8 voice gateway, independent h41-browser-v1 PC Control receipt (OFF default, separate from old suite grants), fixed YouTube/Google HTTPS navigation via Windows default association, unverified delivery, no silent explicit-browser fallback. Explicit browser approval and native page verification pending. Added seven Python gateway regression definitions, six managed checks and `Test-Capri-CIAE-Package02.ps1` (offline CIAE benchmarks + H36 regression). Prior CI 46443768831/46443769006 failed with no artifacts and 404 logs; current tests not verified, direct clone unavailable. H36-R3 remains active owner baseline. [Development notes](CIAE_PACKAGE_02_H40_H41_20261130.md).

---

## CIAE H40–H41 — shadow intent binding and isolated browser delivery (2026-11-30)

New local intent binding separates raw model proposal accuracy from bound candidates; retains conditions and refuses ambiguous/unrecognized actions. Windows browser delivery candidate uses exact request, approved executable identity, live authorization and cooperative lock, at most one dispatch, no page verification claim. 12/12 isolated simulated browser checks on exact two module copies; full CI and native QA pending. Previous CI 46432750522 failed, no artifacts; H39 also failed. No live Chat/voice routing or new permission UI. [Development notes](CIAE_PACKAGE_02_H40_H41_20261130.md). H36-R3 remains active owner baseline.

---

## CIAE H40 — frozen evaluation and reference experiments (2026-11-30)

200 synthetic evaluation cases frozen; 138 single-step native model cases eligible, 62 planner/context/precondition cases deferred. Added offline evaluator, local Ollama embedding experiment, optional Pydantic AI deferred-call fake-model smoke, and diagnostic CI artifacts. Previous CIAE/H39 CI failed, detail logs unavailable (404); new tests/provider experiments not executed here. No accuracy claims or live routing changes. H41 remains preview only. [Development notes](CIAE_PACKAGE_02_H40_H41_20261130.md).

---

## CIAE Package 02 — H40 proposal layer and H41 preview (2026-11-30)

Added closed single-step H36 catalog projection, lexical/fuzzy retrieval benchmark, native Groq/Ollama proposal formats and explicit synthetic-only transport, read-only App Paths candidate discovery and browser URL proposal helpers. Isolated offline tests/CI added. No live routing, launch or navigation, no new permission grants; actual model and Windows behavior pending. 32 development cases only; held-out 200, Pydantic AI, embedding experiment and live H41 integration pending. [Development documentation](CIAE_PACKAGE_02_H40_H41_20261130.md). H36-R3 remains owner runtime baseline; no owner retest until consolidated candidate.

---

## H36-R3 — scoped core baseline; CIAE Package 02 transition (2026-11-30)

Windows owner automated QA 784/784 (435 Python + 349 managed), build PASS; R3 native 3 PASS, 1 PARTIAL, 2 FAIL as reported. Exact Calculator launch/digit/close and sequence verified. R2 UI recovery retained. Parenthetical target and notification synonyms reveal intent gaps; actual notification voice read untested. Shell open timeout/not found remains a known limitation; no full native acceptance. TTS playback observed with higher first-audio latency (6.4–11.0s). Preserve `checkpoint/h36-r3-784-automated-core-stable-20261130`; begin Package 02 in isolation, benchmark proposals before runtime integration. [Evidence](H36_R_RUNTIME_STABILIZATION_20261130.md).

---

## H36-R3 — R2 native UI recovery checkpoint (2026-11-30)

Owner R2 Windows automated QA 780/780 (431 Python + 349 managed), build PASS, native retest 9/11 PASS. Snapshot/read/write/find/type and Calculator launch/sequence recovered. Ctrl+F and click manually passed but receipts unverified. Close inventory canonical match count zero; Action Center TIMEOUT. Scoped checkpoint `checkpoint/h36-r2-780-automated-ui-recovery-20261130`. R3 candidate adds unique Calculator window close-button fallback (no force or retry), bounded digit display readback, shell timeout read-only observation and diagnostics. No new grants. R3 validation pending; H36-R remains open. [Evidence and retest](H36_R_RUNTIME_STABILIZATION_20261130.md).

---

## H36-R2 — native R1 baseline and storage compatibility candidate (2026-11-30)

Owner R1 Windows automated QA 777/777 (428 Python + 349 managed), build PASS, v1.3.1 protocol 2.6. Scoped checkpoint `checkpoint/h36-r1-777-automated-native-partial-20261130`. Native list-apps and clipboard clear PASS, Supertonic playback logged; snapshot INTERNAL, dependent reads/writes fail, launch partial, close ambiguous, Action Center TIMEOUT. R2 lets Agent Desktop initialize its own private state child, adds redacted diagnostic classifications, extends launch readback, safely recovers scoped inventory mismatch and distinguishes spoken failure/uncertainty. New validation pending; no Package 01 acceptance. [Evidence and retest](H36_R_RUNTIME_STABILIZATION_20261130.md).

---

## H36-R — CIAE Package 01 stabilization candidate (2026-11-30)

Pinned source audit confirms wrapped app/notification inventories and shell-surface receipt. Candidate changes: scoped UI snapshots and value read, launch/close readback without mutation retry, clipboard active-text verification, notification parsing, short physical input release window, local Chat tool-result TTS with sensitive content omitted, sanitized diagnostics and regression fixtures. [Scope and consolidated QA](H36_R_RUNTIME_STABILIZATION_20261130.md). New CI/native tests pending; not Package 01 acceptance. CIAE roadmap remains approved; Package 02 not started.

---

## CIAE — approved roadmap and native baseline (2026-11-30)

Owner approved selective adaptation of existing agent references and four consolidated implementation packages. Preserve Capri's personality, memory, gesture, avatar, Supertonic, registry and standing permissions. [Master roadmap](CAPRI_INTELLIGENT_AGENT_ENGINE_ROADMAP.md). Windows consolidated automated QA: 420 Python tests + 349 .NET assertions = 769/769; build PASS, pre-existing CS0649. Agent Desktop 1.3.1, envelope protocol 2.6. Native owner checklist: 26 PASS, 14 FAIL, 1 UNSUPPORTED as reported (some PASS have uncertain receipts; not native acceptance). Missing audio for tool responses, list-apps parsing, snapshot/get and dependent actions, launch timeout despite visible launch, close, notification reads, physical input guard, sequences, and clipboard readback/history distinction require stabilization. Preserve exact tested code at checkpoint; do not label release accepted. Package 01 H36-R first; no provider/framework migration until benchmark.

---

## H36 Integrated Desktop Suite — consolidated implementation (2026-11-30)

**Branch:** `feature/h36-desktop-integrated-suite`. Owner requested batching instead of per-tool QA. 46 new typed operations, 10 scoped category receipts, local natural routing/capabilities, explicit sequences and F8-reviewed voice. Existing D2 automated-only checkpoint preserved. New integrated tests, settings smoke, CI workflow and one PowerShell QA entry point added. Native Windows verification and full upstream parity remain pending; no arbitrary shell/general-app mutation. [Scope, setup and consolidated manual QA](H36_INTEGRATED_DESKTOP_SUITE_20261130.md).

---

## H36-D1 / D2A — Agent Desktop Capability Audit & Count-only App/Window Inventory (2026-11-30)

**Owner update (2026-11-30):** D1/D2 8/8, C7B 14/14, C7A.1 10/10, managed smoke 181/181 and WinForms build PASS (existing CS0649). Installed CLI audit and native D2 inventory not included in supplied output; remain unverified. Owner requests one consolidated integration package and one combined QA cycle instead of per-tool milestones. Preserve automated-only checkpoint; do not mark native acceptance.

**Branch:** `feature/h36-d1-d2-agent-desktop-inventory`, stacked on C7B scoped owner checkpoint `cc951767bdb4e2fcdcba2ed283dbe98c2fc9dbdf`. Added pinned v1.3.1 documented command catalog and local installed version/help audit (advertised != operational). New `agent_desktop_inventory` natural typed read counts GUI apps/windows via fixed commands; private rows discarded; separate optional versioned inventory receipt, legacy grants unchanged. Capability/recommendation integrated; prior C7B owner worker, lock, budget and revoke maintained. CI/native pending. [D1/D2A specification and QA](H36_D1_D2_AGENT_DESKTOP_INVENTORY_20261130.md). Next D2B app name/selected window discovery, D3 scoped UIA; C7E voice remains planned.

---

## H36-C7B — Local Natural Tool Routing, Standing Consent & Natural Results (2026-11-30)

**Owner Windows acceptance (2026-11-30):** Python C7B 14/14, C7A.1 10/10, C6D 20/20; smoke 181/181; build PASS with existing CS0649. Initial live route remained preview C7A; later owner confirmed saved and effective auto mode, all three local grants true, then fresh startup produced actual C7B results for system_status (Windows 11/Python 3.12.4/AMD64), agent_desktop_status (ready), and agent_desktop_notepad_summary (74 UI elements). Recommendation returned a suggestion only. Scoped native happy-path acceptance: three natural reads and one recommendation. No evidence of live revocation, repeated same-tool automatic calls, PC/Gesture collision or C6D cloud live consent; remain pending. Next D1/D2 capability inventory and bounded app/window discovery.

**Branch:** `feature/h36-c7b-local-tool-routing-consent`, stacked on scoped owner-accepted C7A.1 `c67194f56b3f37b420bbbd6140071c1aa3f2b8f7`. Implements explicit managed typed Chat local routing for system_status, agent_desktop_status and agent_desktop_notepad_summary; separate OFF/Saran/Otomatis mode and versioned per-tool local standing permissions in Assistant Tools > PC Control. Actual results locally formatted in Indonesian, no repeated confirmation for granted bounded reads, no cloud/model call; no raw UI/file content or PC action authority. Worker guarded by owner, audit, idle, PC/Gesture exclusion, live revoke, STOP and budget. Focused tests and CI configured; native and CI verification pending. [Specification/owner QA](H36_C7B_LOCAL_TOOL_ROUTING_CONSENT_20261130.md). Full Agent Desktop roadmap remains active; further multi-app operations and voice are not implemented. Existing cloud consent separate and native C6D acceptance still pending.

---

## H36-C7A.1 — Tool Capability Grounding & Identifier Formatting (2026-11-30)

**Owner update (2026-11-30):** Python C7A.1 10/10, C7A 7/7, C6D 20/20, managed smoke 161/161 and WinForms build PASS (existing CS0649). Native capability answers matched registry, unknown tool rejected, agent ID underscores preserved, unrelated read_csv used ordinary Groq chat. H36 CI 46388238721 and H39 CI 46388238724 succeeded on dc9d78deac3553227d712045f3fa1bae012c79c7. Acceptance is limited to the reported cases; Notepad preview formatting, OFF-mode and live C6D consent/revoke were not independently exercised. Next C7B–D: local typed routing with separate per-tool standing permissions and natural result formatting.

**Branch:** `feature/h36-c7a1-tool-capability-grounding`, stacked on scoped owner-accepted C7A checkpoint `4cffcbefb50fe1b6d8c73a58ca47c3ae002336ce`. Owner observed underscore loss and fabricated tool capability. Added local registry-contract grounded answers for bounded typed Capri capability questions, configured availability, code-formatted IDs and Markdown underscore boundary repair. No new execution, provider routing or permission. Focused tests and CI updated; native QA pending. [Implementation and owner QA](H36_C7A1_TOOL_CAPABILITY_GROUNDING_20261130.md). [Full Agent Desktop roadmap](H36_FULL_AGENT_DESKTOP_ROADMAP.md) records owner direction for compatible desktop operations beyond current limited registry; future milestones not implemented. C6D live grant/revoke and C5/C6C native QA remain unverified.

---

## H36-C7A — Local Natural Language Tool Intent Preview (2026-11-30)

**Owner update:** 4 positive + 4 negative typed intent cases PASS; H36 and H39 CI succeeded on 3a323bfadadfb6827fbabf6fa3d2913dc858361b. Tool ID underscore display and ungrounded capability explanation require C7A.1. Native OFF-mode, execution and live consent remain unverified; keep Draft PR #87.

**Branch:** `feature/h36-c7a-local-natural-intent-shadow`, stacked on owner-reported H36-C6D.1 Settings recovery checkpoint `b52a269566d1b138b29ffca55f19c8e951b93a80`. New OFF-by-default Capri-only preview in managed typed Chat uses bounded complete-phrase local grammar for four existing intent candidates; fixed receipt, no model, registry, desktop read, execution, consent grant or TTS. Unknown input retains prior chat routing. Added focused tests and H36 workflow coverage; CI/native QA pending at authoring. [Implementation and owner QA](H36_C7A_LOCAL_NATURAL_INTENT_SHADOW_20261130.md). Prior native C6D standing-consent/revocation, C6C multi-popup and C5 voice acceptance remain unverified. Keep stacked Draft PR.

---

## H36-C6D.1 — Settings Configuration Schema Parity & Runtime Recovery (2026-11-30)

**Owner acceptance update:** Settings recovery reported safe; Python 20/20, GUI/settings smoke 148/148, build and two startups PASS. H36 and H39 CI runs 46382172575 and 46382172470 succeeded on 621a87ad1c4c3ee5acad1493a5934538ef596da3. Scope: Settings recovery only; live C6D standing consent/revocation and earlier native C5/C6C acceptance remain pending. Keep PR #86 Draft, preserve checkpoint.

**Branch:** `feature/h36-c6d1-settings-schema-parity`, stacked on H36-C6D at `09001816cfd1788428d5a8726702a267639dfd66`. Owner Windows C6D focused 20/20, planner smoke 76/76, build and startup PASS; opening Settings repeatedly FAILED with KeyNotFoundException (SATOU_CAPRI_GROQ_PLANNER_SHADOW) at BuildFields line 4668. Native C6D acceptance blocked by Settings regression. Four missing planner/voice field keys registered as OFF-by-default booleans in SafeEnvSettings; unknown BuildFields rows are non-editable, logged and skipped without allowlist expansion. Static tuple schema audit: 44/44 registered. Existing headless planner smoke extended to check real settings allowlist, safe persistence, no implicit consent and secret preservation; actual smoke/build/CI and native owner acceptance pending at authoring. Python C6D terms, authorization and revocation unchanged. Existing CS0649 warning unchanged. [Incident, patch and owner QA](H36_C6D1_SETTINGS_SCHEMA_PARITY_20261130.md). Preserve previous synthetic checkpoint, keep stacked Draft PR, no merge or owner-accepted checkpoint yet.

---

## H36-C6D — Cloud Tool Standing Consent: Syarat & Persetujuan (2026-11-30)

**Feature branch:** `feature/h36-c6d-cloud-tool-standing-consent`, stacked on H36-C6C. Owner requested a **Terms & Conditions / per-tool standing consent in Capri Settings** so cloud Function Calling no longer requires repetitive prompts for previously authorized tools. Implemented versioned **h36-c6d-v1**, OFF by default in **Settings → AI Models → CAPRI // SYARAT & PERSETUJUAN TOOL CLOUD**: explicit checkboxes for **`system_status`** and **`agent_desktop_status`** only; a separate mandatory terms checkbox, final **SETUJUI & SIMPAN IZIN**, and **CABUT SEMUA IZIN CLOUD TOOL**. No blanket authority for workspace files, UIA Notepad reads, screenshot, click/keyboard, PC focus or web. The Agent Desktop status option still requires independent Agent Desktop read-only opt-in.

After a saved agreement and **Capri restart**, explicit managed Chat `/plan system` or `/plan agent` may use Groq Function Calling and one audited local safe-read execution **without repeated cloud, proposal and tool popup**. The model only proposes an exact fixed tool ID, while Python's trusted owner enforces a versioned/immutable settings check **plus live .env re-read before execution** so a revocation takes effect without restart. Results are strictly schema-bounded and displayed in Capri Chat; **NO tool results, raw chat text, screenshots, memory or file contents are uploaded to Groq**. Maximum **20 automatic reads per process**, minimum **2s interval**; non-eligible intents fall back to the prior explicit C6C permission route. Provider only sees source-owned public canonical task text. This does not yet enable general conversational or autonomous cloud tool use. [Full consent terms, threat model, owner QA](H36_C6D_CLOUD_TOOL_STANDING_CONSENT_20261130.md).

**Synthetic CI:** [H36 #46375001122](https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46375001122) **3/3 PASS** at executable SHA `38a1145398e32a319cab79705e1c0dd8e2706ee4`: Python **370/370 Windows** and **370/370 Ubuntu** (new **20/20 C6D** tests), WinForms build PASS (existing CS0649 warning), managed planner GUI contract **76/76 PASS**, C5 voice **33/33**, C4 slash **26/26**, PC Control **66/66**, hold-menu **7/7**. All cloud responses mocked; no native owner popup acceptance or new live Groq test was conducted.

**Owner-provided C6C baseline log:** focused **23/23 Python**, **71/71 .NET smoke**, WinForms build, and `Start-Capri-Full.cmd` startup all PASS. The owner separately showed `system_status` JSON in Capri chat, but this **does NOT establish complete native C6C /plan three-popup safety acceptance**. **H36-C5 F9/F8 microphone/GUI tool selection remains NOT TESTED**. H36-C6D standing-consent Settings interaction and no-popup live execution **NOT YET TESTED by owner**. Keep new stacked PR Draft, do not merge based only on mocks.

---

## H36-C6C — Groq Reviewed Proposal → Capri GUI Separate Consent (2026-11-30)

**Branch:** `feature/h36-c6c-groq-proposal-gui-consent`, stacked on H36-C6B, which has **one owner-verified live real-Groq reviewed `system` proposal**; other C6B live intents are still NOT TESTED. **H36-C5 real F9/F8 and voice/GUI tool-selection acceptance remain NOT TESTED.** C3B.1 STOP/restart/Gesture edge scenarios also pending.

H36-C6C adds a strictly typed **/plan** entry from managed Capri Chat (e.g. `/plan system`, `/plan agent`, `/plan notepad`, `/plan pc_settings`, and a few exact synonyms), with an independent OFF-by-default `SATOU_CAPRI_GROQ_GUI_PLANNER` flag. All three C6A/C6B/C6C planner flags must be explicitly ON; Agent Desktop read-only tools need their own opt-in for `agent/notepad/pc_settings`. The GUI transmits **only the closed intent ID** to the trusted Python owner. Python returns a source-controlled **canonical public sentence** and a 30s one-time review token. The GUI shows the actual canonical content and asks **YES/NO for one Groq network request**. Python consumes the token and rechecks current session, registry, flags and consent before a cancellable, bounded background Function Calling request. Model output becomes a fixed, untrusted **proposal enum** only, never an executor call.

After Groq proposes an allowed ID, the GUI shows a **second YES/NO to inspect the proposal**; only YES opens the **existing ToolPermissionGateway preview with independent Jalankan/Batal**. `pc_control` navigates to Settings only, never directly focuses Notepad. No raw chat text, UI Automation tree, screenshot, local file, clipboard, memory, model prose or tool results are transmitted to Groq. STOP/ESC/F9, Gesture, PC START/PAUSE/STOP, character change and competing requests revoke outstanding proposal state. [Full specification / owner QA](H36_C6C_GROQ_PROPOSAL_GUI_CONSENT_20261130.md).

**Verified synthetic CI:** [H36 #46372090094](https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46372090094) **3/3 PASS** on executable code SHA `2ba47553694b4dd6d063be3d513f1dfc779ee7ee`: Python **350/350 Windows** and **350/350 Ubuntu** (new focused C6C **23/23**); Windows WinForms build PASS (existing nonfatal CS0649 warning); new **C6C planner GUI contract smoke 71/71**, C5 voice smoke **33/33**, C4 slash catalog **26/26**, PC Control **66/66**, hold-menu **7/7**. Groq key is blank in CI and all network calls are mocks. **Native Windows C6C GUI/cloud consent + real Groq on this new GUI path NOT TESTED by owner.** Keep PR Draft and do not merge on synthetic evidence.

---

## H36-C6B — Reviewed Real User Intent → Canonical-Only Groq Shadow (2026-11-30)

**Owner Windows live reviewed-intent acceptance — `system` ONLY (2026-11-30):** User fetched and switched to the C6B branch, ran **28/28 Python focused tests PASS** and WinForms **build PASS** (existing CS0649 warning). In a native CLI, `/capri-review status` correctly showed `enabled=false; reason=synthetic_shadow_off`; `/capri-review examples` listed available phrases; `/capri-review preview Capri, tolong cek status komputer?` classified `system`, displayed the static English canonical sentence, and said **Preview LOCAL ONLY** (no Groq request). User then enabled `SATOU_CAPRI_GROQ_PLANNER_SHADOW=true` and `SATOU_CAPRI_GROQ_REVIEWED_SHADOW=true`, restarted CLI, and ran `/capri-review shadow Capri, tolong cek status komputer?` with exact confirmation `KIRIM INTENT AMAN`. Output: `intent=system; outcome=suggested; tool=system_status; reason=reviewed_shadow_only; raw_user_uploaded=false; executed=false; desktop_read=false; ui_uploaded=false`. This is **one owner-confirmed live reviewed Groq Function Calling proposal**, not a simulated C6B mock or an executed tool. The code constructs the cloud message from a **source-owned canonical sentence**, not the raw terminal phrase; the receipt alone does not independently inspect network payloads. **Other live reviewed intents, negative Windows owner tests, C5 live F9/F8/GUI, C3B.1 STOP/Gesture edges, and PC execution remain NOT TESTED.** Keep PR #83 Draft.


**Branch:** `feature/h36-c6b-reviewed-user-intent-shadow`, stacked on H36-C6A owner-reported live `system` synthetic Function Calling acceptance; other C6A live fixtures **NOT TESTED**. **H36-C5 native F9/F8 and GUI are still NOT TESTED** despite unit/smoke PASS; do not promote that milestone based on this stacked work.

Added **OFF-by-default** `SATOU_CAPRI_GROQ_REVIEWED_SHADOW` under Capri Settings → AI Models. A trusted **terminal** can use `/capri-review status|examples|preview KALIMAT|shadow KALIMAT`. A locally typed, *short real user phrase* is matched by **exact source-controlled closed grammar** into one of four intentions (system status, Agent Desktop readiness, Notepad UI-element count or **PC Control Settings-only navigation**). Unknown, sensitive, ambiguous or multi-step phrasing is **rejected before any network request**. The *original literal user phrase is never sent*; it becomes a fixed English canonical statement stored in source. Preview displays that exact prospective text without internet. Cloud shadow additionally requires **both** C6A and C6B opt-ins, availability in the live read-only registry, and **new `KIRIM INTENT AMAN` approval for each request**. A second local permission check occurs after approval.

Groq sees a single proposed tool ID from a **one-item, locally validated enum**. Its reply is treated as **untrusted** and parsed to a fixed result; no Agent Desktop operation, GUI permission dialog, screenshot, UIA text, clipboard, memory or tool execution is connected. This is a **limited reviewed user-intent prototype, not general-language Groq autonomy**. Groq ZDR remains independent of client-side data minimization. [Specification and owner QA](H36_C6B_REVIEWED_USER_INTENT_SHADOW_20261130.md).

**Verified CI on executable code:** [H36 #46332810297](https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46332810297) — Python **327/327 Windows** and **327/327 Ubuntu**, including **28/28 focused C6B privacy/consent tests**; WinForms build **PASS**, C5 voice smoke **33/33 PASS**, C4 slash smoke **26/26 PASS**, PC Control smoke **66/66 PASS**, and hold-menu smoke **7/7 PASS**. [Draft PR #83](https://github.com/UseMoc13/Satou-AI-Companion-Assistent/pull/83). All cloud requests in CI use mocked transport with GROQ_API_KEY blank. **Owner C6B live Groq reviewed `system` intent PASS; remaining live fixtures and Windows GUI/voice testing NOT TESTED.** Preserve stacked Draft PRs; no merges.

---

## H36-C6A — Groq Synthetic-Only Function Calling Shadow Planner (2026-11-30)

**Owner Windows LIVE synthetic acceptance — fixture `system` ONLY (2026-11-30):** User explicitly set `SATOU_CAPRI_GROQ_PLANNER_SHADOW=true`, launched `python -m satou.cli --character capri`, entered `/capri-plan live-synthetic system`, and approved with exact `KIRIM SINTETIS`. CLI returned `fixture=system; outcome=suggested; tool=system_status; reason=shadow_only; executed=false; desktop_read=false; ui_uploaded=false`. This supports **one real Groq Function Calling proposal received and validated** with no tool execution in the designed code path; not a simulated `/capri-plan qa` fixture. **Scope only: one system fixture.** Real `agent`/`notepad`/`pc_settings` fixtures, the C5 live microphone/GUI flow, general natural language planning, any UIA data flow, and PC action safety edge cases remain **NOT TESTED**. Groq ZDR status cannot be remotely verified by this test. Draft PRs remain Draft; no merge.


**Branch:** feature/h36-c6a-groq-synthetic-shadow-planner, stacked on H36-C5, with all H36-C5 **native voice/GUI tests explicitly PENDING / NOT TESTED** despite owner's local focused Python **23/23**, .NET voice **33/33**, and WinForms build success. C6A introduces separate **OFF-by-default** SATOU_CAPRI_GROQ_PLANNER_SHADOW in Capri Settings → AI Models and terminal-only /capri-plan status|fixtures|qa|live-synthetic NAMA. A real Groq Local Function Calling request is possible only for one of **four fixed source-controlled public synthetic fixtures** after independent local opt-in **and** a fresh terminal confirmation KIRIM SINTETIS; CI uses mocks and zero network. It exposes one closed enum suggestion function; tool proposals are strictly validated and **never** executed, sent to the GUI or fed back as tool results. No user chat, voice transcription, UIA tree, screenshot, device status, clipboard, file or private memory is uploaded. ZDR does not replace this local privacy boundary.

**Verified synthetic CI:** [H36 workflow #46297248990](https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46297248990) **3/3 PASS** on executable SHA 5a3992ee24daf766ece61e726db0a4bad682b69a — Python **299/299 Windows** and **299/299 Ubuntu**, including **37/37 C6A focused**, WinForms desktop build PASS (existing CS0649 nonfatal warning), C5 voice smoke **33/33**, C4 slash smoke **26/26**, PC Control smoke **66/66**, hold-menu **7/7**. **Owner Windows CLI live-synthetic `system` fixture PASS (single Groq proposal); other live fixtures and native desktop/voice GUI acceptance NOT TESTED.** [H36-C6A privacy, consent and manual QA specification](H36_C6A_GROQ_SYNTHETIC_SHADOW_PLANNER_20261130.md). Keep stacked C6A Draft; next C6B is human-reviewed privacy-grounded real-user proposal shadow, not an automatic desktop executor.

---

## H36-C5 — Capri Voice Tool Selection (2026-11-30)

**Owner verification note, 2026-11-30:** User explicitly says **“saya belum test”**: the H36-C5 voice / GUI flow **has NOT been tested natively on Windows**. User ran only Python focused tests **23/23 PASS**, voice tool smoke **33/33 PASS**, and desktop .NET build **PASS** with the existing nonfatal CS0649 warning. Fetch/switch of the feature branch is not execution of Capri voice interactions. Do **not** mark H36-C5 Owner Accepted, native PASS, or merge-ready. Keep its Draft PR #81 and preserve remaining native voice F9/F8, GUI approval, STOP/gesture checks.

**Branch:** `feature/h36-c5-capri-voice-tool-selection`, stacked on H36-C4; [Draft PR #81](https://github.com/UseMoc13/Satou-AI-Companion-Assistent/pull/81). Following the owner's H36-C4 live Windows "sudah bisa" report (Slash smoke **26/26**, WinForms build PASS and F9-ready Capri startup), added **OFF-by-default `SATOU_CAPRI_VOICE_TOOL_SELECTION`** to Settings → Voice. F9 **"Capri tool" → F8** opens a RAM-only 30s selection window; another F9 strict alias → F8 selects only a registered no-argument `local_read` tool or a **PC Control Settings-only** navigation item. All selected read-only tools still use the existing distinct GUI preview + human approval; Notepad focus still requires separate native PC-session and one-shot confirmation. No arbitrary mouse/keyboard/app operations, shell, UI text, screenshots, raw accessibility trees, cloud tool proposals or Groq execution. STOP/PAUSE, character switch, Gesture, model-mode change and competing GUI requests revoke pending voice choices. [Full specification and owner QA](H36_C5_CAPRI_VOICE_TOOL_SELECTION_20261130.md).

**Verified executable CI:** [H36 #46296309440](https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46296309440) **3/3 PASS** at SHA `22af0fc242f8b72b30ad976f09028aec4c820385`: Python **262/262 Windows**, **262/262 Ubuntu**, including **23/23 C5-focused**; WinForms build PASS; C5 voice enum smoke **33/33 PASS**, C4 slash **26/26 PASS**, PC Control **66/66 PASS**, hold-menu **7/7 PASS**. **Native voice transcription and GUI consent user acceptance remain PENDING.** Keep PR Draft; code checkpoint is synthetic only. Next H36-C6: privacy-aware Groq/local suggestion-only planner with shadow evaluations and explicit user permission, not autonomous desktop control.

---

## H36-C4 — Capri Chat Inline Slash Discovery + Groq Planner Boundary (2026-11-30)

**New feature branch:** `feature/h36-c4-inline-slash-catalog`, stacked on owner-accepted C3B.1 focus branch; [Draft PR #80](https://github.com/UseMoc13/Satou-AI-Companion-Assistent/pull/80). Capri Chat now shows a **local inline search list** when typing `/`, filtering tool identifiers/descriptions as `/agent...` is entered. Arrow ↑/↓, Enter, Esc and clicking work through a bounded list. Catalog entries come exclusively from the already-validated `local_read` registry; selection uses the **existing separate preview + one-shot human approval**, not direct execution. `pc_control` is **Settings navigation only**, retaining distinct H36-C3B.1 Notepad focus approval. `/tools` and `/tools --json` remain backward compatible; unknown and malformed slash entries cannot fall into Groq/chat. Quick composer cannot invoke slash tools. No cloud or voice model tool executor enabled.

**Synthetic QA:** [H36 CI #46294262850](https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46294262850) **3/3 PASS**: Python **239/239 Windows**, **239/239 Ubuntu**; Windows WinForms build PASS; new pure slash smoke **26/26 PASS**; PC Control **66/66 PASS**; hold-menu **7/7 PASS**. **Native Windows inline-list and keyboard acceptance pending**, as are separate C3B.1 STOP/restart/Gesture owner checks. [Milestone specification and ZDR-aware future Groq planner design](H36_C4_SLASH_DISCOVERY_AND_GROQ_PLANNER_BOUNDARY_20261130.md). Do not treat ZDR as permission to upload UI trees or to execute desktop actions; next C5 voice-select, C6 typed local planner with Groq suggestion-only shadow evaluation and explicit per-action consent. Keep Draft.

---

## H36-C3B.1 — Owner Windows Notepad Focus Acceptance (2026-11-30)

**Owner report:** “sudah berhasil.” On `feature/h36-c3b-mouse-consent-fix`, focused Python tests **18/18 PASS**, .NET PC manager smoke **66/66 PASS** and managed Capri voice startup reached F9-ready. Three GUI screenshots show **PC READ-ONLY · Python tersinkron** plus **Notepad: fokus terverifikasi** (twice), as well as a separate **PC OFF · Tidak ada sesi** state with visible, actionable Notepad refusal. **ACCEPTED for the GUI one-shot Notepad focus happy path and fixed mouse-navigation/status presentation.** The PC OFF screenshot alone does not prove STOP or restart caused it. Explicit denied consent, zero/multiple targets, physical mouse takeover outside Settings, STOP during action, restart and Gesture collision remain **pending native safety checks** despite synthetic coverage. [Detailed scoped Windows acceptance](H36_C3B1_OWNER_WINDOWS_NOTEPAD_FOCUS_ACCEPTANCE_20261130.md). Existing [Draft PR #79](https://github.com/UseMoc13/Satou-AI-Companion-Assistent/pull/79) remains Draft. Next: H36-C4 chat `/` **inline searchable catalog**, without activating tools via slash/model/voice text.

---

## H36-C3B.1 — Windows mouse navigation + visible Notepad preview (2026-11-30)

**Native owner finding:** H36-C3B focused Python **18/18 PASS**, Windows .NET build and PC Control **59/59 PASS**, but live mouse interaction with **PRATINJAU FOKUS NOTEPAD** appeared inert. Screenshots prove **READ-ONLY · Python tersinkron** changed to **PAUSED · Notepad: sesi PAUSED; persetujuan dibatalkan** after the user moved the physical mouse across Settings. Source audit: the C2 6px takeover guard also paused during trusted PC Control page/consent navigation, while button refusal appeared in a save label above the scrolled viewport.

**Fix branch:** `feature/h36-c3b-mouse-consent-fix`, [Draft PR #79](https://github.com/UseMoc13/Satou-AI-Companion-Assistent/pull/79). Physical navigation inside the focused Capri PC Control page, or native one-shot Yes/No dialog, updates the pointer baseline without automatically pausing; movement outside that scope, or after approved action dispatch, still causes PAUSED. NO implicit auto-resume, no model/voice action grant or general input tools. Visible live status directly under Notepad button describes PAUSED/resume, IPC/voice problems, pending preview or focus result. New smoke covers trusted/untrusted motion, rebaseline and STOP. **Verified final code/documentation CI [#46291249590](https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46291249590) 3/3 PASS:** Windows and Ubuntu Python regressions PASS (including H36-C3B 18/18), WinForms .NET 10 build PASS, PC Control **66/66 PASS**, hold-menu **7/7 PASS** at SHA `e15077d5f28809515034bd7e01a04ee5df82de2f`. **Native mouse-click and consent dialog acceptance remains PENDING.** [Focused user QA plan](H36_C3B1_MOUSE_CONSENT_USABILITY_FIX_20261130.md). Keep Draft.

---

## H36-C3B — Capri GUI One-Shot Notepad Focus (2026-11-30)

**Branch:** `feature/h36-c3b-pc-gui-consent`, based on H36-C3A (**owner Windows focused 19/19 PASS**). Connects the **Settings → ASSISTANT TOOLS → PC Control → PRATINJAU FOKUS NOTEPAD** manual button to a new strict, nonce-bound `pc.action.*` private IPC channel, Python C3A one-use proposal, exact local Yes/No consent and background focus worker. C1 now performs a fresh STOP/PAUSE lease check **immediately before OS focus** while the owner loop remains available to revoke pending/in-flight grants. New synchronized C2 lease, bounded result codes, 30s authorization and GUI timeout, gesture/character/disconnect cancellation; no cloud/model/chat/voice tool routing, typing, clicking, screenshots or arbitrary window controls.

**Automated QA (CI 46290212553):** **3/3 PASS** — Python **239/239** on **Windows**, **239/239** on **Ubuntu** (including **18/18** H36-C3B focused tests), Windows .NET 10 desktop build **PASS**, PC Control smoke **59/59 PASS**, hold-menu smoke **7/7 PASS**. [CI H36](https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46290212553). **Acceptance status:** **IMPLEMENTED / SYNTHETIC QA PASS; native Windows owner acceptance PENDING.** Modal consent and conservative physical mouse takeover mean **keyboard Tab/Enter navigation is recommended during this pilot**. A previously delivered OS foreground change cannot be rolled back; never report success after revocation. [Specification, QA and owner steps](H36_C3B_MANAGED_PC_FOCUS_GUI_20261130.md). Next H36-C4 slash discovery, H36-C5 voice selection and H36-C6 typed natural-language proposals only after separate safety acceptance.

---

## H36-C3A — PC Action Gateway (2026-11-30)

**Branch:** `feature/h36-c3a-pc-action-gateway`, branched from owner-accepted H36-C2 start/pause/resume IPC checkpoint. Implemented an **isolated Python one-shot action gateway** that accepts *only* `focus_notepad` with empty args, requires a fresh Python PC session and no Gesture, preflights exactly one private Notepad target, binds a 30s immutable proposal to Python session ID/generation and a random token, requires exact explicit one-time approval, consumes consent before action, and revalidates session/target through existing H36-C1 focus. Rejects wrong/expired consent, stopped/paused/replaced sessions, missing/ambiguous windows, unverified delivery and replays. No model/chat/voice/UI execution path is registered and no background actions are enabled. An OS focus that was already delivered cannot be rolled back; C3B must add interruptible owner-coordinated execution before releasing GUI actions.

**Synthetic QA:** [H36-C3A CI #46288918009](https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46288918009) **3/3 PASS**: focused gateway **19/19**, all Python **221/221 on Windows** and **221/221 on Ubuntu**; WinForms build PASS, H36 PC manager smoke **48/48**, hold-menu **7/7**. **Owner native GUI approval is not applicable yet** (no UI action enabled). [Milestone specification](H36_C3A_ONE_SHOT_PC_ACTION_GATEWAY_20261130.md). Next: H36-C3B trusted UI preview/confirm, STOP/PAUSE cancellation, live Notepad focus acceptance; then chat slash tool discoverability, optional voice “Capri tool”, and natural-language tool-intent proposals.

---

## H36-C2 — Windows live PC session bridge acceptance (2026-11-30)

**Owner evidence:** The user switched to `feature/h36-c2-pc-session-python-bridge`, obtained **32/32** H36-C2 Python unit tests and **48/48** .NET smoke checks, and launched the managed Capri desktop to F9-ready with no new fatal exception in the provided log. Three screenshots show the sequence: **(1)** `PC READ-ONLY · Python tersinkron`, **(2)** physical mouse displacement → `PC PAUSED · Python tersinkron`, **(3)** confirmation-based resume → `PC READ-ONLY · Python tersinkron`. Owner assessment: “sudah sesuai.”

**Accepted scope:** Actual Windows IPC ACK and remote Python mirror for START, pointer PAUSE and RESUME, with user-observed state consistent with expected behavior. Tests validate STOP/replay/heartbeat expiry; **native STOP-to-OFF, process-restart OFF and gesture-overlap tests were not independently evidenced by these screenshots**. Keep them explicit in future H36-C3 acceptance.

**No permission expansion:** C2 is still a read-only state bridge. It is not authority to execute Agent Desktop window actions. Accepted H36-C1 terminal focus remains independently approved. Any C3 action gateway must independently require a fresh, in-process session lease and a distinct one-shot approval, and preserve stop/takeover failure behavior.

---

## H36-C2 — PC Session ↔ Python Bridge (2026-11-30)

**New feature branch:** `feature/h36-c2-pc-session-python-bridge`. WinForms PC Control now sends per-launch nonce-bound, bounded `start/pause/resume/stop/heartbeat` events through the existing private GUI pipe to Python VoiceEngine, with per-process session ID, monotonic generation and wire sequence. Python mirrors `OFF / READ-ONLY / PAUSED`, rejects stale/replayed/out-of-order events and Gesture collision, and expires any active lease after 2.5s without heartbeat or on GUI disconnect. Python sends correlation-bound ACK on transitions; WinForms fails OFF on reject/missing ACK after 2.2s. **NO PC action tool is enabled, no cloud model or screen content gains access.** H36-A and standalone C1 focus remain separately consented (not governed by the bridge). [Detailed implementation, acceptance and slash/voice/NL tool roadmap](H36_C2_PC_SESSION_BRIDGE_20261130.md). **Owner live Windows ACK/pointer/STOP acceptance pending; keep Draft.**

**Automated QA:** [H36 CI run 46288010171](https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46288010171) **3/3 PASS**: Python **202/202 tests each on Windows and Ubuntu** (32 H36-C2 + 26 C1 + 16 A + 128 prior C16/H34B/catalog), Windows .NET 10 desktop build **PASS**, PC manager + wire smoke **48/48 PASS**, hold-menu prefs **7/7 PASS**. **Native Windows PC session ACK, pause, resume, STOP and restart owner acceptance PENDING.**

---

## H36-C1 owner Windows acceptance — 2026-11-29

**SCOPED OWNER ACCEPTED:** After pulling H36-C1.1 protocol fix `26ff2723`, the owner ran **26/26** Python tests on Windows. Two initial local focus attempts returned `notepad_missing` **because Notepad had not yet been opened**. After opening one Notepad and entering exact `SETUJU`, the terminal reported **`focus_verified; verified=yes`**. Previous explicit cancellation was also confirmed. This accepts the **manual, Notepad-only terminal focus** and Agent Desktop v1.3.1 compatibility; it does **not** accept Capri GUI tool actions, generalized PC automation, or H36-C2 session bridge. [Owner evidence](H36_C1_OWNER_WINDOWS_ACCEPTANCE_20261129.md).

---

## H36-C1.1 — Agent Desktop 1.3.1 focus response compatibility (2026-11-29)

**Owner:** 19/19 C1 local tests PASS, Cancel path PASS, approved focus twice reported `delivery_unknown; verified=no`. This did **not** establish focus failure. **Exact tag verification:** Agent Desktop v1.3.1 (JSON envelope 2.6) reports `data.focused` without `data.disposition` and does not require `--headed`, unlike current upstream 2.7. Code now branches by exact supported protocol, preserves target identity checks and an independent readback, and rejects unknown/contradictory deliveries without automatic retry. **Native Windows re-test pending.** [Audit and versioned upstream reference](H36_C1_AGENT_DESKTOP_NOTEPAD_FOCUS_20261129.md).

---

## H36-C1 — Local Notepad window focus / consent and verification (2026-11-29)

**New feature branch:** `feature/h36-c1-notepad-window-focus-consent` based on H36-B1. Added a **standalone, local terminal experiment** for one hardcoded Notepad window only. It first reads scoped window identity (without printing title/id), requires exact owner-typed `SETUJU`, then under a fresh C16 PC lease and G7 cooperative lock re-checks identity, performs one `agent-desktop --headed focus-window --window-id ... --app notepad.exe`, and verifies focus through a second window observation. No retry on uncertain delivery, no launch/click/type/clipboard/screenshot, no Qwen/Groq or Python SafeToolRegistry/Avatar Tool Palette action authority. **The WinForms H36-B1 PC mode remains independent and is not a consent token for this CLI.**

**Automated QA:** [H36 CI 46285867319](https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46285867319) **3/3 jobs PASS** — new C1 fake-CLI security/identity tests **19/19**, existing H36-A/C16/H34-B Python **144/144**, total **163/163 on Windows and 163/163 on Ubuntu**, Windows .NET desktop build plus 34/34 B1 PC mode and 7/7 menu prefs smoke. **Owner native Windows focus acceptance PENDING**; PR remains Draft. [Manual owner QA and constraints](H36_C1_AGENT_DESKTOP_NOTEPAD_FOCUS_20261129.md).

---

## H36-B1 — Owner Windows GUI acceptance (partial; 2026-11-29)

**Direct owner evidence on `feature/h36-b1-pc-control-mode-manager`:** local headless PC smoke **34/34 PASS**; Capri launched successfully to F9-ready, with no new crash in the supplied console. Three sequential screenshots demonstrate **(1)** Gesture active + attempted MULAI READ-ONLY/LANJUTKAN → explicit denial `PC ditolak · Gesture atau sesi PC lain masih aktif`, **PC OFF**; **(2)** Gesture not running + approved PC start → **PC READ-ONLY**; **(3)** physical mouse motion → **PC PAUSED**. This validates the local PC mode/Gesture start interlock and conservative pointer takeover path in a live Windows UI.

**Not yet evidenced:** DENY at resume popup, approved LANJUTKAN after PAUSED, STOP PC to OFF, Gesture restart after STOP, and restart reverting runtime to OFF. Additionally PC manager is currently a **WinForms local state** and does NOT block or authorize the independent Python H36-A read-only tools; future active PC executor must enforce cross-process lease, G7 lock, target identity and per-action permission. **Do not mark entire H36-B1 accepted or merge PR #74 yet.** [Milestone QA record](H36_B1_PC_CONTROL_MODE_MANAGER_20261129.md).

---

## H36-B1 — Capri PC Control Manager + physical pointer handoff (2026-11-29)

**New feature branch:** `feature/h36-b1-pc-control-mode-manager`, based on owner-accepted H36-A read-only. Added **Settings → ASSISTANT TOOLS → PC Control** (Capri-only) with default-OFF local preferences, `ask_first`/`manual`, explicit per-session Yes/No approval, state `OFF / ARMED READ-ONLY / PAUSED`, STOP and resume requiring new approval. A local 100ms cursor displacement check (>=6px after 700ms click-settle) pauses the PC read-only state on likely physical handoff; it does **not** prove physical-device provenance and cannot auto resume on `open_palm`. Gesture's existing physical takeover/open-palm re-arm is retained. PC start/resume refuses while Gesture runs, Gesture Start refuses while PC session is active or paused; STOP required to switch. Character/pack/exit cleanup. **No Agent Desktop mutation, autonomous action, new Python tool grant, cloud content or .env change.**

**Automated CI:** [H36 GitHub Actions #46284394821](https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46284394821) **3/3 PASS** — WinForms .NET 10 build, headless PC state/preferences smoke **34/34**, hold-menu smoke **7/7**, Windows and Ubuntu Python focused + C16 regression **144/144 each**. **Owner Windows live Settings page, pointer takeover, per-button behavior and gesture coexistence acceptance pending.** PR #74 remains Draft. [Detailed milestone and QA steps](H36_B1_PC_CONTROL_MODE_MANAGER_20261129.md).

---

## H36-A Read-Only Agent Desktop — Owner Windows acceptance (2026-11-29)

**OWNER ACCEPTED for two read-only tools:** On branch `feature/h36-agent-desktop-capri-readonly-tools`, the owner pulled H36-A.3 (`d2beeaa2`), ran **16/16 H36 focused tests PASS**, started Capri successfully, and received `agent_desktop_status` with `ready: true` and `agent_desktop_notepad_summary` with `ok: true, element_count: 75`. The owner confirmed previous `command_failed` occurred when Notepad had not been opened. No tool crash or desktop IPC disconnect appeared in the current run. Previous [H36 CI 46283387142](https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46283387142): Windows/Ubuntu **144/144 Python tests per OS** plus WinForms build. **Acceptance limited to the two read-only tools.** Rectangular menu repeated-interaction QA, actual-denial negative case, and all PC action/gesture-handoff milestones remain unaccepted. [Owner acceptance record](H36_A_READONLY_OWNER_ACCEPTANCE_20261129.md).

---

## H36-A.3 — Notepad scoped UIA preflight (2026-11-29, owner QA pending)

**Owner evidence:** Tool Palette `agent_desktop_status` returned ready, with Capri alive; `agent_desktop_notepad_summary` returned `command_failed`. Historical C16-G2 real Windows QA confirms this exact response when no Notepad window exists, and a successful snapshot when one blank Notepad is open. H36-A.3 now safely performs `list-windows --app notepad.exe` first under the same one-shot UI permission and PC lease: **zero** → `notepad_missing`; **multiple** → `ambiguous_notepad`; **exactly one** → original read-only snapshot; no private UI data returned. Three focused tests added; [CI 46283387142](https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46283387142) **3/3 PASS** (Windows/Ubuntu Python **144/144 each**, Windows .NET build and menu smoke). No PC mutation or cloud change. **Native Windows acceptance remains pending.** [Details](H36_A3_NOTEPAD_TARGET_PREFLIGHT_20261129.md).

---

## H36-B0.1 — Cascade menu WinForms crash fix (2026-11-29, owner QA pending)

**Owner evidence:** local H36 Python 13/13 PASS and menu preference smoke 7/7 PASS; real GUI died. New Nov 29 23:08–23:09 `ObjectDisposedException: AvatarCascadeMenu` in WinForms ModalMenuFilter, distinct from historical Nov 27 Settings dropdown errors. Cause: Dispose synchronously in `popup.Closed` and Close synchronously inside submenu Click. Patch defers cleanup and actions through UI message queue, using native AutoClose and preserving all tools/gesture/voice permissions. **Owner interactive Windows QA remains pending; do not merge/release.** [Detailed audit](H36_B01_CASCADE_MENU_DISPOSE_FIX_20261129.md).

---

## H36-A.2 / H36-B0 — Agent Desktop audit crash repair + rectangular right-hold menu (2026-11-29)

**Owner Windows evidence:** H36 11/11 local tests, Agent Desktop v1.3.1 UIA granted. Tool Palette was updated, but selecting a new Agent Desktop tool crashed Capri at `MemoryStore.audit_tool(..., "proposed")` with `ValueError: Tool tidak dikenal`. H36-A.2 registers the two exact new tool IDs in the audit allowlist and makes GUI proposal/decision audit errors fail closed rather than kill VoiceEngine; simulated tests use a real SQLite MemoryStore. H36-B0 adds a new **default rectangular dark Persona/Cyberpunk/Normal category + hover submenu** style for the 480ms right-hold, with **Settings → Appearance → Menu Klik Kanan Tahan** toggle to restore legacy radial. Existing category actions and tool approvals are reused, no new PC action authority.

**Automated QA:** [GitHub Actions 46281978726](https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46281978726) **3/3 PASS** — Windows and Ubuntu **141/141 Python tests each**, Windows .NET 10 build, and **7/7 preference smoke** (default, rollback, legacy JSON migration). **Native owner Windows GUI and Agent Desktop one-shot acceptance PENDING; no merge/tag/release.** See [H36-A.2 / B0 documentation](H36_A2_AUDIT_CRASH_AND_CASCADE_MENU_20261129.md).

---

## H36-A.1 — Capri Tool Palette startup catalog repair (2026-11-29)

**Owner report:** H36 10/10 Windows local tests passed and Agent Desktop 1.3.1 UIA granted, but new entries did not appear in Capri GUI. The outer radial Assistant Tools menu only opens ChatPanel's nested Tool Palette. Audit found `VisualVoiceFeed.launch` still gave WinForms the legacy three-entry `SATOU_DESKTOP_TOOL_MENU`, independent of the new engine-side catalog. H36-A.1 wires the trusted Capri opt-in at CLI startup to the child catalog and adds a synthetic regression test, without broadening any tool permissions. **Owner native GUI acceptance pending.** See [H36-A.1 documentation](H36_AGENT_DESKTOP_CAPRI_READONLY_TOOLS_20261129.md).

---

## H36-A — Capri Agent Desktop read-only GUI Tools (2026-11-29, implementation QA pending)

**New branch:** `feature/h36-agent-desktop-capri-readonly-tools`, based on C5.3. Previous C16 PC G1–G5.2 already completed read-only Notepad observation and a separately authorized synthetic SetValue experiment; do not repeat. H36-A adds two opt-in, consent-gated Capri Avatar read-only tools (`agent_desktop_status`, `agent_desktop_notepad_summary`), with local-only bounded results, a PC lease and cooperative input lock for Notepad. Default OFF via `SATOU_CAPRI_AGENT_DESKTOP_TOOLS_ENABLED`; no model-initiated PC control, no real writes, no cloud desktop data. **Automated CI PASS:** H36 job 46280096528 completed 3/3 (Windows/Ubuntu Python, Windows .NET build), including 138 offline tests per OS for H36 + carried C16/G34/GUI regression. **Owner native Windows tool-popup and UIA acceptance still pending; no live tool executed.** [H36-A scope, tests and rollback](H36_AGENT_DESKTOP_CAPRI_READONLY_TOOLS_20261129.md).

---

## H39-NE1F14-B — Capri Web Retrieval via Desktop Chat

Active branch: `feature/h39-ne1f14b-capri-web-retrieval`, based on A at `bebd1d91`. Windows A smoke testing covered Automatic and Ask First; full owner acceptance remains deferred. This B increment dispatches allowlisted Python/PostgreSQL queries via configured Tavily or SerpApi. Ask First shows the exact public query and provider, and requires one-shot approval by typing or confirming the recorded choice through F9/F8. Automatic can dispatch eligible public questions directly. Results show official-domain URLs and indexed excerpts. See [B scope and verification](H39_NE1F14B_CAPRI_WEB_RETRIEVAL.md).

---

## H39-NE1F14-A — Capri Web Search Policy / Memory-Evidence Foundation (2026-11-29 WIB)

**Current feature branch:** `feature/h39-ne1f14a-capri-web-policy`; based on **owner-accepted H39-NE1F13 checkpoint**. New Capri-only Settings > Capri Web: `SATOU_CAPRI_WEB_SEARCH_MODE` (`ask_first` default, `automatic`, `manual`, `off`) and independent `SATOU_CAPRI_WEB_CHOICE_BUTTONS` (default true). A pure local `capri_web_policy_h39ne1f14a.py` implements conservative public-query preflight, privacy veto, deterministic natural ask-first variants, and one-shot RAM-only pending approval parser for chat and **confirmed F9**. **Important: NE1F14-A is a staged preference/policy milestone only. It does NOT call the search API, display live web-confirmation buttons, produce web-sourced answers, or save/update memory.** Existing Satou CLI `SATOU_WEB_SEARCH_MODE=off`, Tavily/SerpApi adapters, legacy consent, Groq privacy, local `KnowledgeStore`, `ClaimStore`, `EvidenceReviewStore`, and personal memory remain independent/unmodified. See [H39-NE1F14-A checkpoint](H39_NE1F14A_WEB_POLICY_CHECKPOINT_20261129.md) and [integrated NE1F14 A–E roadmap](H39_NE1F14_ROADMAP_WEB_EVIDENCE_MEMORY_20261129.md). **GitHub Actions 46246162526 PASS 3/3** (Ubuntu/Windows Python and Windows .NET 10 + RichEdit smoke); Social Dialogue QA 46246087737 PASS. **Owner native Windows Settings acceptance still pending; no merge/tag/release.** Next B: real consent-gated retrieval; C/D: reuse memory validation and public knowledge lifecycle; E: end-to-end QA.

---

## H39-NE1F13 — Rich Markdown Table Rendering & Natural Spoken Answers (2026-11-29 WIB)

**Current milestone branch:** `feature/h39-ne1f13-rich-markdown-speech`, based on owner-accepted H39-NE1F12. When a user intentionally asks for a table, ChatPanel now renders supported GFM Markdown pipe tables as **native bordered/shaded RichEdit RTF cells** (2–4 columns), instead of displaying literal pipes, asterisks and HTML list tags; wider tables fall back to readable labelled bullets. Answers retain their original Markdown in ChatTurn; user prompts, permissions and tool UI remain untouched. A separate bounded `markdown_speech_h39ne1f13.py` converts table cells, headings, HTML lists and fenced code into natural narration for Supertonic/Piper; both standard TTS and live token streaming use the spoken copy while Guided `Lengkap` still replays the original cached answer without a second model call. Rich final visual text remains stable during TTS chunks; plain speech streaming/pacing is unchanged. Security/privacy consent is unchanged. **CI 46244488539 PASS 3/3 (Windows/Ubuntu Python + Windows .NET 10 build/native RTF smoke), social QA 46244488585 PASS 2/2.** **Owner checkpoint ACCEPTED / roadmap milestone CLOSED (2026-11-29):** native Windows screenshot shows a bordered three-column table (Kategori / Deskripsi / Contoh Singkat), and Supertonic real playback completed 8/8 chunks (46.30s playback, zero >=1s underruns; exact subjective pronunciation not independently validated). Documentation-only checkpoint: [H39-NE1F13 owner acceptance](H39_NE1F13_OWNER_CHECKPOINT_20261129.md). Deferred UI polish: inline code cells may display literal \\n/backticks. **Next recommended H39-NE1F14: Technical Answer Accuracy & Source Confidence**, to address stale Python version claims and invented PostgreSQL settings while preserving privacy. No merge/tag/release. See [NE1F13 details](H39_NE1F13_RICH_MARKDOWN_SPEECH_20261129.md). No merge/tag/release yet.

---

## H39-NE1F12 — Capri Technical Prose Output Guard (2026-11-29 WIB)

**Current milestone branch:** `feature/h39-ne1f12-technical-prose-guard` from owner-tested NE1F11. For explicit technical explanation prompts such as `jelaskan Python secara rinci`, local Qwen sometimes ignored the previous soft no-table instruction and produced Markdown tables containing HTML `<br>` tags. New bounded, pure local `capri_technical_prose_h39ne1f12.py` converts valid Markdown pipe tables into labelled prose/bullets **before ChatPanel display, Guided session caching and Supertonic playback**. It preserves all nonempty table cells, excludes fenced code/inline-code pipes, and honors a user's explicit table-format request. Applied in both typed Capri provider-routed and legacy local paths; the technical streaming shortcut is deferred only when conversion is needed to avoid speaking tables before post-formatting. Satou, social chat, cloud privacy/consent and tools remain unchanged. **GitHub Actions 46242912642 PASS 3/3** (Windows/Ubuntu Python and Windows .NET 10), Social Dialogue QA 46242912646 PASS. Confirmed F9 technical explanation now uses the same deterministic formatting before display/speech, avoiding live token-to-TTS bypass. **Real Windows voice/text acceptance pending**. This is a presentation fix, **not a factuality validator for Qwen's technical claims or Python version data**. See [NE1F12 milestone details](H39_NE1F12_TECHNICAL_PROSE_GUARD_20261129.md). No merge/tag/release yet.

---

## H39-NE1F11 — Guided Full Replay & Context Safety (2026-11-29 WIB)

**Current milestone branch:** feature/h39-ne1f11-guided-context-replay, based on H39-NE1F10. User tested H39-NE1F9 and found two regressions: short 'Jelaskan secara lengkap' fell through to AI chat and produced an unrelated Hollow Knight response; a valid full choice spoke the original but overwrote the latest ChatPanel result with 'Oke, aku bacakan...'. Natural follow-up phrases now resolve locally against the active Guided answer; a missing/expired session produces a local topic clarification instead of an ungrounded Groq/Qwen request. A full choice now displays and speaks the same original answer, with a trusted display-only guided_replay flag preserving the final text while TTS partials stream. Bounded GUI/Guided cap increased from 4k to 12k Unicode code points, with safe UTF-16 handling. Local technical Qwen guidance discourages unsolicited tables/invented SQL (not a guarantee). No change to cloud/privacy/tool permission. See [NE1F11 milestone](H39_NE1F11_GUIDED_CONTEXT_REPLAY_20261129.md). **GitHub Actions 46241978885 PASS 3/3** (Windows/Ubuntu Python and Windows .NET 10 desktop build), with Social Dialogue QA 46241978934 PASS. **Owner Windows live acceptance pending; no merge/tag/release.**

---

## H39-NE1F10 — Mic Review Popup Priority / Guided Choices Suspend (2026-11-29 WIB)

**Current branch:** `feature/h39-ne1f10-mic-review-popup-priority`, based on H39-NE1F9. The owner screenshot shows Guided **Ya, lanjut / Tidak, cukup / Tutup** overlaid on Whisper's uncertain-Mic transcript confirmation, while F9 was trying to interpret `cuplikan`. Root cause: Guided choices were only disabled, **not hidden**, during `recording/confirming`, and their HWND was raised AFTER the Mic confirmation popup in the topmost band. The fix latches a temporary Mic-priority state across recording → processing/confirming/speaking → idle, hides Guided/suggestion popup without consuming Python's RAM-only choice/TTL, defers incoming Guided stage updates while the Mic is active, restores only an extant pending stage when idle, and places the Mic confirmation HWND last (highest) in topmost reassertion. Original Mic buttons/approval gates, chat/F9 choice routing, privacy, and `Tutup` semantics remain unchanged. **GitHub Actions 46241119245 PASS 3/3** (Windows and Ubuntu Python + Windows .NET 10), and legacy Social QA 46241119225 PASS. **Real native Windows visual/microphone acceptance pending**. See [NE1F10 detailed acceptance](H39_NE1F10_MIC_REVIEW_POPUP_PRIORITY_20261129.md). No merge/tag/release yet.

---

## H39-NE1F9 — Choice Popup Controls & Natural Guided Dialogue (2026-11-29 WIB)

**Current feature branch:** `feature/h39-ne1f9-choice-popup-controls`, continuing owner-accepted H39-NE1F8a. Guided prompts now naturally offer kesimpulan/lengkap/cuplikannya and ask whether to continue **without reading numbered choices aloud**. The compact magenta popup adds **Tutup** as a UI-only dismissal; the existing RAM-only Guided session remains answerable via typed Chat or confirmed F9. **Settings → Voice** now separates `SATOU_CAPRI_EXPLANATION_BUTTONS` (default true; hiding Guided controls never disables Guided dialogue) and `SATOU_CAPRI_SUGGESTION_BUTTONS` (default false; experimental opt-in display of explicit 2–3 numbered non-tool suggestions detected by existing `ChatChoices`). Suggestion button clicks use the guarded source-bound chat follow-up; suggestion freeform typed/F9 replies remain ordinary conversation, not deterministic number mapping. No changes to Groq privacy, tool approval or Mic review. **GitHub Actions 46239791393: 3/3 PASS** (Windows/Ubuntu Python + Windows .NET 10). **Owner native Windows popup and audio acceptance PENDING.** See [NE1F9 details](H39_NE1F9_CHOICE_POPUP_CONTROLS_20261129.md). No merge/tag/release yet.

---

## H39-NE1F8a — Compact Guided Buttons, Reference UI Parity (2026-11-29 WIB)

**Current feature branch:** `feature/h39-ne1f8a-compact-guided-buttons`. The owner supplied a screenshot of Capri's existing uncertain-Mic transcript popup. Guided choice buttons now match its **144px-wide stacked magenta style**, same `CapriVoiceActionButton`, coordinates (6, 5+32*i), button size 132×28, border and rail. First stage displays only **Kesimpulan / Lengkap / Cuplikan** (3 short rows), follow-up **Ya, lanjut / Tidak, cukup** (2 rows). No separate title/description panel; descriptions remain available via hover tooltip, accessible names and Capri's spoken numbered explanation. The original Mic confirmation popup is **unchanged** and remains a separate interaction. Existing privacy routing, one-shot chat-submit selection, F9 choices and in-memory session are retained. See [NE1F8a documentation](H39_NE1F8A_COMPACT_BUTTONS_20261129.md). **Native Windows visual acceptance pending**; do not merge/tag/release yet.

---

## H39-NE1F8 — Capri Guided Choice Buttons (2026-11-29 WIB)

**Current feature branch:** `feature/h39-ne1f8-capri-guided-choice-buttons`, built on owner-validated H39-NE1F7. The owner confirmed the previous guided PostgreSQL → cuplikan → iya flow works, with one full Supertonic sample of 14 chunks, 81.98 seconds audio playback and no ≥1s underruns. New **Guided** mode improvement: a small Night City/Capricorn/Cyberchip floating choice popup reuses the existing Mic confirmation button style, shows **Opsi 1 Kesimpulan / Opsi 2 Lengkap / Opsi 3 Cuplikan** with descriptions, then **Opsi 1 Ya / Opsi 2 Tidak** after the preview. All button clicks reuse the validated normal Capri chat.submit pathway, so typing and F9 remain supported; no tool, cloud, Mic or memory permission change. A one-way Python owner event reports only request ID and stage, not the model answer. Unrelated text, cancellation, character/provider switch and TTL clear the local choice. See [NE1F8 documentation](H39_NE1F8_CAPRI_GUIDED_CHOICE_BUTTONS_20261129.md). **GitHub Actions run 46234773641 PASS (Windows/Ubuntu Python + Windows .NET 10 build)**. **Live Windows visual/audio acceptance pending; no merge/tag/release.**

---

## H39-NE1F7 — Capri Guided Spoken Answer Choices (2026-11-29 WIB)

**Current milestone branch:** `feature/h39-ne1f7-capri-guided-spoken-answer` from owner-tested NE1F6. Added fourth Capri typed-chat speech option **guided** in **Settings → Voice**. For long replies, full original text remains in ChatPanel while Capri asks whether to read an explicit kesimpulan, an opening cuplikan, or the full explanation. Choice can be supplied through Chat or F9 after existing confirmation gates. After a short excerpt Capri can ask whether the complete answer should be read; an exact yes reads the cached original without a second Groq/Qwen inference. One bounded pending reply lives in RAM for at most four minutes and is cleared on unrelated input, expiry, ESC, character switch, Groq consent change or exit. No new cloud permissions or tools; short social replies and three existing modes remain unchanged. Added synthetic cross-platform QA and .NET CI. **GitHub Actions run 46232957713: 3/3 PASS** (Ubuntu/Windows Python and Windows .NET 10 build). **Owner Windows voice/interactive acceptance remains PENDING**. See [NE1F7 documentation and test steps](H39_NE1F7_CAPRI_GUIDED_SPOKEN_ANSWER_20261129.md). No merge/tag/release yet.

---

## H39-NE1F6 — Capri Typed Chat Speech Modes & Local Technical Depth (2026-11-29 WIB)

**Current milestone branch:** `feature/h39-ne1f6-adaptive-chat-speech-delivery` from owner-tested H39-NE1F5. Capri typed Chat now has three *speech delivery* modes in **Settings → Voice** (`full`, `smart_summary`, `chat_only`); default full preserves legacy behavior. The full original response is displayed in ChatPanel in every mode. `smart_summary` only extracts a bounded spoken preview from existing long text (not a second model completion or verified semantic summary); `chat_only` skips TTS, not GUI Mic/F9. **Settings → AI Models** now has separate local Qwen technical-depth budgets (`auto`, `focused`, `extended`) for explicitly recognized technical prompts. Strict Groq privacy/filter/consent, Satou mode, tools, files and camera remain unchanged. Added synthetic Python QA + WinForms/.NET CI and [milestone details + Windows steps](H39_NE1F6_ADAPTIVE_CHAT_SPEECH_DELIVERY_20261129.md). **GitHub Actions run 46232037692 PASS** (Windows/Ubuntu Python 3.12 and Windows .NET 10). **Owner Windows live voice/text/UI acceptance PENDING**; do not claim latency improvements or correctness without measurement. Do not merge/tag/release yet.

---

## H39-NE1C — Natural Dialogue, Constructive Criticism & Conversation Tone (2026-11-28 WIB)

**Active feature branch:** `feature/h39-ne1c-natural-dialogue-tone-critical-feedback`, based on Windows-tested H39-NE1B2. Owner confirmed NE1B2 functionality and supplied dialogue examples: repeated generic "halo" questions, invented fake leisure actions on "sedang apa?", and unrequested activity menus on "lagi santai". NE1C **implements** per-character fixed-mode dialogue tones in **Settings → Personality** (`Sopan/Formal`, `Normal`, `Santai`, `Tegas/Kritis`, `Jahil/Playful`, `Sarkastis ringan`), saved to allowlisted `.env` fields, requiring **application restart** to take effect. Applies stronger **no blind agreement, reasoned criticism/suggestions, no serial questioning, no fictitious self-activities** instructions in **legacy local Gemma/Qwen**, **personality-first local**, **Groq current/A-B-C**, and **Qwen local fallback**. The fixed cloud enum never reads local personal profile/memory, sends no extra data or grants tools/cloud permissions. Existing Personality sliders and user custom prompt remain local and independently editable. Added offline multi-provider prompt/route/length privacy contracts. **Windows new-branch focused/H39/H21/G9 build, smoke and live generated-answer acceptance are PENDING**; previous NE1B2 owner QA checkpoint remains intact. See [NE1C milestone & Windows commands](H39_NE1C_NATURAL_DIALOGUE_TONE_20261128.md). 

---

## H39-NE1B2 — Masked API Keys & Settings-only Local/Groq route (2026-11-28 WIB)

**New feature branch:** `feature/h39-ne1b2-settings-provider-keys-route`, based on the **owner Windows automated-QA PASSED** H39-NE1B checkpoint (focused NE1B 39/39, NE1A 20/20, H39 584 with 1 skipped, UI-R 73/73, H21 deep 5,037 with 6 skipped, gesture G9 offline 1,587/1,587, .NET build PASS with historical CS0649, avatar smoke 989/989). Owner screenshot showed that the **LOCAL** button in Capri Chat only triggered a warning while the owner-side Groq flag/key could not be changed through the GUI. NE1B2 **removes the Chat button** and moves the actual managed **Local Qwen / Cloud Groq** selection to **Settings → AI Models** with a button that requests the authoritative Python owner switch and shows only ACK-proven status. The page adds **masked GROQ_API_KEY, TAVILY_API_KEY, SERPAPI_KEY (interpreting owner's "superspi" as SerpApi), GEMINI_API_KEY** editors, boolean-only saved status and explicit delete. Keys live in the user's gitignored, plaintext local `.env` (not sent on IPC), with conservative validation and atomic writes; temporary `.env` files are also ignored. Owner Python reloads Groq key+flag on explicit confirmation so the current managed session can switch; Tavily/SerpApi/Gemini need owner Python restart and retain their separate provider permissions. Groq OFF explicitly selects Qwen, never cloud. Terminal Groq behavior, Mic/Gesture/tools/screen privacy boundaries, and G25 checkpoint are retained. Added Python synthetic tests and six additional **synthetic .NET smoke assertions** using only an isolated temporary directory. **This NEW branch has NOT received owner Windows automated QA or live UI/Groq acceptance.** Source implementation/docs committed; do not merge/tag/release. See [H39-NE1B2 milestone](H39_NE1B2_SETTINGS_MODEL_KEYS_20261128.md).

---

## H39-NE1B — Capri Groq Desktop Text Chat (2026-11-28 WIB)

**Active feature branch:** `feature/h39-ne1b-capri-desktop-groq-optin`, based on the owner-verified NE1A repair checkpoint. **Prerequisite owner Windows evidence:** NE1A UI-R **73/73 PASS**, C16-G16 **5/5 PASS**, H21 full deep **4,998 tests / 6 skipped / 0 failed**, H14–H17 audit **42/42, 57/57, 120/120, 24/24**, invariants H7–H13 True; prior NE1A G9 offline **1587/1587**, .NET build PASS (known CS0649), avatar smoke **989/989**. NE1B now adds a managed Capri Chat/All Chat **LOCAL / GROQ ON** human-clicked explicit confirmation, exact owner-bound `groq.control` IPC, existing privacy-filtered Groq-only *typed text* chat (Quick Input included), provider indicator, Qwen local fallback on privacy/401/429/timeout/OFF, session epoch revocation of stale in-flight cloud results, and key removal from the WinForms child process. **F9 Voice, tool execution, screen, camera, memory and web research remain local/permission-gated.** **Owner Windows NE1B automated QA PASS**: focused NE1B **39/39**, NE1A **20/20**, H39 **584 OK (1 skipped)**, UI-R **73/73**, H21 deep **5,037 tests (6 skipped, 0 failures)** with H14–H17 audits and H7–H13 invariants PASS, offline G9 **1,587/1,587**, .NET build **PASS** (existing CS0649 warning), avatar smoke **989/989**. **Real user-click GUI/cloud Groq, mic and camera acceptance remain PENDING**. Source: owner Windows log 2026-11-28; see NE1B milestone documentation. No real cloud request made by development tool. See [NE1B milestone and acceptance](H39_NE1B_CAPRI_DESKTOP_GROQ_OPTIN_20261128.md). Do not merge/tag/release before owner acceptance.

---

## H39-NE1A — Owner Windows QA & source-regression repair (2026-11-28 WIB)

**Latest branch:** `feature/h39-ne1a-windows-regression-contract-repair`, based on the NE1A branch. Owner Windows evidence on **pre-repair NE1A**: focused **20/20 PASS**, H35 **81/81 PASS**, UI-R **73 tests/2 FAIL**, H21 full **4,998 tests/3 FAIL/6 skipped**, G9 offline **1,587/1,587 PASS**, .NET desktop build **PASS** (known warning CS0649), avatar smoke **989/989 PASS**. Three failed source assertions were traced to **accepted UI/gesture behavior changes**, not a proven runtime defect: Capri short-right Quick Input vs Satou Chat; G23.3n human-clicked shared consent and optional Mic. Three test files updated, **no production files changed**; 17 remote source consistency conditions checked, but **owner Windows rerun on this new repair branch is pending**. See [NE1A Windows QA repair](H39_NE1A_WINDOWS_REGRESSION_REPAIR_20261128.md). No live Groq desktop routing yet, no release/merge/tag.

---

## H39-NE1A — Groq Desktop Consent Preflight & Capri Natural Reply Expression (2026-11-28 WIB)

**Active working branch:** `feature/h39-ne1a-groq-expression-foundation` from H39-D1 QA branch commit `16e633479d55280d24c8dcda4750bffe175ac1c7`. Added a pure **non-authorizing** Groq desktop opt-in preflight (no IPC/network/GUI activation), subtle bounded **completed/error chat reply expressions** on Capri without reacting to partial updates, and aligned **three identified outdated** H35/UI-R source assertions with the current accepted behavior. New preflight isolated offline synthetic tests **15/15 PASS** (non-Windows Python 3.13); 5 C# static source tests committed but owner Windows execution pending. **Owner's preceding H39-D1 Windows evidence**: 18/18, G9 1587/1587, build PASS (CS0649 warning), smoke 989/0. Owner's later full regression still reported 4978 tests/6 failures/6 skipped, UI-R 73/4 failures, H35 81/1 failure **before this patch**; do not assume the unseen failures were fixed. Read [H39-NE1A milestone](H39_NE1A_GROQ_EXPRESSION_FOUNDATION_20261128.md) for exact scope and retest instructions. **Groq remains terminal-only with explicit consent; desktop Groq enabling and routing await NE1-B.** No merge/release/tag and G25 checkpoint stays frozen.

---

## H39-D1 — Capri optional proactive preflight (2026-11-28 WIB)

**New active branch:** `feature/h39-d1-companion-initiative-shadow-gate` created from owner-accepted G25 documentation commit `175f4ba56f324d837d29a02cbe997b8ae4103406`. Stage H39-D1 delivers a pure local-only, explicitly opt-in and default-OFF **SHADOW candidate eligibility gate** (`satou/core/proactive_gate_h39d1.py`) and **18 focused standalone offline synthetic tests PASS**. It rejects wrong character/mode, cloud/fallback routes, live voice, pending approval, fullscreen/modal, active gesture, under-10-min idle, 22:00–07:00 quiet hours, over-quota/day, under-8-hour cooldown, and malformed timestamps/config. The result never sends a message, asks the model, reads memory, uses tools or activates camera/OS input. This is deliberately **not yet an owner-accepted runtime feature**; H39-D1 Windows G9/build/smoke remain PENDING. G25 remains pinned/accepted separately (1587/1587 G9, 989 avatar smoke, M01–M12 manually PASS). Follow [H39-D1 documentation](H39_D1_PROACTIVE_SHADOW_GATE_20261128.md). Next H39-D2 UI/runtime with explicit separate authorization, then H39-E and H40. No merge/tag/release.

---

## Latest status — C16-G25 Windows + owner manual QA ACCEPTED (2026-11-28 WIB)

**Tested branch:** `feature/c16-g25-final-qa-stable-checkpoint` @ `2a4986b653ae3f6cef9345154929cf5dbe5d7f7a` (G24.6c baseline `23dcfad8b9ad8956145abb324d3cf11ffc9ccf7f`). Owner provided Windows checkpoint `20261128T093558Z-8a97a76884`: **all 15/15 automated stages PASS**, G25 checkpoint contract **15/15**, G9 offline **1587/1587**, desktop avatar smoke **989 checks / 0 failures**, and .NET build **PASS**. Owner independently reports **M01–M12 manual native checks 12/12 PASS**. Gesture Control C16-G25 **QA accepted**; **stable release/merge/tag remains pending a separate explicit decision**. Earlier PENDING notes below are historical. Offline-generated `summary.json` is preserved with its original `PASS_PENDING_MANUAL` and `native_camera_and_input_tested=false`; the later owner manual result is documented separately. See [G25 final QA document](C16-G25-final-qa-stable-checkpoint.md). Do not disturb untracked files or private logs.

---

## G25 — Checkpoint contract mock repair (2026-11-28 WIB)

**Owner's first Windows run:** checkout G25 succeeded; Python syntax **PASS**; `g25_contract` **FAIL**; no focused gesture, G9, .NET build, or smoke stages reached. Evidence preserved locally at `benchmarks/g25-checkpoints/20261128T093110Z-821aa4d77d` (not uploaded). `-DryRun` was only a plan preview.

**Reproduced root cause and committed fix on the SAME G25 branch:** the synthetic `git_fakes()` fixture incorrectly expected **3 args** for `git merge-base --is-ancestor`, whereas real code correctly sends **4**: `merge-base --is-ancestor <pinned-base-SHA> HEAD`. Four self-tests failed in a local reproduction; after matching exact four arguments with pinned SHA, **15/15 checkpoint-contract tests PASS in a local non-Windows reproduction**. The real Git ancestry guard and runtime gesture/F12/mic behavior are unchanged. PowerShell `-DryRun` output also corrected to **no tests or evidence collected**.

**USER WINDOWS RETEST PENDING (do not claim G25 PASS):** on existing branch run `git pull --ff-only`, then `python -m unittest discover -s tests -p "test_c16_g25_checkpoint_contract.py" -v`, then `powershell -ExecutionPolicy Bypass -File .\scripts\g25_windows_checkpoint.ps1`. Frozen targets remain **G9 1587/1587**, smoke **989/989**, 12 manual native acceptance checks. Never delete untracked backups or merge/tag automatically. Full account in [G25 documentation](C16-G25-final-qa-stable-checkpoint.md).

---

## C16-G25 — Final QA & Stable Checkpoint candidate (2026-11-28 WIB)

**Active branch:** `feature/c16-g25-final-qa-stable-checkpoint`, pinned on G24.6c commit `23dcfad8b9ad8956145abb324d3cf11ffc9ccf7f`. [Full checkpoint controls and manual native acceptance matrix](C16-G25-final-qa-stable-checkpoint.md).

**LATEST OWNER FEEDBACK:** G24.6c Hold-first cursor improvement **"sudah baik"** (behavioral acceptance) and requested progress + saved documentation. **Not proof** of G24.6c/G25 Windows 1587 offline / 989 smoke; no new Windows log supplied. Never promote test targets to observed PASS. Owner already accepted behavior of move-after-DOWN; remain mindful of auto-drag, MaxHold UP-before-repress and 150ms neutral rearm.

**G25 CHECKPOINT INFRASTRUCTURE COMMITTED, RELEASE NOT YET STABLE.** New `scripts/g25_checkpoint_qa.py` enforces exact G25 branch ancestry and clean tracked files (untracked backups untouched), performs fixed no-camera Python syntax + self-audit + focused gesture/preview/Mic tests + frozen **G9 1587/1587** + offline dotnet build + avatar smoke **989/989**, verifies actual pass markers, stores unique local evidence at `benchmarks/g25-checkpoints/`, stops on first failure. New **15-test** `tests/test_c16_g25_checkpoint_contract.py` verifies the evidence gate separately (does not change frozen 1587 denominator). Never auto merge/tag, call cloud, or mark manual input safety PASS.

**G25 AUTOMATED WINDOWS QA and 12 MANUAL NATIVE SAFETY CHECKS PENDING.** `python .\scripts\g25_checkpoint_qa.py --dry-run` then `python .\scripts\g25_checkpoint_qa.py`. Success state is **PASS_PENDING_MANUAL**, never stable. After the owner validates actual Hold/down-move/up, F12/STOP, hand loss, mic, camera hover/HIDE/OFF and continuity, only then consider a deliberate stable release action. Preserve all untracked assets, mic settings, .env backups and logs.

---

## C16-G24.6c — Hold-first Cursor Movement (2026-11-28 WIB)

**Current branch:** `feature/c16-g24-6c-hold-first-cursor-motion` from G24.6b. [Detailed reason, settings, tests, Windows acceptance](C16-G24-6c-hold-first-cursor-motion.md).

**Root cause from code:** with MoveCursor ON, mapped tick previously moved the Windows cursor first and then applied `HOVER_SETTLE_MS`, causing continuous hand motion to postpone Hold start even when `HoldStartMs` was short. **Moving the cursor is not a requirement for Hold**; in fact it can defer DOWN. User requests ability to move cursor only once an input is being held.

**G24.6c source committed, new Windows QA PENDING:** New per-pose **“Kursor bergerak hanya SETELAH Hold aktif”** checkbox (default OFF, old behavior retained) in Gesture Mapping. Requires selected enabled pose with Hold ON, Trigger OFF, Move cursor ON and left_hold/right_hold/drag action; C# + Python strict snapshot validation. ON: no cursor movement during HoldStart or Auto Rearm; bypass prepress HOVER_SETTLE only for this opt-in; perform successful real guarded mouse DOWN first, reset accumulated movement, then normal bounded movement while button is actually down. At MaxHold release before moving again. No-hand, Open Palm, F12/STOP, physical takeover and 700ms frame gap remain safe. G24.6b Auto Drag rearm/quotas unchanged; mode works with Auto Rearm OFF too. Legacy JSON missing field remains OFF.

**NEW TARGETS, not PASS:** 30 new hold-first synthetic tests, G9 curated **1587/1587**, .NET build SUCCESS, avatar desktop smoke **989/989** (+7). Run `powershell -ExecutionPolicy Bypass -File .\scripts\g24_6c_windows_acceptance.ps1` after checkout, then physical Hold DOWN-first movement, release safety and auto-drag gap acceptance. Do not merge before owner confirmation. G25 Final QA remains next pending milestone; preserve untracked files/backups.

---

## C16-G24.6b — Opt-in Left Hold + Move Cursor Auto-Drag (2026-11-28 WIB)

**Active branch:** `feature/c16-g24-6b-optin-left-auto-drag` based on G24.6a. [Full semantics, restrictions, test suite and manual Windows QA](C16-G24-6b-left-auto-drag.md).

**Owner requirement clarified:** while LEFT mouse button is held, move cursor to drag; at existing MaxHold release, then after adjustable Auto Rearm delay and normal Hold Start repeat **LEFT DOWN + bounded pointer movement** at most the selected count. This is intentional auto-drag and must be opt-in. The earlier G24.6a UI lock was deliberate and has now been relaxed ONLY for **Left Hold, Trigger OFF, Hold ON, Move cursor ON, Auto Rearm ON**. Right Hold+cursor, separate action `drag`, Trigger+Hold, keyboard/Mic/scroll/nav retain Auto Rearm prohibition. Legacy saved JSON still defaults Auto Rearm OFF. Settings shows **AUTO-DRAG AKTIF** and requires new explicit consented session after Save.

**Safety implementation:** G24.6b counts every auto-drag LEFT DOWN against BOTH click quota and drag quota; pointer moves only while left button is held during repeated cycles, never in between. MaxHold LEFT UP must occur BEFORE another movement frame; no repeat until successful release, full configured delay and HoldStart. Hand loss, Open Palm, pose switch, F12/STOP, physical pointer takeover and >700ms tracking gaps cancel/release instantly. Quota denial cancels queue and requires normal neutral rearm; no automatic restart after refill. Old regular drag and left hold Auto Rearm OFF unchanged.

**CODE AND TESTS COMMITTED; WINDOWS ACCEPTANCE PENDING:** 28 new synthetic auto-drag tests, previous 27 Auto Rearm regression updated without skip, 4 desktop smoke assertions; G9 offline **1557/1557 TARGET**, .NET build SUCCESS target, avatar smoke **982/982 TARGET**. Run `powershell -ExecutionPolicy Bypass -File .\scripts\g24_6b_windows_acceptance.ps1`; then check physical LEFT DOWN/movement/LEFT UP, time gate, count and stop safety. No auto-merge, G25 stable checkpoint only after owner approval. Preserve untracked files.

---

## C16-G24.6a — Auto Rearm locked reason + 2 test repairs (2026-11-28 WIB)

**Active branch:** `feature/c16-g24-6a-auto-rearm-lock-explanation-and-test-fix`, from G24.6. [Owner screenshot/log diagnosis, code and Windows retest](C16-G24-6a-auto-rearm-locked-UI-regression-repair.md).

**OWNER SCREENSHOT ACTUAL:** `Tahan klik kiri`, Trigger OFF, Hold ON, but `Izinkan cursor saat pose` (Move Cursor) checked; therefore Auto Rearm, delay and max repeats are disabled by design to avoid automatically repeating drag-like mouse holds. This is NOT a quota gate issue or UI bug. **Safe immediate fix:** uncheck Move cursor for that pose, then enable Auto Rearm. New UI clearly states this lock reason at the checkbox and shows how MaxHold 15000ms affects when another hold can begin. Same centralized `CanAutoRearm` predicate drives both Settings and validation. Never auto-enable repeating when MoveCursor ON.

**OWNER WINDOWS G24.6 FAILS:** synthetic `test_c16_g246_same_pose_auto_rearm.py` **24 run/2 FAIL**, with `tracking_gap` vs expected rearm and paused vs expected holding. BOTH tests simulated >700ms missing camera frames (975ms, 750ms and 1100ms). Real G14 `MAX_FRAME_GAP_MS=700` correctly fails closed and releases held input. **No production 700ms safety adjustment**. G24.6a fixes synthetic timestamps to remain <=700ms, adds three explicit left-hold locked/gap-release tests, and one desktop eligibility smoke check.

**CODE COMMITTED, new Windows QA PENDING:** focused Auto Rearm target **27/27**, G24.5b feedback **37/37**, G24.5c Hold stability **22/22**, full G9 **1529/1529**, .NET build SUCCESS, desktop smoke **978/978**. Run `powershell -ExecutionPolicy Bypass -File .\scripts\g24_6a_windows_acceptance.ps1` then physical Click/Hold on Notepad with and without Move cursor. Existing Mic/F12/STOP, quota, preview, hand-loss/pose-release safety unchanged. Do not auto-merge; preserve untracked files/backups. G25 still pending Windows acceptance.

---

## C16-G24.6 — Same-pose Auto Rearm with bounded repeats (2026-11-28 WIB)

**Working branch:** `feature/c16-g24-6-optin-same-pose-auto-rearm` based on G24.5c. [Full contract, examples, Windows QA](C16-G24-6-optin-same-pose-auto-rearm.md).

**Owner request:** after an input completes and gate is waiting for rearm, allow the **same uninterrupted gesture** to fire again after configurable ms, with an explicit max count. For existing Horns=Right Hold, Trigger OFF + Hold ON, this means **RIGHT UP on MaxHold → wait delay → normal HoldStart → new RIGHT DOWN**, at most N extra times. Do not auto-rearm initial unauthorized Horns, hand loss, F12, takeover, invalid pose or rate denial.

**G24.6 COMMITTED; new Windows tests PENDING.** Gesture Mapping per-pose Auto Rearm checkbox (default OFF), delay **300–5000ms** default 800, max **1–5 extra repeats** default 2. Supported ONLY left/right Trigger-only Click and Hold-only button, Move Cursor OFF. Strict Python and C# schema validation and old JSON default OFF; no Drag, scroll, keyboard, navigation, Mic or Trigger+Hold auto. Button must be UP before another Hold; all old safety checks, rate budgets, cooldown, first 150ms neutral, MaxHold, F12 and Stop are unchanged. Cosmetic status: `Rearm` while waiting.

**QA targets NOT YET PASS:** G24.6 synthetic **24/24**, state feedback **37/37**, curated offline G9 **1526/1526**, .NET build SUCCESS, avatar smoke **977/977**. Run `powershell -ExecutionPolicy Bypass -File .\scripts\g24_6_windows_acceptance.ps1` then physical Horns Right Hold/release, repeat ceiling, hand loss/F12, and other gesture regression. Do not auto-merge; preserve untracked files and backups. G25 stable checkpoint remains next once owner accepts.

---

## C16-G24.5c — Horns Right Hold pre-DOWN stability (2026-11-28 WIB)

**Active branch:** `feature/c16-g24-5c-hold-prepress-stability`, from Windows-verified G24.5b. [Full source diagnosis, tests and operator QA](C16-G24-5c-hold-prepress-stability.md).

**OWNER ACTUAL BASELINE:** 20261128-080506 Windows log: G24.5b status 35/35, hover 29/29, themes 49/49, preview 43/43, keyboard 36/36, offline gesture G9 **1478/1478 PASS**, .NET build **SUCCESS** (historical CS0649), avatar smoke **965/965 PASS**. User confirmed Horns already mapped correctly to **Right Hold, Trigger OFF, Hold ON**. This was NOT a misconfiguration. The log contains no physical per-frame gate trace.

**Source diagnosis and implemented limited repair:** `MappedGestureGate.tick` previously allowed **only one** short nonaction classifier blip (<100ms); two ILY/cursor_only samples during Horns HoldStartMs could revoke pose authorization before RIGHT DOWN, forcing Rearm. G24.5c allows **up to three <=150ms nonaction blips**, exclusively for **Hold-only left/right button BEFORE DOWN**, then requires **90ms uninterrupted Horns reconfirmation** plus original HoldStartMs before any press. No input on blip frames. Once mouse RIGHT DOWN exists, any wrong pose/lost hand/Open Palm immediately releases as before; F12, STOP, active rate budget, physical takeover, session limit, max duration, other enabled actions and all trigger/drag/keyboard behavior unchanged. UI classifies `mapped_pose_blip_guard` as **Hold...**, not Rate Limit.

**G24.5c code/tests/docs COMMITTED; NEW Windows retest PENDING.** 22 new synthetic Hold safety tests + 1 new status projection assertion; new G9 **1501/1501 TARGET**, desktop smoke **965/965 TARGET** (unchanged), .NET compile success target. Run `powershell -ExecutionPolicy Bypass -File .\scripts\g24_5c_windows_acceptance.ps1` and then do real Horns test, including immediate release after actual DOWN. No merge to main, G25 remains Final QA after owner acceptance; preserve untracked local assets/backups.

---

## C16-G24.5b — Gesture State Feedback for noninput Horns (2026-11-28 WIB)

**Active branch:** `feature/c16-g24-5b-gesture-state-cursor-feedback` from `feature/c16-g24-5a1-hover-hitbox-init-fix`. [Full design, owner video interpretation and Windows retest](C16-G24-5b-gesture-state-feedback.md).

**Owner baseline ACTUALLY PASSED:** G24.5a1 hover 29/29, theme 49/49, preview 43/43, keyboard 36/36, G9 offline 1443/1443, .NET build SUCCESS (historical CS0649), avatar smoke 953/953. Owner video showed Horns=Click often in gate REARM / DWELL, not a proven rate denial; index_only moves pointer. New request is aesthetic state text when gesture cannot input, **NOT relaxing rate limits**.

**G24.5b code committed; Windows regression NOT YET RUN:** new pure gate-state cue module maps actual `MappedGestureGate.tick` reasons into `rearm`, `hold`, `cooldown`, `rate`, `handoff`, `clear` with bounded fixed-token output. Desktop WinForms existing click-through adaptive overlay now shows matching custom text and hides on clear/STOP. Existing custom `Cooldown` value remains unchanged; new defaults `Rearm`, `Hold...`, `Rate Limit`, `Handoff`. Font, ON/OFF, Auto/side and Settings visual-only test selector remain. Data migration in memory only. **No changes** to real gate/quotas/mouse/keyboard/mic/F12/consent/window ownership.

**NEW test targets, PENDING:** G24.5b state **35/35**, full G9 **1478/1478** (1443+35), .NET build SUCCESS, desktop smoke **965/965** (953+12). Run `powershell -ExecutionPolicy Bypass -File .\scripts\g24_5b_windows_acceptance.ps1` on new branch. Then perform physical Horns rearm vs rate vs dwell, customized labels, Show/Hide/Off preview and cursor performance checks; G25 Final QA & Stable Checkpoint remains blocked until owner acceptance. Do not auto-merge; protect untracked assets.

---

## C16-G24.5a1 — Hover hitbox initialization repair (2026-11-28 WIB)

**Newest branch:** `feature/c16-g24-5a1-hover-hitbox-init-fix`. [Exact owner failure and safe fix](C16-G24-5a1-hover-hitbox-failure-repair.md). Owner's G24.5a Windows log: theme 49/49, preview 43/43, keyboard 36/36 PASS, but new hover suite **26/29 PASS, 3 FAIL** (`test_minimize_dispatch_only_after_mouseup`, `test_maximize_dispatch_only_owned`, `test_close_only_requests_normal_owner_loop_stop`). Script stopped immediately: new G9 1443, .NET build and 953 smoke not run.

**Source-based root cause confirmed:** `PreviewHoverChrome.draw` short-circuited `pointer_over is not True or not self.update_dimensions(frame)`, leaving `width=height=0` on first nonhover frame. Subsequent real mouse callback could not hit-test Minimize/Maximize/Close. Corrected by updating image dimensions BEFORE hover-only early return. Test `test_no_hover_does_not_paint` now asserts geometry is primed and later close hits while zero pixels drawn before hover. No action assertions skipped, original failing tests remain. No changes to gate, input injection, Mic, camera consent, F12 or parent HWND safety.

**Fix committed, post-fix Windows QA pending.** Run `python -m unittest discover -s tests -p "test_c16_g245a_preview_hover_controls.py" -v` then `powershell -ExecutionPolicy Bypass -File .\scripts\g24_5a_windows_acceptance.ps1` on G24.5a1. Targets **29/29**, G9 **1443/1443**, build SUCCESS, smoke **953/953**; physical hover control and rate-text testing afterward. Preserve untracked/backup files; G25 blocked until owner acceptance.

---

## C16-G24.5a — Native preview hover controls + cursor hint visual test (2026-11-28 WIB)

**Working branch:** `feature/c16-g24-5a-rate-hint-hover-preview-controls`, from Windows-verified G24.5. [Full design, diagnosis and retest checklist](C16-G24-5a-rate-hint-hover-preview.md).

**ACTUAL OWNER G24.5 WINDOWS RESULTS:** theme **49/49 PASS**, preview **43/43 PASS**, keyboard **36/36 PASS**, G9 **1414/1414 PASS**, .NET build SUCCESS (legacy CS0649), smoke **952/952 PASS**. Native camera Night City/Dock screenshot confirms theme; cursor label **not seen**, but screenshots show `Gate=rearm`, `Map=off`, `HANDOFF physical_displacement` and the selected `Rate C30/5s D6/30s S100/60s`. Selected quotas are **not** actual denial. The real `MappedGestureGate` is the source; only `mapped_*_rate_limit` leads to verified `TRUE_RATE_DENIAL` and cursor toast. Do not mislabel dwell/rearm/physical handoff as rate limit.

**G24.5a COMMITTED / Windows NEW QA PENDING:** Added no-camera Settings button **TEST TEXT DI KURSOR · VISUAL SAJA** for current custom text/font/location without consuming an action quota. Camera preview ON now removes native Windows titlebar **only on verified OWN Python HWND** after installing a HighGUI mouse callback; hover draws 3 small custom buttons (min/max-restore/close). Close uses normal owner-loop stop and release; native styling failure retains original titlebar. Header drag remains nonblocking; HIDE/OFF stay camera-only/no painting. No rate-budget, gesture mapper, Mic or keyboard injection changes.

**NEW TARGETS, NOT YET PASS:** hover suite **29/29**, G9 **1443/1443**, build SUCCESS, avatar smoke **953/953**; then physical hover/maximize/minimize/close/F12 and preview ON/HIDE/OFF/overlay true denial tests. Run `powershell -ExecutionPolicy Bypass -File .\scripts\g24_5a_windows_acceptance.ps1`; keep untracked files and no auto-merge. G25 Final QA/Stable Checkpoint after owner acceptance.

---

## C16-G24.5 — Night City / Dock camera HUD + custom cursor rate feedback (2026-11-28 WIB)

**Active branch:** `feature/c16-g24-5-dock-theme-cursor-feedback` from verified G24.4a. [Complete G24.5 owner requirements / implementation / Windows QA](C16-G24-5-dock-cursor-feedback.md). User clarified image was **a UI reference for continuing the application**, not an image-generation task.

**ACTUAL G24.4a owner Windows results:** G19.3 **27/27 PASS**, G24.4 theme **46/46 PASS**, G24.3 preview **43/43 PASS**, G24.2 keyboard **36/36 PASS**, voice bridge **9/9 PASS**, G9 curated **1411/1411 PASS**, desktop build SUCCESS (old CS0649), avatar smoke **940/940 PASS**. No physical theme or gesture overlay test proven by this offline log.

**G24.5 CODE COMMITTED; WINDOWS RE-TEST PENDING:** New `night_city_dock` third preview theme (burgundy/magenta dock HUD, cyan accents, bounded F12 and pose/action), and independently configurable **Cursor Rate Feedback**: ON/OFF default ON, custom text `Cooldown` (bounded 1–24 printable chars), font Night City / Modern Black / Terminal / Classic, and AUTO/top/bottom/left/right positioning with monitor-edge fallback. WinForms popup is no-activate, layered/click-through, follows mouse read-only, appears only after strict `TRUE_RATE_DENIAL` parser confirms an attempted action was actually blocked, hides ~1.8s later/on Stop. Existing rate budgets, cursor injection, Mic, camera consent and avatar remain unchanged. Old preference JSON migrates missing fields in memory only.

**NEW TARGETS, not PASS yet:** Python preview themes **49/49**, G9 **1414/1414**, desktop build SUCCESS, avatar smoke **952/952**, then owner physical UI/overlay/focus/edge/ON-OFF and F12/Mic checks. Run `scripts/g24_5_windows_acceptance.ps1`. G25 Final QA & Stable Checkpoint follows only after owner acceptance; preserve all untracked assets and no auto-merge.

---

## C16-G24.4a — Windows G19.3 regression fixture repair (2026-11-28 WIB; RETEST PENDING)

**Current QA repair branch:** `feature/c16-g24-4a-mapping-runtime-fixture-fix` (from committed G24.4 theme branch). [Root cause, exact source diff rationale and owner commands](C16-G24-4a-g193-mapping-runtime-regression-fix.md).

**ACTUAL OWNER LOG:** G24.4 targeted themes **46/46 OK**, preview **43/43 OK**, keyboard **36/36 OK**, and voice bridge **9/9 OK**. Curated G9 **FAILED** at G19.3 `test_approved_fake_g14_runtime_actually_selects_mapping_gate` (**27 run, 1 failure, 0 errors**); G9 **1411/1411 NOT passed**. PowerShell stops on that failure, so fresh .NET build/**940 smoke** were **not run** by the failed acceptance script. G25 stable checkpoint remains BLOCKED.

**Source-based probable cause and repair:** Old fake G14 CV does not implement new theme drawing API (`resize`/`rectangle`), while G19.3's goal is to verify mapped gate construction. Patch **that single test only** to use an identity synthetic renderer, still assert `MappedGestureGate` constructed exactly once, renderer invoked, camera released and no `session_runtime_failed`. No product or safety code changed. **Windows focused 27, curated 1411, build/smoke and native visual acceptance all remain pending after this repair**; never call them pass until observed.

**Next:** checkout G24.4a, run `python -m unittest discover -s tests -p "test_c16_g193_mapping_runtime_optin.py" -v` then `powershell -ExecutionPolicy Bypass -File .\scripts\g24_4_windows_acceptance.ps1`. Keep F12/manual F9/mic Hold/Release unchanged; G25 only after acceptance.

---

## C16-G24.4 — Night City / Modern Black Camera Preview THEMES (2026-11-28 WIB)

**Current implementation branch:** `feature/c16-g24-4-preview-night-city-modern-black`, based on owner-reported satisfactory G24.3 `feature/c16-g24-3-camera-preview-layout-visibility`. [Complete new QA & acceptance](C16-G24-4-preview-night-city-modern-black.md). G24.3 owner visually/functionally accepted, but the historical G24.3 automated 43/1365/930 targets have not been supplied as a fresh Windows log here.

**G24.4 code committed, owner Windows build/test/physical theme acceptance PENDING:** New Capri Settings > Gesture Control > Tema Camera Preview dropdown **Night City (neon cyan/violet HUD)** / **Modern Black (monochrome graphite HUD)**. Preview ON renders themed fixed-size local camera image, skeleton/deadzone, LIVE/F12, pose/action, bounded diagnostics and optional dark native DWM caption; HIDE/OFF remain no-render while inference/gesture continue. Theme is local, session-frozen, persisted with strict allowlist and migration from existing G24.3 JSON. No new Mic or keyboard actions or avatar/OS privileges. Also corrects 25/26-argument G22.4 Drag/Scroll period parsing to preserve saved choices.

**Targets, not PASS until Windows:** new synthetic themes **46/46**, existing G24.3 preview **43/43**, G24.2 keyboard **36/36**, G9 offline **1411/1411**, VoiceBridge **9/9**, C# desktop build SUCCESS and avatar smoke **940/940**. Run `scripts/g24_4_windows_acceptance.ps1`, then manually check both themes, ON/HIDE/OFF, 4 sizes/positions, TopMost/Capri, F12, keyboard and gesture Mic Hold/Release. No silent auto-camera.

**Final gesture roadmap fixed by owner:** G24.4 THEMES, then **G25 FINAL QA & CHECKPOINT only**. G23 gesture Hold-to-Talk Hold/Release/hand-loss ending is accepted as sufficient; do not add new Mic behavior. Live preview toggles, custom positions/reset, profile cloning, universal Discord/Steam pointer and other enhancements are not gesture-release prerequisites. G23.4c generic mouse investigation remains inconclusive/parked, not a universal fix.

---

## C16-G23.1 — Mic owner-scoped protocol + bounded replay ledger (2026-11-27 WIB; WINDOWS QA PENDING)

**Active feature branch:** `feature/c16-g23-1-owner-scoped-mic-protocol` from **owner-verified G23.0** `checkpoint/c16-g23-0-owner-windows-verified-20261127`. [G23.1 PRE-CODE BACKUP](C16_G231_PRECODE_OWNER_PROTOCOL_BACKUP_20261127.md) was committed first; [complete G23.1 QA and architecture](C16_G231_MIC_OWNER_PROTOCOL_QA_20261127.md).

**Owner actual Windows G23.0 acceptance (log 20261127-131418):** corrected G22.4 focused **25/25 PASS**, G9 curated **1025/1025 PASS** (camera OFF, cursor_moves 0, cloud OFF), .NET main build **SUCCESS** (existing CS0649), desktop smoke **882/0 PASS**, Capri Full successfully completed **real manual F9 microphone → Whisper “Hello.” → response → Supertonic playback**, returned to F9 ready. No native gesture-to-Mic accepted or enabled. [Permanent owner checkpoint](C16_G230_OWNER_WINDOWS_ACCEPTANCE_CHECKPOINT_20261127.md).

**G23.1 source now committed, WINDOWS TESTS PENDING:** Adds pure Python `satou/voice/gesture_mic_protocol_g231.py` strict 512-byte versioned local start/submit/cancel request grammar, one pending/one active owner lease, explicit independent human Gesture+Mic consent, exact recognized Hold 300ms, VoiceEngine ACK within 2s, 500ms min submit/20s max capture intention, owner-token/session ID/replay check (bounded max128 IDs) and pure no-input revoke. Matching pure C# `CapriGestureMicWirePolicy.cs` strict parser + smoke. **It is deliberately NOT wired to VisualVoiceFeed or VoiceEngine's audio actions**; legacy GUI Mic toggle/F9 untouched. **`capri_mic_hold` remains BLOCKED for runtime in both languages**. No camera/Mic/cloud/AI/tool/keyboard start introduced. The next G23.2 must build a separately consented VoiceEngine owner-authoritative start/submit/cancel event bridge, not generic toggle.

**New QA targets (NOT PASS until owner Windows):** focused G23.1 Python **25/25**, curated G9 **1050/1050** (G23.0 verified 1025+25), .NET build SUCCESS, desktop smoke **892 checks/0 failures** (882+10), manual Capri F9 voice unchanged. No live Hold-to-Talk in G23.1. Keep F12/STOP and owner manual F9 as authoritative.

---

## C16-G23.0 — Capri gesture Mic ownership preflight (2026-11-27 WIB; WINDOWS QA PENDING)

**Active implementation branch:** `feature/c16-g23-0-mic-ownership-preflight` (parent G22.4 + test import correction `486dc2e0`). Immutable [G23.0 pre-source backup](C16_G230_PRECODE_MIC_OWNERSHIP_BASELINE_20261127.md) committed `a0f803be9d037036b5e7172abfeca5a80e1e79d7` before any G23 code. Full [G23.0 QA and ownership architecture](C16_G230_MIC_OWNERSHIP_PREFLIGHT_QA_20261127.md).

**Actual owner Windows G22.4 results (log 20261127-130405):** main .NET build **SUCCESS** (existing CS0649), desktop smoke **867/0 PASS**, Capri F9 ready, **but G22.4 Python focused FAILED import** (`BUTTON_WINDOW_MS` imported from wrong module), curated G9 **FAILED** (G224 import, observed=1 expected=25), not 1025/1025. Test-only hotfix `486dc2e0` removed bad unused imports and TestCase re-discovery, Windows **retest PENDING**. [Exact owner receipt](C16_G224_OWNER_WINDOWS_QA_20261127.md). Subjective owner "sepertinya sudah aman" is NOT automatic all-PASS.

**G23.0 implemented ONLY as pure offline preflight:** Adds `CapriGestureMicOwnershipPolicy.cs` side-effect-free C# class gating future Mic gesture start on distinct live session/request IDs, **independent human Mic permission** besides gesture session consent, stable Hold-only pose >=300ms, managed Capri `voice.ready` and authoritative phase idle, zero pending GUI/gesture Mic/Studio/character switch. Future accepted VoiceEngine ACK with separate owner token required before any gesture release may intend `SubmitOwnerOnly` after >=500ms or `CancelOwnerOnly` (short/F12); stale/replaced owner/session, disconnected bridge, manual F9/other phases produce `None`. This does **NOT** implement IPC, enable microphone or alter Python VoiceEngine; `capri_mic_hold` remains explicitly **disabled at runtime** in C# and Python. 15 fake C# smoke checks and project link added. No newly active gesture, camera, sound, keyboard or cloud effects.

**G23.0 OWNER QA PENDING:** Python corrected G22.4 focused **25/25 target**, curated G9 **1025/1025 target**; main desktop .NET build SUCCESS target, desktop smoke **882 checks/0 failures target** (old 867+15); Capri Voice F9/manual Mic unchanged. Only after owner Windows + real F12/hold/mic ownership gate will G23.1 implement dual consent and single-recorder event IPC. Do not start native gesture Mic from G23.0.

---

## C16-G22.4 — Rate limit reason audit + fully adjustable Drag/Scroll windows (2026-11-27 WIB)

**Current implementation branch:** `feature/c16-g22-4-live-rate-reason-and-window-controls` · [pre-source backup](C16_G224_PREUPDATE_RATE_DIAGNOSTICS_BACKUP_20261127.md) committed first `5ee959dbc09d089805494b64393bbc0f3297ffb5` · [complete G22.4 root cause, code and native QA](C16_G224_RATE_DENIAL_DIAGNOSTICS_QA_20261127.md).

**Verified owner G22.3 Windows baseline:** focused **25/25 PASS**, curated G9 **1000/1000 PASS** (camera OFF, cursor_moves=0, cloud OFF), .NET desktop build SUCCESS (historical CS0649), desktop smoke **850/0 PASS**, Capri Voice F9 ready. `Pasted text(20261127-124443).txt` contained no native actual-gesture rate reason. User reports continued limit messages even after selecting index finger and moving slowly; selecting index as neutral REARMS but does NOT reset any real rate budget.

**G22.4 source committed, Windows QA PENDING:** Audit identified **premature mapped scroll quota check** before repeat cadence / actual 4-way wheel movement and ambiguous preview rate wording. Fix checks per-direction scroll limit only when a new wheel is due, and 4-way scroll through the existing displacement-sensitive helper. Preview displays actual decision state (TRUE `BLOCKED CLICK/NAV/DRAG/SCROLL` only when a new injection was denied, distinct `QUOTA FULL`, `REARM NEEDED (NOT RATE)`, `COOLDOWN ... (NOT RATE)`, `WAIT POSE/STABILITY`). Capri approved session displays validated `Rate Cn/ns Dn/ns Sn/ns` even with preview hidden, last actual denial for 4s; Python emits only bounded numeric/enum messages, C# rejects unrecognized stdout and never surfaces private frames/window/coordinates. Keep existing Click/Nav 6/12/20/30 per 5/10/15/30s, Drag 2/4/6 and Scroll 50/100/150 count selectors, **NEW: Drag 10/20/30s and Scroll 15/30/60s period selectors** (default 30s/60s). Session-frozen 21-field tuning/23-field mapped CLI supports legacy input lengths, old JSON migrates only in memory.

**Targets NOT YET OWNER-VERIFIED:** G22.4 focused **25/25**, curated G9 **1025/1025**, desktop smoke **867/0** (850+17), desktop .NET build SUCCESS, Capri Full F9 Voice, real live Scroll stationary-when-full and full quota action, finger neutral, immediate UP on F12/STOP. No OFF/unlimited, no altered STOP/release or 150ms rearm; G23 remains blocked until native QA. Do not claim actual user symptom fully resolved absent new native status evidence.

---

## C16-G22.3 — Selectable Finger Neutral / Rearm (2026-11-27 WIB; WINDOWS QA PENDING)

**Implementation branch:** `feature/c16-g22-3-selectable-cursor-neutral-rearm` from owner-tested G22.2. Pre-source documentation backup `21e9446181416b18cee480305157f9810b91c711` [G22.3 baseline](C16_G223_PREUPDATE_NEUTRAL_REARM_BACKUP_20261127.md); full [G22.3 implementation, QA and native acceptance](C16_G223_SELECTABLE_NEUTRAL_REARM_QA_20261127.md).

**Verified old owner Windows evidence:** G22.1 focused **41/41 PASS**, curated G9 **975/975 PASS** (camera OFF, cursor_moves 0, cloud OFF), G22.2 focused **19/19 PASS**, .NET desktop build SUCCESS, smoke **842/0 PASS**, Capri F9 Voice ready. These are parent baseline results, NOT G22.3 acceptance.

**G22.3 new code committed; Windows/native QA PENDING:** Existing `index_only` had already been an enabled `cursor_move` neutral (150ms dwell) on default mapping; `CursorLandmark=8` is only coordinate source. User asked to designate an alternate finger for neutral to reduce rearm friction when switching actions. Capri Gesture Control gains **Gesture Neutral / Rearm** dropdown with default **all Cursor Move poses** (legacy), Open Palm only, or single exact finger **index/thumb/middle/ring/pinky**. Selected finger only arms if current frozen mapping explicitly has that pose **Enabled ON + Action Cursor Move**. Cursor moves normally for any other mapped cursor pose but such poses do not arm if not selected. Open Palm ALWAYS releases and can arm after 150ms; no-hand never arms. New preference stored/migrated in memory and sent on next approved Mulai as typed enum (19-field legacy-safe tuning, optional 21-field mapping suffix). Preview now identifies **OPEN PALM / INDEX or CURSOR MOVE 150ms** (rearm, not quota). **True G22.2 rate limits remain unchanged**; no auto-click after quota refill. F12/STOP, physical takeover, Hold/Drag UP-only release, lease, G22.1 foreground nav guard, no keyboard/Mic/cloud unchanged.

**New QA targets only (not Windows PASS):** G22.3 focused **25/25**, G9 curated **1000/1000** (owner baseline 975 + 25), desktop smoke **850/0** (842 + 8), .NET build SUCCESS, Capri F9 Voice ready and real index-gesture / Open Palm / disabled mapping / F12/STOP camera acceptance. G23 Voice hold remains gated pending native acceptance.

---

## Owner Windows result and synthetic test correction — 2026-11-27

Owner log `Pasted text(20261127-121600).txt`: G22.2 focused **19/19 PASS**, .NET desktop build **SUCCESS**, desktop smoke **842/0 PASS**, Capri Full F9 Voice ready. Curated G9 **FAILED** at G22.1 `test_nav_route_rejects_nonbool_flags_and_unknown_action` (41 discovered, 1 failure); **975/975 NOT achieved yet**. Root cause source-confirmed: the test mistakenly included the valid Python boolean `True` among malformed Trigger flags while `navigation_route("forward", trigger=True, hold=False, move_cursor=False)` must be permitted. The production dispatch's strict `type(trigger) is bool` is correct.

**Focused test-only fix** commit `7f0af2e33d459e0c46e437f1e31ddea71172b35f`: keep explicitly asserting that valid `True` routes to `navigate_forward`, test only malformed `1, 0, None, 1.0, "true", "__import__", "forward.exe"` for denial. No production input, UI, rate-limit or camera code was modified by this test fix. **Retest pending:** after `git fetch origin`, `git switch feature/c16-g22-2-responsive-gesture-rate-clarity`, `git pull --ff-only`, run G22.1 focused and curated G9 again; do not label G9 PASS before updated Windows log. Existing branch already present locally (earlier `git switch --track` showed 'branch already exists'), so do not use `--track` again.


---

## C16-G22.2 — Rate Limit Bisa Diatur (2026-11-27 WIB; WINDOWS QA PENDING)

**Active branch:** `feature/c16-g22-2-responsive-gesture-rate-clarity`, based on previous G22.1 (Windows QA pending). **Before-code backup commit** `94901410773051e6a42271931cbb54d1c1969c2c` and [backup documentation](C16_G222_PREUPDATE_RATE_LIMIT_BACKUP_20261127.md); [full QA and implementation](C16_G222_CONFIGURABLE_RATE_LIMITS_QA_20261127.md).

**User report:** every gesture switch appeared rate-limited. Root causes are distinct: (a) G22.1 quota was fixed **12 click/nav actions/rolling 30s** independently of configurable per-pose 20ms Cooldown; (b) quota was checked again on frames of an already-triggered one-shot gesture (false rate-limit status); (c) direct action→action switch still needs deliberate 150ms Open Palm rearm (not a rate limit). G22.2 checks quota only at a NEW real click/nav/hold dispatch and shows `DONE · OPEN PALM`, `READY`, `requires_neutral`, or genuine `RATE wait Ns` distinctly. Historical no-pose CLI diagnostics preserved.

**New Capri Settings → Gesture Control** has four independently selectable safe rate controls: **Click/navigation count 6/12(default)/20/30 per period 5/10(default)/15/30 seconds**, **Drag 2/4(default)/6 starts per 30s**, **Scroll 50/100(default)/150 events per 60s**. No unlimited option. Saved local JSON migrates older missing fields in memory, retains prior other settings and is never overwritten unless explicit Save. Exact 18-position Python tuning grammar and optional 20-position mapping suffix validated. Settings apply only after saving and fresh `Mulai Gesture` consent; camera remains OFF when changing Settings. Drag also consumes the shared button budget. F12, STOP, physical takeover, 150ms Open Palm rearm, 20ms min Trigger/Hold/Cooldown, max Hold, G22.1 browser/Explorer foreground guard, and 17-pose catalogue unchanged.

**G22.2 QA TARGETS, NOT PASS:** focused new **19/19**, G22.1 focused **41/41**, Python curated G9 **975/975** (prior 956+19), C# desktop smoke **842/0** (prior 834+8), .NET build SUCCESS and native behavior. **Last owner-verified milestone remains G21.5 (18/18, 915/915, 824/0, desktop .NET build SUCCESS, F9 ready).** G22.1 and G22.2 Windows tests still unverified; do not start G23.

---

## C16-G22.1 — Scoped mouse XBUTTON Forward/Backward (2026-11-27 WIB; WINDOWS QA PENDING)

**Implementation branch:** `feature/c16-g22-1-bounded-foreground-navigation`. **Backup BEFORE new source edits:** `5463b92e2102c30eb0372a92c107d442ade4a4ea`, [G22.1 baseline](C16_G221_PREUPDATE_BASELINE_BACKUP_20261127.md). Full [G22.1 QA, code audit and native safety checklist](C16_G221_BOUNDED_FOREGROUND_NAVIGATION_QA_20261127.md) · [Gesture tracker](C16_GESTURE_PROGRESS_TRACKER.md).

**Parent G21.5 verified owner Windows evidence (Pasted text 20261127-112725):** focused **18/18 PASS**, curated Python **915/915 PASS** (camera OFF, cursor_moves 0, cloud OFF), .NET desktop build **SUCCESS** (preexisting CS0649 only), desktop smoke **824/0 PASS**, Capri Full Voice F9 ready; owner says "sepertinya sudah aman" and requested next milestone. Detailed independent G21.5 real F12/STOP / all 4 landmark tests not supplied; no unsupported claim.

**G22.1 committed source; WINDOWS TESTS NOT YET REPORTED:** Extend only allowlisted `forward`/`backward` mapped actions as **Trigger ON / Hold OFF / MoveCursor OFF**. C# editor enforces this and pre-Start validation; Python strict snapshot parser independently rejects invalid modes. The one-session mapped gate requires Open Palm rearm, Trigger dwell, per-rule Cooldown, shared **12 button/navigation actions / rolling 30s**, F12/STOP/physical takeover and active exclusive lease. Navigation uses Win32 **XBUTTON1=Back / XBUTTON2=Forward** DOWN+UP with **UP-only** recovery on partial SendInput; no keyboard, URLs, Mic, tool or cloud. Native adapter fail-closed validates recognized Chrome, Edge, Firefox or File Explorer foreground **and the cursor is over that same top-level window**, rejecting unknown windows before input; windows/process info not logged. Rate refill and foreground change NEVER auto-navigate without new Open Palm. Camera remains OFF until human `Mulai` consent; 17 pose registry and G21.5 cursor landmark selector retained.

**New G22.1 QA TARGETS (NOT PASS):** focused **41/41** synthetic-only tests; G9 curated **956/956** (prior 915+41); .NET desktop smoke **834/0** (prior 824+10); main desktop build SUCCESS; Capri F9 Voice ready, plus owner real Chrome/Edge/Firefox/Explorer back and forward one-shot, invalid target no-op, XBUTTON physical takeover, STOP/F12, saved mapping checks. G23 Mic hold, G24 keyboard and G25 integrated QA remain gated/unimplemented.

---

## C16-G21.5 OWNER WINDOWS VERIFIED CHECKPOINT (2026-11-27 WIB)

**Documented before G22:** [G21.5 owner Windows checkpoint](C16_G215_OWNER_WINDOWS_ACCEPTANCE_CHECKPOINT_20261127.md). Owner log `Pasted text(20261127-112725).txt` confirms focused **18/18 PASS**, curated G9 **915/915 PASS** (camera OFF, cursor moves 0, cloud OFF), desktop .NET build **SUCCESS** (existing CS0649 only), desktop smoke **824/0 PASS**, Capri Voice F9 ready. Owner says G21.5 "sepertinya sudah aman" and authorizes G22. **Native detailed matrix (F12 hold release/all landmarks) not separately evidenced**, do not invent. G22 to be developed on new branch with fresh QA; G21.5 remains recoverable baseline.

---

## C16-G21.5 — Accurate rearm/rate hints + selectable fixed cursor landmark (2026-11-27 WIB; WINDOWS QA PENDING)

**Branch:** `feature/c16-g21-5-rate-hint-index-tip-cursor-consistency`. **Before-code backup** [G21.5 pre-update baseline](C16_G215_PREUPDATE_BACKUP_20261127.md) commit `d50d3f14bc808f55e1539ac698382a88932ec06c`; [G21.5 implementation + QA handoff](C16_G215_RATE_HINT_CURSOR_LANDMARK_QA_20261127.md) and [Gesture tracker](C16_GESTURE_PROGRESS_TRACKER.md).

**Owner Windows G21.4 actual result (Pasted text 20261127-110709):** focused G21.4 **19/19 PASS**, curated G9 **897/897 PASS**, .NET build SUCCESS (historical `CS0649`), desktop smoke **818/0 PASS**, Capri Full Voice F9 ready. Owner later notes detected Shaka and two 3-finger poses show `OPEN PALM then retry after limit` and cursor drifts when opening other fingers.

**G21.5 implementation committed, QA on Windows NOT YET RUN:** Preview now distinguishes **`mapped_requires_neutral`** (hold Open Palm 150ms, **not a rate limit**) from genuine click/drag/scroll quota waits with seconds, plus Hold/Drag limit, without changing rate-safety policies. Both mapped and G14 fallback use one frozen cursor anchor, default **MediaPipe index fingertip 8**, with Capri Gesture Control dropdown options `8 tip`, `6 PIP`, `5 index MCP`, `9 palm`; all other indices rejected. Chosen point persists in `capri-gesture-preferences.json`, older saved JSON missing field migrates **in memory** to default 8 without overwriting other preferences. UI → C# process → Python strict 14-field tuning → runtime gate aligned; optional mapping suffix accepted. **Scroll stays on palm 9, no cursor move; Open Palm/no-hand freeze/release unaffected.** G21.4 Trigger/Hold/Cooldown 20ms, Drag quotas, F12, STOP, full input safety preserved. Tests added **18 synthetic-focused (target 18/18)**, curated G9 **915/915 target** (prior 897+18), desktop smoke **824/0 target** (prior 818+6), .NET build SUCCESS target. None of these G21.5 targets are PASS yet; real camera acceptance required. Do not start G22 before native verification.

---

## C16-G21.4 — Trigger/Hold/Cooldown 20ms + action reliability (2026-11-27 WIB; WINDOWS QA PENDING)

**Branch aktif:** `feature/c16-g21-4-trigger-hold-20ms-pose-reliability` (langsung dari G21.3, tanpa reset/clean data pengguna). **Backup dokumentasi sebelum edit** commit `bf458ecb14a2143337ac51acbc43fb174f87d2df`: [Pre-update baseline](C16_G214_PREUPDATE_BASELINE_BACKUP_20261127.md); [QA dan handoff G21.4](C16_G214_LOW_LATENCY_POSE_COOLDOWN_QA_20261127.md) · [Gesture tracker](C16_GESTURE_PROGRESS_TRACKER.md).

**Owner G21.3 Windows log 20261127-104544:** Python G213 **18/18 PASS**, G181 **16/16 PASS**, G193 **27/27 PASS**, G9 curated offline **878/878 PASS** (camera OFF/cursor_moves 0/cloud OFF), main .NET build SUCCESS (preexisting `CS0649`), **desktop smoke FAILED** karena pemeriksaan emoji label G21.3 di `Program.cs:4494` (target 813/0 NOT achieved), Capri Full F9 voice ready. Native cam/gesture stop/hold/Drag pending. Owner reports detected Shaka and both 3-finger poses sometimes do not dispatch mapped action.

**New G21.4 source committed; Windows execution NOT VERIFIED:** C#/Python validation and Capri Settings Trigger dwell/Hold start/Cooldown now permit **min 20ms** (old max and persisted values retained, no automatic reset); popup, 17-pose mapping, consent, F12/STOP unchanged. Python mapped action age no longer hard-clamped at 150ms and mapped button cooldown follows profile rather than G14 legacy hidden 1400ms floor; single bounded pre-action misclassification blip (<=100ms) permitted before cursor-only/disabled transitions, **never** on no hand/Open Palm/pause release, active mouse DOWN or action-to-action switches. G21.3 emoji smoke repaired by putting emoji first in two numeric-label rows. Rate quotas, release-on-stop, neutral rearm, 250ms cursor hover settling and other safety rails remain. New focused **19 test target**, curated G9 **897/897 target**, C# smoke **818/0 target**, build SUCCESS target. **These are TARGETS, not PASS.** Real camera acceptance necessary before G22; 20ms is a configurable floor, not guaranteed real-world latency.

---

## C16-G21.3 — Four new finger poses + emoji UI + 13→17 migration (2026-11-27 WIB; WINDOWS QA PENDING)

**Current implementation branch:** `feature/c16-g21-3-17-pose-catalog-emoji-migration` (parent verified G21.2). [G21.3 QA and handoff](C16_G213_FOUR_NEW_POSES_EMOJI_MIGRATION_QA_20261127.md) · [Gesture tracker](C16_GESTURE_PROGRESS_TRACKER.md).

**Owner actual Windows G21.2 evidence (Pasted text 20261127-101649):** focused Drag **23/23 PASS**, G211 **13/13 PASS**, G193 **27/27 PASS**, G9 curated offline **860/860 PASS** (camera OFF/cursor_moves=0/cloud OFF), main .NET build **SUCCESS** (historical `CS0649 SettingsForm.receiveFacts`), desktop smoke **805/0 PASS**, Capri Full Voice F9 ready. Owner reports G21.2 good; this log does not independently prove native F12/STOP/UP or physical Drag. Current request: four additional distinct finger poses plus emoji in each Gesture Mapping pose label.

**G21.3 code committed, Windows QA PENDING:** Add `middle_only` (🖕), `pinky_only` (5️⃣🖐️), `thumb_index_middle` (👍3️⃣), `index_middle_ring` (✌️3️⃣) exact five-finger patterns; keep original 13 IDs in original order and append 4 new ones. Python `recognize_pose` and strict mapping registry now contain 17. Capri Settings `PoseNames` contains 17 emoji-prefixed Indonesian names and 17 matching unchanged ID strings. Prior saved v1 13-row JSON is accepted ONLY if it contains the exact complete original registry; C# safely adds disabled new four rows in memory on Load, preserving old actions/modes/timing/RuntimeEnabled without modifying file until user clicks Save. Python v1 mapping parser independently upgrades only that exact old 13 subset into immutable 17-row snapshot with new actions disabled; malformed 12/14–16/duplicate/unknown sets remain rejected. G21.1.2 popup lifecycle, G21.2 drag/mouse release, G20.2 consent, camera, Chat and Voice not modified; no new action auto-enabled. **New unverified QA targets:** focused G213 **18/18**, existing G181 **16/16**, G193 **27/27**, curated G9 **878/878**, .NET build SUCCESS, smoke **813/0** (+8 checks). Native new finger pose recognition and emoji dropdown acceptance still required before G22.

---

## C16-G21.2 — Bounded Drag kiri & release safety (2026-11-27 WIB; WINDOWS QA PENDING)

**Active branch:** `feature/c16-g21-2-bounded-drag-release-reliability` from verified G21.1.2. [G21.2 QA / handoff](C16_G212_BOUNDED_DRAG_RELEASE_QA_20261127.md) · [Gesture tracker](C16_GESTURE_PROGRESS_TRACKER.md) · [Roadmap](C16_G17_GESTURE_CUSTOM_ACTIONS_ROADMAP_20261127.md).

**Actual G21.1.2 Windows owner evidence (log 20261127-095858):** G211 focused **13/13 PASS**; G9 curated offline **837/837 PASS** (camera OFF / cursor_moves=0 / cloud OFF); main .NET desktop build **SUCCESS** (pre-existing `CS0649 SettingsForm.receiveFacts` only); desktop smoke **797/0 PASS**; Capri Full Voice F9 ready. Owner explicitly confirms dropdown is safe and requests continuation. Physical F12/STOP, real Hold/mouse release and camera performance were **not** shown in this log.

**New G21.2 committed code (Windows QA pending):** Enable existing `Drag kiri` from the separate gesture mapping menu ONLY as **Hold enabled / Trigger disabled / MoveCursor enabled** under the existing G20.2 Batal/Mulai consent. No action enabled by default; preserve historical v1 saved draft rows without migration/reset. Python snapshot and C# RuntimeSupported independently validate this strict combination. Existing Win32 left-down / bounded cursor-move / left-up is reused, never a new input API; one LEFTDOWN after neutral rearm and dwell, UP on Open Palm, missing hand, pose switch, camera gap, lease revoke, F12, STOP or physical takeover. On configured MaxHold cap, release before another move and require neutral rearm; failed release retains marker for existing bounded UP-only cleanup. Distinct sliding **4 Drag starts/30s** quota and existing **12 buttons/30s**, 15s hard cap and 6px physical takeover guard remain; never auto re-press as quota refills without neutral rearm. G21.1.2 native dropdown fix, G20.2 popup, cursor smoothing, G19.6 camera, voice/chat/mic, middle-click and scroll remain untouched. Mic/keyboard/Forward/Backward actions still blocked.

**New targets, not Windows-verified:** G212 fake-only **23/23**, G211 **13/13**, G193 **27/27**, G9 curated **860/860**, desktop C# smoke **805/0** (+8 explicit drag C# contract checks), desktop .NET build SUCCESS. Native on-screen Drag and F12/STOP/UP release acceptance mandatory before G22. [Full checklist](C16_G212_BOUNDED_DRAG_RELEASE_QA_20261127.md). Preserve all user backups/untracked files; no clean/reset/force push.

---

## C16-G21.1.2 — Single popup lifecycle & WinForms CloseCalled (2026-11-27 WIB; WINDOWS QA PENDING)

**Active branch:** `feature/c16-g21-1-2-single-dropdown-lifecycle-hotfix`, based on G21.1.1. [G21.1.2 QA](C16_G2112_SINGLE_POPUP_LIFECYCLE_QA_20261127.md) · [Gesture tracker](C16_GESTURE_PROGRESS_TRACKER.md) · [Roadmap](C16_G17_GESTURE_CUSTOM_ACTIONS_ROADMAP_20261127.md).

**Owner actual G21.1.1 Windows automated results (20261127-094810):** G211 focused **13/13 PASS**, G193 focused **27/27 PASS**, G9 curated offline **837/837 PASS** (camera OFF, cursor moves 0, cloud OFF), desktop .NET build **SUCCESS** (old CS0649 only), C# smoke **789/0 PASS**, Capri Full Voice F9 ready. **Native UI screenshots demonstrate a separate FAILED behavior**: Gesture Mapping Aksi/Pilih pose dropdowns stay open/overlap; a stale mapping list persists above Teleport FX's standard dropdown. No native F12/STOP/gesture mouse release evidence yet.

**G21.1.2 source committed (Windows build/QA PENDING):** Root cause: G21.1 set ToolStripDropDown `AutoClose=false` but still called `popup.Close(AppClicked/ItemClicked/Keyboard/AppFocusChange)`; WinForms pre-cancels these non-`CloseCalled` reasons when AutoClose is false, preventing `Closed` cleanup. New `CapriMappingPopupClosePolicy` always returns `CloseCalled` for explicit close requests (ESC, selection, outside click, focus/page hide), retaining deferred Close/Dispose to avoid prior re-entrant crashes. New `CapriMappingPopupSessionGate` serializes **one mapping popup per Settings**, waits for actual `Closed` before opening next, and cancels pending opens on Settings page switch, hide, close, or native ComboBox activation. Real `SelectPage` now explicitly closes mapping popup before changing pages. User's gestures, saved mapping, G20.2 consent UI, G21.1 dispatcher, camera/STOP/F12, cursor smoothing, voice/chat are untouched. Added 8 pure C# smoke checks → **new 797/0 target**, G9 remains **837/837**. These targets not yet owner-verified on G21.1.2; native no-overlap and lifecycle acceptance MUST be checked before G21.2 Drag.

---

## C16-G21.1.1 — QA discovery & desktop smoke build hotfix (2026-11-27 WIB; WINDOWS QA PENDING)

**Active branch:** `feature/c16-g21-1-1-qa-discovery-smoke-contract-fix`. [G21.1.1 QA & handoff](C16_G2111_QA_DISCOVERY_SMOKE_HOTFIX_20261127.md) · [Tracker](C16_GESTURE_PROGRESS_TRACKER.md).

**Actual owner G21.1 Windows log (20261127-094011):** `py_compile` PASS; G211 focused **26/26 PASS**, but 13 are unintentionally discovered G193 imported tests; G193 dedicated suite **27/27 PASS**. G9 curated stopped at G211 `count_mismatch`: expected 13, observed 26, zero test failures/errors; therefore **837/837 NOT established**. Main .NET build SUCCESS, only old `CS0649`. Desktop smoke failed to compile `CS0246 SettingsForm` at Program.cs(4830) because curated smoke project does not link the full SettingsForm class, so **789/0 NOT established**. User has not yet supplied native dropdown/F12/STOP test results.

**New targeted G21.1.1 code, Windows QA PENDING:** G211 test fixture imported as a module alias, preserving the 13 declared tests without discovering 13 G193 classes again. Extracted `CapriSettingsDropdownFocusGate` into already-linked `SettingsVisualTheme.cs`, wired the **real SettingsForm native ComboBox/mapping visibility** into the policy, then changed the C# smoke's nonexistent `typeof(SettingsForm)` reflection to test the actual shared gate (duplicate opens, separate native/mapping lifecycles and closure). No changes to mouse movement, gesture F12/STOP, G21.1 dispatcher safety, popup outside-click behavior or saved preferences. **Unverified new targets:** G211 13/13, G193 27/27, G9 curated **837/837**, C# smoke **789/0**, .NET build success. Native dropdown open/close and real gesture release still required before G21.2.

---

## C16-G21.1 — Mouse/Scroll dispatch + Settings dropdown stability (2026-11-27 WIB; WINDOWS QA PENDING)

**Active branch:** `feature/c16-g21-1-mouse-dispatch-dropdown-focus-stability` from G20.2. [G21.1 QA](C16_G211_DISPATCHER_DROPDOWN_QA_20261127.md) · [Tracker](C16_GESTURE_PROGRESS_TRACKER.md) · [Roadmap](C16_G17_GESTURE_CUSTOM_ACTIONS_ROADMAP_20261127.md).

**Actual owner G20.2 Windows evidence (20261127-092819):** Python focused G20 **10/10 PASS**, G9 curated **824/824 PASS** (camera OFF, cursor_moves=0, cloud OFF), desktop .NET build **SUCCESS** (historical `CS0649 SettingsForm.receiveFacts`), smoke **786/0 PASS**, Capri Full Voice F9-ready. Owner says G20.2 popup works but **Settings dropdown sometimes immediately disappears on click**. Exact control not identified. Native F12/STOP, mouse UP/hold and real gesture latency still not verified in shared terminal log.

**G21.1 code committed (Windows QA PENDING):** New pure `gesture_mouse_dispatch_g211.py` explicitly whitelists left/right/middle click, left/right Hold and scroll actions, preserving G19.3–G19.5 Trigger/Hold, click budgets, F12, pointer takeover and UP-only release. No new Drag/keyboard/Mic/Forward capabilities. Mapped gate now uses allowlisted routes and validated directional scroll; 13 fake-only regression tests added. Settings now tracks all ComboBox dropdown focus plus custom mapping picker; Capri suppresses only avatar HWND z-order *reassert* while menus are active. Gesture Mapping ToolStripDropDown uses explicit screen-point outside click dismissal instead of native AutoClose to avoid immediate disappearance; ESC/selection/owner hide and page-switch defer cleanup, preserving prior no reentrant disposal. Parent's custom dropdown was a plausible source, but exact owner-native issue remains unconfirmed. **Targets only, unverified:** G211 focused **13/13**, G193 regression **27/27**, G9 curated **837/837**, C# smoke **789/0**, desktop .NET build SUCCESS. Native dropdown repeat and F12/STOP/release acceptance required before G21.2 Drag.

---

## C16-G20.2 — Minimal Night City button-only gesture popup (2026-11-27 WIB; Windows QA PENDING)

**Branch aktif:** `feature/c16-g20-2-minimal-button-confirmation` (parent G20.1). [G20.2 QA & handoff](C16_G202_MINIMAL_BUTTON_CONSENT_QA_20261127.md) · [Gesture tracker](C16_GESTURE_PROGRESS_TRACKER.md) · [Roadmap G17–G25](C16_G17_GESTURE_CUSTOM_ACTIONS_ROADMAP_20261127.md).

**Owner's G20.1 actual Windows evidence (log 20261127-091334):** G20 focused Python **8/8 PASS**, G9 curated offline **822/822 PASS** (`camera=OFF; cursor_moves=0; cloud=OFF`), desktop .NET build **SUCCESS** (existing `CS0649` only), desktop smoke **784/0 PASS**, Capri Full Voice F9-ready. Owner screenshot confirms G20.1 Night City popup actually opens. User now requests to keep the Night City palette but **remove all required typing and detailed profile text**, show only duration/preview/how to stop + a concise mouse warning, place modal in the **screen center**, and offer two buttons **Batal/Mulai**. Owner says Gesture Mapping dropdown is fine; leave it untouched.

**New G20.2 committed implementation (Windows tests PENDING):** a centered `500 × 264` two-button Night City `CapriGestureConsentDialog` with title, `Durasi`, `Preview`, `Hentikan: F12 atau STOP / RELEASE` and a brief warning; no TextBox, no user-typed phrase, no profile block or Enter-key auto-start. Settings START and local Capri Chat `/` → Start Gesture share exactly the same modal. Only an explicitly approved `Mulai` click permits Save (Settings only) and native gesture `Start`; Cancel/ESC never starts. The existing fixed G20 `Mulai Gesture` string remains an **internal one-session C#→Python pipe token**, emitted only following button confirmation and checked before native imports/camera/desktop lock; it is not entered by the user or persisted. Native G15/G20 stop listener, F12, physical takeover, mouse release, session timer/manual, G19.6 camera reader, and mapping actions unchanged. `Start-Capri-Full.cmd` and Python G20 startup messages now describe button-only consent. **New automated targets, not yet tested:** G20 Python **10/10**, curated G9 **824/824**, desktop smoke **786/0**, main .NET build SUCCESS. Native modal center, button Batal/Mulai, F12/Stop/release and mouse behavior pending owner verification. Next milestone **G21**, only after this acceptance. Do not clear owner's untracked files.

---

## C16-G20.1 — Shared popup / direct slash Start correction (2026-11-27 WIB; WINDOWS QA PENDING)

**Active branch:** `feature/c16-g20-1-shared-consent-popup-slash-start-fix` from G20. [G20.1 QA](C16_G201_SHARED_POPUP_SLASH_START_QA_20261127.md) · [Tracker](C16_GESTURE_PROGRESS_TRACKER.md).

**Owner G20 Windows evidence (20261127-090458):** G20 focused Python **8/8 PASS**, legacy G15 **24/24 PASS**, G9 curated offline **822/822 PASS** (`camera=OFF; cursor_moves=0; cloud=OFF`), .NET desktop build SUCCESS with pre-existing `CS0649 SettingsForm.receiveFacts`. **Desktop smoke FAILED** at the third G20 summary assertion: expected case-sensitive `Mouse Windows`, but actual `CapriGestureConsentPolicy.SessionSummary` text used `mouse Windows`. Hence **778/0 was not achieved**. Capri Full launched Voice F9-ready; this is not native gesture/popup acceptance. Owner clarifies Settings dropdowns are fine; Start popup absent/hidden in native use and Chat `/` should start through the same popup instead of opening Settings.

**G20.1 code (Windows QA pending):** Fix summary text `Mouse Windows`, share `CapriGestureStartFlow.PromptAndStart` and fail-closed `TryApprovedStart` between Settings START and Chat `/` **Start Gesture**. Both show the same short-lived topmost Night City modal and require exact manually typed `Mulai Gesture`; Settings respects current editor Snapshot and saves only AFTER approval, Chat uses saved preferences without rewriting and NEVER opens Settings. Cancel/invalid phrase/failed save cannot call Start; process is still separately gated by Python G20 exact approval. Existing dropdowns untouched. Six new C# smoke assertions → **784/0 target**, parent **822/822 Python** unchanged; **Windows retest pending**. Next G21 only after popup visibility and native F12/Stop/release are accepted.

---

## C16-G20 — Night City consent, local slash and dropdown stability (2026-11-27; Windows QA PENDING)

**Active branch:** `feature/c16-g20-local-consent-slash-dropdown-stability`, based on owner-verified automated G19.6. [G20 QA](C16_G20_LOCAL_CONSENT_SLASH_DROPDOWN_QA_20261127.md) · [Gesture tracker](C16_GESTURE_PROGRESS_TRACKER.md) · [Roadmap](C16_G17_GESTURE_CUSTOM_ACTIONS_ROADMAP_20261127.md).

**Actual owner G19.6 Windows results (20261127-084958):** G19.6 focused **13/13 PASS**, full G9 curated offline **814/814 PASS** (synthetic camera OFF, cursor_moves=0, cloud OFF), .NET desktop build **SUCCESS** with known old `CS0649 SettingsForm.receiveFacts`, desktop smoke **771/0 PASS**. No real camera FPS/F12/native STOP or popup/selection tests in log; do not overstate. Owner reports a Settings dropdown disappears after click but has not identified exact selector. Source suggests native ToolStripDropDown opening during OnClick may be instantly closed by WinForms same-click modal filter.

**New G20 code (Windows not yet QA):** Capri-only local `/` Chat palette "Gesture Control" opens corresponding Settings page (no AI tools/no camera). Button START now shows themed modal preview of saved profile/duration/preview/real input/F12 and requires exact user-typed `Mulai Gesture` (case-sensitive; Cancel/Esc no Start), then existing Save+Start. Managed Capri child uses `--capri-gesture-g20` and a matching Python exact consent check before native load. Old G15 CLI/testing remains separately gated, and STOP protocol unchanged. Gesture Mapping custom pose/action popover opens **deferred after its initiating mouse-up**, with deduped opening, preserving existing deferred close/disposal; standard ComboBoxes not changed. New 8 fake Python tests: **822/822 G9 target**, plus 7 smoke assertions: **778/0 desktop target**. Both targets **pending native Windows run**. Do not claim dropdown behavior fixed until owner actually clicks it.

**Next gate:** run G20 focused Python, G15 regression, curated 822, smoke 778 and .NET build, then native dropdown click/selection/outside/ESC, popup Cancel/wrong phrase, explicit approved single-session Start and F12/Stop/release. After G20 UI/safety acceptance: G21 restricted mouse+scroll dispatcher audit, then G22–G25. Preserve untracked backups and Capri Voice/Chat.

---

## C16-G19.6 — Fresh frame capture and cursor pacing (2026-11-27 WIB; NATIVE WINDOWS QA PENDING)

**New active branch:** `feature/c16-g19-6-fresh-frame-capture-pipeline`, based on owner's Windows-accepted automated G19.5.1; see [G19.6 QA](C16_G196_FRESH_FRAME_CAPTURE_QA_20261127.md), [Gesture tracker](C16_GESTURE_PROGRESS_TRACKER.md), [Roadmap G17–G25](C16_G17_GESTURE_CUSTOM_ACTIONS_ROADMAP_20261127.md).

**Owner's G19.5.1 ACTUAL Windows results (log 20261127-083947):** G14.2 28/28 PASS, G19.5.1 4/4 PASS, G9 curated 801/801 PASS (synthetic, camera OFF, cursor_moves=0, cloud OFF), desktop .NET build SUCCESS (old SettingsForm.receiveFacts CS0649 only), C# smoke 769/0 PASS, Capri Full launched to Voice F9-ready. Owner reports **visible cursor smoothness improvement but ongoing stutter**, especially in longer runs or preview minimized. No real camera FPS/Infer/Preview/Camera-read measurements in submitted log; do not claim cause or native QA verified.

**G19.6 implementation, Windows QA PENDING:** Native approved Windows Capri G15 sessions use `LatestFrameCapture`, a single-slot camera-only background reader: new frames overwrite old without an expanding queue while MediaPipe/gesture mouse input/preview stay on main consented thread. Drop stale >250ms frames; fail closed after 750ms post-first-frame stall (2s first-exposure grace), 3 read failures after the gate is armed (prearm-only sync fallback on incompatible driver), or inability to join camera read before release (0.4s). STOP/F12, physical takeover, button UP-only cleanup, exclusive lease, G19.5.1 smoothing, G19.5 middle-button mapping, Voice/Chat and timers unchanged. Numeric-only Capri status adds `Frame drop`. New 13 fake-only Python tests: **814/814 curated target**, and two C# numeric parser smoke assertions: **771/0 smoke target**, **all unverified on G19.6 Windows**. Worker does not call OS input or expose images/hand coordinates. Driver buffering and GPU contention remain unproven.

**Product roadmap NEXT after G19.6 native acceptance:** G20 local Night City consent popup / slash-palette entry with exact `Mulai Gesture` replacing current G15 consent only after both Python and C# are upgraded and verified together; G21 restricted mouse/scroll dispatch; G22–G25 gated capabilities/integration. Preserve owner backups/untracked files. No `git clean` / hard reset.

---

## C16-G19.5.1 — Cursor micro-jitter stability hotfix (2026-11-27 WIB; WINDOWS QA PENDING)

**Active continuation branch:** `feature/c16-g19-5-1-cursor-microjitter-stability` from G19.5. [G19.5.1 QA](C16_G1951_CURSOR_MICROJITTER_STABILITY_QA_20261127.md) · [Gesture tracker](C16_GESTURE_PROGRESS_TRACKER.md).

**Owner G19.5 actual Windows evidence:** G14.1 focused **19/19 PASS**, G19.5 focused **8/8 PASS**, .NET build SUCCESS with old CS0649, desktop smoke **769/0 PASS**, Capri Voice F9-ready. Curated G9 **FAILED at G14.2 `test_jitter_below_deadzone_does_not_move` (28 tests observed, 1 failure)**, hence **797/797 NOT verified**. Initial cursor landmark offset of -0.001 followed by +/-0.001 at sparse 100ms frames still exceeded 0.0012 motion deadzone with prior G19.5 EMA alpha cap 0.45. G19.5.1 reduces only micro-noise alpha cap to 0.28 while retaining purposeful slow movement and larger-motion frame-time adaptation; 4 new fake-only tests increase curated **target to 801/801**, C# smoke remains 769/0. **Windows regression and native smoothness remain PENDING**; no live FPS/capture-read timeline has been provided to prove camera buffering, caching, or GPU contention. G19.5 native middle-click mapping remains untouched. Protect untracked backups; do not reset or clean.

---

## C16-G19.5 — Pointer micro-jitter + wheel-button click + camera-read metrics (2026-11-27 WIB; WINDOWS QA PENDING)

**Current continuation branch:** `feature/c16-g19-5-jitter-middleclick-camera-diagnostics` from G19.4.1. [QA and detailed retest](C16_G195_CURSOR_JITTER_MIDDLE_MOUSE_READ_QA_20261127.md) · [Gesture tracker](C16_GESTURE_PROGRESS_TRACKER.md).

**Actual owner G19.4.1 Windows evidence:** G19.3c focused **14/14 PASS**, G19.4 focused **19/19 PASS**, curated G9 **FAILED at `test_very_small_palm_jitter_stays_in_deadzone` in G14.1**; desktop .NET build SUCCESS with historical CS0649, desktop smoke **765/0 PASS**, Capri Full F9-ready. Owner still feels increasing cursor jerkiness after longer use and when preview minimized. **There are no measured FPS/read/infer timelines yet**. Static audit showed G19.4 time-aware EMA amplifies very small alternating landmark noise when frames are sparse; G19.4 only throttles preview painting, not blocking capture/inference/OS cursor work. No evidence of unbounded Python gesture frame cache. Native DShow camera queues or hardware contention remain hypotheses, not confirmed causes.

**G19.5 implementation (unverified):** cap EMA response to micro-noise while keeping large-motion frame adaptation; add capture read-time EMA/peak to numeric-only Capri performance status; enable per-pose `middle_click` as native mouse-wheel **button press/release**, NOT wheel rotation, with Trigger-only guard, existing rolling click budget, separate typed consent, F12 and failed partial-input UP-only recovery. Keyboard/Mic/navigation still not supported. New 8 fake-only tests → curated **797 target**, +4 C# smoke → **769/0 target**. **Do not claim smoothness or Windows QA passed** until owner reruns and shares results. Preserve all untracked local backup files; no hard reset or clean.

---

## C16-G19.4.1 — Preview pump Python syntax hotfix (2026-11-27 WIB; WINDOWS QA PENDING)

**Current continuation branch:** `feature/c16-g19-4-1-preview-pump-syntax-hotfix` (one-character fix atop G19.4, commit `034a89bb087660bf73743542caf9ded75012495b`). [Owner evidence and retest commands](C16_G194_SESSION_DURATION_AND_CURSOR_PACING_QA_20261127.md) · [Tracker](C16_GESTURE_PROGRESS_TRACKER.md).

**Owner G19.4 actual Windows test:** both G19.3c/G19.4 Python unittest modules fail at import due to `satou/control/gesture_runtime_g14.py:454` `SyntaxError: unmatched ')'`; curated G9 likewise stops at G14 after earlier modules PASS. Thus Python `14/14`, `19/19` and `789/789` are **NOT YET VERIFIED**. .NET build SUCCESS (old `CS0649`), desktop smoke **765 checks / 0 failures PASS** on original G19.4. G19.4.1 adds one missing opening `(` to multiline preview-pump `if`; no gesture timing, preview, cursor, mapping, privacy or F12 safety logic changed. **All Windows test reruns and real camera FPS/smoothness testing still PENDING on G19.4.1**. Preserve prior local changes and untracked files; no hard reset/clean.

---

## C16-G19.4 — Session timer or manual Stop + preview-independent cursor pacing (2026-11-27 WIB; WINDOWS QA PENDING)

**Latest branch:** `feature/c16-g19-4-session-duration-cursor-pacing` from G19.3c. [G19.4 QA](C16_G194_SESSION_DURATION_AND_CURSOR_PACING_QA_20261127.md) · [Tracker](C16_GESTURE_PROGRESS_TRACKER.md).

**Actual owner G19.3c Windows evidence:** focused 14-test suite **FAILED 1** (`test_directional_scroll_throttles_and_refills_without_pointer_moves`: got `scroll_hold_cap` vs expected `up`, because synthetic scroll ran past **configured 3-second MaxHold**); G9 curated **FAILED at same test**, NOT 770/770 PASS. .NET desktop build **SUCCESS** (only old `SettingsForm.receiveFacts` CS0649), C# smoke **758 checks/0 failures PASS**, Capri Voice F9-ready. Owner reports **no visible real Trigger rate cap** but says gesture cursor gets progressively jerky, noticeably when OpenCV preview minimized or closed; no FPS/timing evidence yet, so this is a usability report, **not proof of perceptual illusion**.

**G19.4 changes:** corrected 14-test synthetic G19.3c scroll rearm without weakening per-pose MaxHold; Capri Gesture Control now saves **5/10(default)/15/30/60 minutes or Manual until F12/Stop**, and explicit **Preview ON/OFF**. Existing G15 prefs JSON without new fields explicitly defaults **10min + Preview ON** to avoid silent unlimited hidden camera. Save does not activate webcam; Start still requires exact manual G15 consent. Timed sessions honor chosen duration without earlier 120k-frame timeout, while Manual disables only fixed time/frame/move quotas; F12/Stop, exclusive input lease, physical takeover, camera failure, button release, 15s Hold/continuous scroll and sliding action budgets remain. With preview ON, X/ESC/Q still **STOP**; minimization continues gesture but skips heavy draw; Preview OFF must be explicitly selected before Start and is shown in status.

**Performance hypothesis + instrumentation:** original every-frame serial landmark inference + skeleton/text overlay + `cv2.imshow/waitKey` may reduce effective FPS or produce UI stalls; no hardware diagnosis is confirmed. G19.4 paints preview at ~14FPS independently of the continuous gesture loop, skips drawing minimized/hidden, caches Win32 minimized detection, uses frame-time-adaptive cursor EMA to prevent low-frame-rate smoothing buildup, and emits **fixed numeric FPS/inference/preview latency** every 10 seconds, rendered by Capri Gesture Control even if preview hidden. No video/audio/frame/coordinate payloads. **19 new fake-only Python tests** → curated **789/789 TARGET** (770+19), **7 new C# smoke checks** → **765/0 TARGET** (758+7). **G19.4 native build and live smoothness QA PENDING**. Full test plan [here](C16_G194_SESSION_DURATION_AND_CURSOR_PACING_QA_20261127.md). Preserve all user untracked files/backups.

---

## C16-G19.3c — Recoverable mapped click/scroll rate limits (2026-11-27 WIB; WINDOWS QA PENDING)

**Current branch:** `feature/c16-g19-3c-recoverable-action-rate-limits` (parent G19.3b). [G19.3c QA](C16_G193C_RECOVERABLE_ACTION_RATE_LIMITS_QA_20261127.md) · [Tracker](C16_GESTURE_PROGRESS_TRACKER.md).

**Owner G19.3b verified Windows:** desktop .NET build SUCCESS with only historic `SettingsForm.receiveFacts` CS0649 warning, smoke **758 checks/0 failures PASS**, curated Python offline **756/756 PASS**, Capri Voice F9-ready. **Owner's new real-camera finding:** after several minutes of use, gestures stop triggering but cursor still moves.

**Confirmed software cause candidate:** G19.3b mapped `tick` enforced permanent cumulative `left_clicks + right_clicks >= MAX_ACTIONS (12)` and `scrolls >= SCROLL_MAX_PER_SESSION (100)` without resetting/refilling, while cursor movement remained available. User's actual preview reason/counters were NOT provided, so the code-level cap is confirmed but its responsibility for the particular run remains **not conclusively proven**.

**G19.3c fix:** mapped input only now uses **12 button actions per rolling 30s** and **100 scroll commands per rolling 60s**, both replenishing automatically without restarting a still-approved session; count only successful injections, preserve lifetime counters separately. Rate-limited preview reports `mapped_action_rate_limit`, `mapped_scroll_rate_limit`, `CLICK RATE ... wait Ns` / `SCROLL RATE ... wait Ns`, and an open-palm rearm hint. Legacy G14/G15 100-scroll cumulative behavior retained via default hooks; G19 mapped gate overrides those hooks. **Still enforced:** 10min hard session stop, 15s max Hold, 15s continuous scroll burst, 1.4s minimum action cooldown, mandatory neutral/open-palm rearm, manual consent, physical takeover, no-hand release and F12/STOP.

**New automated tests:** 14 pure/fake tests in `test_c16_g193c_recoverable_rate_limits.py`, curated G9 target **770/770** (756 +14), .NET smoke target remains **758/0**, build target SUCCESS; **G19.3c tests and real gesture acceptance PENDING Windows**. [Exact commands and manual acceptance](C16_G193C_RECOVERABLE_ACTION_RATE_LIMITS_QA_20261127.md). Do not clear logs/configs or any local untracked backups.

---

## C16-G19.3b — Satu Gesture Mapping aktif, tanpa draft/opt-in ganda (2026-11-27 WIB; WINDOWS QA PENDING)

**Current branch:** `feature/c16-g19-3b-single-active-mapping-no-draft` (parent G19.3a). [QA/handoff](C16_G193B_SINGLE_ACTIVE_MAPPING_NO_DRAFT_QA_20261127.md) · [Tracker](C16_GESTURE_PROGRESS_TRACKER.md).

**Owner G19.3a actual Windows:** 27/27 focused mapping Python PASS, **756/756 curated Python PASS**, **753 checks/0 failures desktop smoke PASS**, .NET desktop build SUCCESS (only historical CS0649), Capri Voice F9-ready. **Owner still reports custom gesture mapping not applied during real camera use** and requested removing `SIMPAN DRAFT`. Owner logs did NOT include actual gesture state/recognized pose/session branch, so root cause beyond the visible UI design cannot yet be proven.

**Confirmed conflict in UI flow:** Mapping page simultaneously exposed `SIMPAN MAPPING AKTIF G15` (three fixed old toggles), `SIMPAN DRAFT G19` (new per-pose editor), and a default-OFF `Aktifkan G19.3` checkbox. Saving new pose mapping with that checkbox OFF caused Start to use old G15 instead, even though all offline tests passed.

**G19.3b fix:** remove old G15 duplicate mapping controls, draft heading/button, and separate G19 runtime checkbox from Mapping page; leave one **SIMPAN MAPPING** button for per-pose action, Trigger, Hold and timing. New `TryBuildMappingSnapshot` sends any valid *existing* saved mapping on next manually consented G15 Start even when its old schema-v1 `RuntimeEnabled=false`. If no mapping file exists, legacy G15 fallback remains; corrupt file or enabled unsupported action blocks Start before camera. No automatic camera/OS input on save or app launch; F12/Stop, open-palm release, bounds and safety remain intact. Mapped preview now shows **recognized pose => configured action** so native issues can be distinguished from configuration not loading. Local user's saved JSON is neither deleted nor reset; G15 tuning is preserved.

**Targets G19.3b, NOT yet Windows-tested:** focused Python 27/27, curated Python **756/756**, desktop smoke **758 checks/0 failures** (753 +5), .NET build PASS; native camera/gesture acceptance pending. [Manual test and exact commands](C16_G193B_SINGLE_ACTIVE_MAPPING_NO_DRAFT_QA_20261127.md). Never assume offline passes prove physical clicks or recognition accuracy.

---

## C16-G19.3a — Opt-in runtime Gesture Mapping mouse/scroll (2026-11-27 WIB; WINDOWS QA PENDING)

**Current branch:** `feature/c16-g19-3a-mapping-runtime-optin-mouse`, from verified G19.2.5. [G19.3a QA](C16_G193A_RUNTIME_MAPPING_MOUSE_OPTIN_QA_20261127.md) · [Tracker](C16_GESTURE_PROGRESS_TRACKER.md) · [Roadmap](C16_G17_GESTURE_CUSTOM_ACTIONS_ROADMAP_20261127.md).

**Owner G19.2.5 actual Windows:** .NET main desktop build **SUCCESS** (historical CS0649 warning), .NET smoke **743 checks / 0 failures PASS**, Python curated G9 **729/729 PASS** (camera OFF, cursor_moves=0, cloud OFF), Capri Voice F9-ready. Owner confirmed Trigger/Hold/mapping settings save but **do not affect real gesture**, because G19.2.5 intentionally had only draft JSON, not runtime integration. Restart alone could not fix. Owner requested continuation.

**G19.3a implementation:** user must **opt into mapped runtime** via checkbox in Capri → Settings → Gesture Mapping and Save, then **STOP old gesture, explicitly type G15 consent and Start a NEW session from Gesture Control**. `CapriGestureProcess` reads validated local mapping once, passes a bounded UTF-8 Base64(JSON) `--mapping-g193` snapshot in `ProcessStartInfo.ArgumentList`; Python strictly validates before consent, chooses `MappedGestureGate` after the existing prearm and input lock; no mid-session reload. Runtime opt-in defaults OFF for legacy v1 JSON; old G15 behavior and preferences unchanged when OFF. Only fixed G14 cursor/mouse button/scroll actions are eligible; keyboard/Mic/forward/backward/middle/drag action IDs explicitly blocked from mapped activation (still draft-only if disabled). Per-pose Trigger once and Hold with bounded dwell/cooldown/max hold, open-palm/no-hand release, F12/Stop, physical takeover and scroll-stationary guard preserved. Existing invalid mapping file fails closed at Start; no automatic action or camera on Save.

**Safety/testing:** new `gesture_mapping_profile_g193.py` + `gesture_mapping_gate_g193.py`; 27 synthetic Python tests including fake G14 mapped gate selection; curated G9 total **756** target; +10 .NET smoke validations → **753 checks/0 failures target**; main .NET build PASS target. **All G19.3a Windows tests and native gesture action acceptance are PENDING**. Real Shaka/OK gesture recognition not yet calibrated with owner camera. Do not claim release-ready. [Exact Windows & native QA](C16_G193A_RUNTIME_MAPPING_MOUSE_OPTIN_QA_20261127.md). Keep user's local untracked backups intact.

---

## C16-G19.2.5 — Trigger / Hold independent checkboxes per pose (2026-11-27 WIB; WINDOWS QA PENDING)

**Current branch:** `feature/c16-g19-2-5-trigger-hold-mode-checkboxes`, parent owner-tested G19.2.4.2. [G19.2.5 QA](C16_G1925_TRIGGER_HOLD_MODE_QA_20261127.md) · [Tracker](C16_GESTURE_PROGRESS_TRACKER.md).

**Owner G19.2.4.2 actual Windows:** desktop .NET build **SUCCESS** with only historical `SettingsForm.receiveFacts` CS0649 warning; desktop smoke **734 checks / 0 failures PASS**; Python curated offline **729/729 PASS** (camera OFF, cursor_moves=0, cloud OFF); Capri Voice launched F9-ready. Owner reports new popup **seems stable**, not a full physical F12/gesture acceptance. Previous G19.2.4.1 `ToolStripDropDown ObjectDisposedException` was not reported again on owner G19.2.4.2.

**G19.2.5 implemented:** Capri Night City `Gesture Mapping` draft editor has **Trigger** and **Hold** checkboxes for each pose, selectable individually or both. When enabled a pose must have at least one; disabled draft may have neither. Trigger dwell input enables only when Trigger selected; Hold start/Max hold/Repeat enable only when Hold selected; protected neutral/open palm release modes are immutable. Mode flags stored as public init-only properties `TriggerEnabled` (default true), `HoldEnabled` (default false) on existing schema-v1 `CapriGesturePoseMapping` record; older local draft JSON missing both keys retains all pose/action/timing data and loads safe default flags. Legacy G15 active toggles, camera/session consent, F12/STOP, G19 draft-only runtime lock and popup safety remain unchanged. **Nine** new C# smoke assertions: **743 checks/0 failures TARGET**, Python remains **729/729 TARGET**, .NET build target PASS; all new-branch Windows tests UNVERIFIED.

---

## C16-G19.2.4.2 — Perbaikan ObjectDisposedException dropdown Gesture Mapping (2026-11-27 WIB; WINDOWS QA PENDING)

**Latest branch:** `feature/c16-g19-2-4-2-popup-disposal-race-fix` (parent G19.2.4.1). [QA/handoff](C16_G19242_MAPPING_POPUP_DISPOSAL_RACE_QA_20261127.md) · [Tracker](C16_GESTURE_PROGRESS_TRACKER.md).

**Observed owner G19.2.4.1 Windows results:** Python curated **729/729 PASS**, .NET desktop smoke **730 checks/0 failures PASS**, desktop .NET build **SUCCESS** (old CS0649 warning only), Capri Voice F9-ready. **Actual UI failure:** owner screenshot captured “Satou — Kesalahan antarmuka”; `%LOCALAPPDATA%\Satou\desktop-errors.log` identifies `System.ObjectDisposedException`, `Object name: System.Windows.Forms.ToolStripDropDown`, first inside native `ToolStripManager.ModalMenuFilter.CloseActiveDropDown` / `SetVisibleCore`, next in custom `CapriMappingPopupChoice.OnClick → CommitSelected → popup.Close` on `ListBox.WmMouseUp`. This strongly ties UI exception to new popup closure/dispose reentrancy, **not** Python G9 nor a failed build. Historical `voice_feed_eof` / `avatar_form_closing_UserClosing` at 12:31 precede the 12:33 popup exception; do not conflate them as a single cause.

**G19.2.4.2 implemented fix:** the custom two mapping pickers now defer native Close and Dispose to a later UI message via captured WinForms `SynchronizationContext`; native `Closed` never synchronously disposes its own dropdown, and input callbacks never directly close it. Per-popup close gate prevents repeated close commands and protects MouseUp/Enter/ESC/outside-click; owner picker disposal also schedules cleanup. Kept Night City popup, monitor-aware positioning, G19 draft-only mapping, G15 consent/F12, Capri voice unchanged. **Four** pure close-gate smoke checks added → **734 checks/0 failures TARGET** (plus Python 729, desktop build PASS); Windows native visual acceptance **PENDING**. Need verify repeated dropdown selection and Settings close/reopen; inspect fresh timestamps in desktop errors log if exception recurs.

---

## C16-G19.2.4.1 — Smoke CS0165 resumedPacket definite assignment (2026-11-27 WIB; WINDOWS QA PENDING)

**Branch terbaru:** `feature/c16-g19-2-4-1-smoke-resumedpacket-cs0165-fix` from G19.2.4. Owner G19.2.4 actually verified **main .NET build SUCCESS** (one old `CS0649` warning), **Python curated 729/729 PASS**, `.\\Start-Capri-Full.cmd` reached Voice F9-ready. Desktop smoke **FAILED TO COMPILE**, not an assertion failure: `Program.cs(4325,5) CS0165 Use of unassigned local variable 'resumedPacket'`. The new `out var resumedPacket` was inside a short-circuit `&&` chain before unconditional `?.Dispose()`. The G19.2.4.1 patch changes only `apps/satou-desktop-smoke/Program.cs`, calling the oversized JSON and resumed valid JSON parser **separately** before `Verify` and disposing the now definitely-assigned variable. No production code changed. Windows smoke **730 checks/0 failures target (UNVERIFIED)**; other targets 729/729 Python, main desktop build PASS, voice F9-ready. Then native Settings/Avatar long-use and `desktop-errors.log` investigation remains OPEN. [Previous root-cause investigation](C16_G1924_AVATAR_SETTINGS_LIFECYCLE_QA_20261127.md).

---

## C16-G19.2.4 — Avatar / Settings hilang saat mengedit Gesture Mapping (2026-11-27 WIB; WINDOWS QA PENDING)

**Current branch:** `feature/c16-g19-2-4-avatar-settings-lifecycle-audit` from owner-tested G19.2.3. [G19.2.4 QA](C16_G1924_AVATAR_SETTINGS_LIFECYCLE_QA_20261127.md) · [Tracker](C16_GESTURE_PROGRESS_TRACKER.md).

**Owner G19.2.3 Windows actual:** desktop .NET build **SUCCESS** (prior WFO1000 resolved; one historical CS0649 warning), smoke **726 checks / 0 failures PASS**, curated Python **729/729 PASS** (camera OFF, cursor_moves=0, cloud OFF), `.\\Start-Capri-Full.cmd` Voice F9-ready twice. **New defect reported:** after prolonged Gesture Mapping Settings editing, Capri avatar/Settings disappears while terminal Voice still runs. Console does not include desktop exception or exit evidence, so exact cause **NOT PROVEN**.

**Confirmed risky source path:** the managed C# voice display feed previously treated **a single malformed JSON event as terminal**; outer catch ended reader then `finally` called `Close()` on primary `AvatarForm`. G19.2.4 isolates malformed display packets and continues reading, adds content-free local lifecycle markers for avatar Hide/FormClosing/EOF/transport failure, reports even GUI exit code 0 in Python terminal, and bounds/disposes Settings mapping popups on repeated use or Settings disposal. **No automatically enabled camera/input or UI relaunch**; legacy G15/F12/Stop unchanged.

**G19.2.4 Windows targets, not yet observed:** desktop build SUCCESS, smoke **730 checks / 0 failures** (4 new guard checks), curated Python **729/729**. Owner must verify long-running Settings, avatar visibility, re-open behavior and dropdown; if it disappears again, capture `Get-CimInstance Win32_Process` and the tail of `%LOCALAPPDATA%\\Satou\\desktop-errors.log` to distinguish main process exit, unexpected pipe EOF, GUI exception or expected hide. Preserve all local untracked files.

---

## C16-G19.2.3 — WinForms WFO1000 SelectedIndex pada popup dropdown (2026-11-27 WIB; WINDOWS BUILD PENDING)

**Latest branch:** `feature/c16-g19-2-3-winforms-wfo1000-popup-fix` from G19.2.2. [G19.2.3 QA](C16_G1923_WFO1000_SELECTEDINDEX_QA_20261127.md) · [Tracker](C16_GESTURE_PROGRESS_TRACKER.md).

**Actual owner G19.2.2 Windows evidence:** curated offline Python **729/729 PASS**, smoke **726 checks / 0 failures PASS**. **Main .NET build FAILED**, error `WFO1000` at `SettingsForm.cs(1994,22)` on `CapriMappingPopupChoice.SelectedIndex`; old CS0649 warning also present. `Start-Capri-Full.cmd` correctly stopped at desktop rebuild failure, so **Capri Voice/Gesture did NOT start**. The G19.2.2 mapping popup visual fix remains **NOT owner verified**.

**Minimal G19.2.3 fix committed:** add `using System.ComponentModel;` and `[DesignerSerializationVisibility(DesignerSerializationVisibility.Hidden)]` on the runtime-only `SelectedIndex` property. Same correct WinForms serialization technique previously used to fix the G19.1.1 `DeadzonePercent` WFO1000. No popup behavior or G15 input, camera, mic, permissions, F12/STOP, JSON mapping or Python changed. Target on Windows: Python **729/729**, smoke **726/0**, build SUCCESS (historical CS0649 warning may remain), launch F9-ready; **all G19.2.3 targets not yet observed**. Once build passes, manually inspect pose/action popups for true z-order and scroll behavior.

---

## C16-G19.2.2 — Fix Gesture Mapping dropdown tertutup Settings (2026-11-27 WIB; WINDOWS UI QA PENDING)

**Latest branch:** `feature/c16-g19-2-2-mapping-dropdown-popover-fix`, parent G19.2.1. [G19.2.2 QA](C16_G1922_MAPPING_DROPDOWN_POPOVER_FIX_QA_20261127.md) · [Tracker](C16_GESTURE_PROGRESS_TRACKER.md).

**Owner G19.2.1 Windows evidence (OBSERVED):** Python gesture curated **729/729 PASS** (camera OFF, cursor_moves 0, cloud OFF); .NET desktop smoke **720 checks / 0 failures PASS** (prior missing source-link error resolved); main `dotnet build` **SUCCESS** with only existing `SettingsForm.receiveFacts` CS0649 warning; `Start-Capri-Full.cmd` voice launched F9-ready. **Owner screenshot** shows native `Aksi untuk pose` ComboBox dropdown list partially *underneath* Setting rows/window and visible beyond Settings bottom, not appearing above the content.

**G19.2.2 committed fix (native popup not yet owner verified):** replace only the two Gesture Mapping pickers `Pilih pose` and `Aksi untuk pose` with Night City styled `ToolStripDropDown` hosting scrollable `ListBox`. This top-level popup avoids sibling panel clipping / z-order, and has monitor working-area positioning with open-above fallback on constrained vertical space. Mouse, keyboard Enter/Escape, selection and old draft persistence callbacks retained. Global Settings ComboBox unchanged. Added `CapriMappingPopupPlacement.Place` pure geometry and **6 smoke checks**, so new targets **726/0 smoke**, **729/729 curated**, .NET build PASS. **Do not claim dropdown visual resolution before real Windows owner screenshot.** No change to local G15 runtime, keyboard/Mic permissions, F12/STOP, camera or mapping file semantics.

---

## C16-G19.2.1 — Perbaikan smoke CS0103/CS0246 missing mapping source (2026-11-27 WIB; WINDOWS QA PENDING)

**Branch terbaru:** `feature/c16-g19-2-1-smoke-mapping-source-link-fix`, parent G19.2. [QA/handoff](C16_G1921_SMOKE_MAPPING_LINK_FIX_QA_20261127.md) · [G19.2 UI QA](C16_G192_GESTURE_MAPPING_SEPARATE_UI_QA_20261127.md).

**Owner G19.2 Windows log verified:** Python full curated gesture **729/729 PASS** (camera OFF, cursor_moves 0, cloud OFF). `dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj` **COMPILE FAILED** with CS0103/CS0246 for `CapriGestureMappingPreferences` at `Program.cs` around 4312–4380; **720 smoke checks were not run**. Separately, `dotnet build apps/satou-desktop/Satou.Desktop.csproj` **SUCCESS** with previously seen `SettingsForm.receiveFacts` CS0649 warning. This is missing smoke-only explicit source linkage, not evidence of failing new pose recognition or G15 camera/input.

**G19.2.1 committed patch:** add `../satou-desktop/CapriGestureMappingPreferences.cs` explicit compile `Include` in `apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj`. No runtime/gesture/UI changes. **Windows retest pending**; targets Python 729/729, smoke 720/0, main desktop build success. Preserve local untracked files and existing G15 consent/Stop/F12. Next check both Gesture Control and Gesture Mapping pages with camera OFF.

---

## C16-G19.2 — Separate Gesture Mapping menu (2026-11-27 WIB; WINDOWS QA PENDING)

**Latest branch:** `feature/c16-g19-2-gesture-mapping-separated-ui` from owner-verified G18.1. [G19.2 QA](C16_G192_GESTURE_MAPPING_SEPARATE_UI_QA_20261127.md) · [Tracker](C16_GESTURE_PROGRESS_TRACKER.md) · [Roadmap](C16_G17_GESTURE_CUSTOM_ACTIONS_ROADMAP_20261127.md).

**New actual G18.1 owner evidence:** G18.1 pose catalog **16/16 PASS**, horizontal deadzone **10/10 PASS**, vertical **11/11 PASS**, G9 selfcheck **4/4 PASS**, curated offline **729/729 PASS** (camera OFF, cursor_moves=0, cloud OFF), desktop smoke **708 checks/0 failures PASS**, .NET 10 build **SUCCESS** with historical `SettingsForm.receiveFacts` CS0649 warning, `Start-Capri-Full.cmd` reached Voice F9-ready. These are tests of the old branch; new G19.2 Windows validation is still pending. Parent G9 stale-count failure is resolved.

**G19.2 implemented:** Capri Night City sidebar has separate **Gesture Control** (speed/sensitivity/smoothing/scroll tuning/deadzone 10–200, diagnosis, typed G15 Start/Stop) and **Gesture Mapping** (three existing G15 hold/scroll toggles, plus 13-pose/20-action **draft-only** editor with timing/cursor enabled fields and separate JSON). Existing G15 toggle storage/runtime/consent unchanged. Gesture Control merges currently saved legacy flags rather than accidentally overwriting them. Future actions are stored in versioned `capri-gesture-mapping-v1.json` but are **never used by the live dispatcher**, never opened camera and never invoked mouse/Mic/keyboard. Protected neutral/open palm always release. C# smoke adds **12** synthetic headless checks.

**G19.2 Windows targets (UNVERIFIED):** offline curated **729**, .NET smoke **720 checks/0 failures**, desktop build PASS. Manual UI acceptance must verify separate sidebar pages, controls saved independently and no OS actions during mapping editing. Test commands and exact user QA: [G19.2 document](C16_G192_GESTURE_MAPPING_SEPARATE_UI_QA_20261127.md). No real G18.1 camera pose calibration, G20 preview/consent popup or G21 custom action dispatcher implemented yet. Preserve local untracked backups; do not clean/reset.

---

## C16-G18.1 — Extended pose catalog / OK contact / stability (2026-11-27 WIB; OWNER WINDOWS PENDING)

**Latest development branch:** `feature/c16-g18-1-extended-pose-classifier-offline`, based on G19.1.3 (10–200% horizontal/vertical and G9 QA fix). [G18.1 QA](C16_G181_EXTENDED_POSE_CATALOG_QA_20261127.md) · [G19.1.3 QA](C16_G193_EXTENDED_DEADZONE_QA_20261127.md) · [Tracker](C16_GESTURE_PROGRESS_TRACKER.md).

**G18.1 source/test committed (NO native action wiring):** immutable registry for 13 pose IDs preserving old G14 identifiers, adding ring_only, shaka, ok (thumb-index fingertip contact + three other fingers extended), horns, ily. Ambiguous/missing hand returns `neutral_none`; thumb_index fingertip contact is conservatively neutral in the **new read-only classifier only**. Temporal recognition requires 2 frames + 150ms for candidate pose, immediate open_palm/neutral release, and resets on timestamp reversal or >250ms frame gap. Nothing here starts camera or sends Windows mouse/keyboard/voice input; existing G14/G15 runtime still unchanged.

**Owner latest verified G19.1.2:** Python 11/11 + 10/10 PASS; desktop 706/0 smoke PASS; .NET build SUCCESS (CS0649 old); launcher Voice F9-ready, user says custom deadzone works. G19.1.2 curated offline **FAILED** because `test_c16_g9_offline_qa_bundle.py` still expected 702 instead of new 713. G19.1.3 repairs this and expands palm width/height 10–200%; its Windows tests remain pending.

**G18.1 expected, NOT OBSERVED:** new G18.1 16/16, G19.1 10/10, G19.1.2 11/11, G9 meta 4/4, curated **729/729**, desktop smoke **708/0**, .NET desktop build PASS. Test in [QA instructions](C16_G181_EXTENDED_POSE_CATALOG_QA_20261127.md). After acceptance: G18.2 safe read-only pose preview, then G19 full custom mapping. Native scroll/click/drag final release testing still deferred per owner, but F12/STOP/release required before G21.

---

## C16-G19.1.3 — Deadzone horizontal/vertikal 10–200%; G9 regression QA fix (2026-11-27 WIB)

**Branch:** `feature/c16-g19-1-3-extended-deadzone-10-200-qa` from G19.1.2. [QA/Handoff](C16_G193_EXTENDED_DEADZONE_QA_20261127.md) · [Tracker](C16_GESTURE_PROGRESS_TRACKER.md).

**Owner G19.1.2 Windows actual:** 11/11 G19.1.2 Python PASS; 10/10 G19.1 Python PASS; .NET desktop smoke **706/0 PASS**, .NET build **SUCCESS** (known CS0649); `Start-Capri-Full.cmd` reached Voice F9-ready, gesture camera not shown tested. User confirms custom deadzone works. **Curated offline G9 FAILED** (not 713/713) at `test_c16_g9_offline_qa_bundle.py::test_counts_are_fixed_and_consistent`, since source remained hardcoded to 702 while 11 G19.1.2 tests increased allowlist total to 713.

**G19.1.3 implemented / Windows NOT VERIFIED:** both palm/thumbnail landmark exclusion axes now **10–200%**, default 100/100; G15/C# validation, local Python classification, cyan hand preview, static Settings ranges and old-profile persistence consistent. Repair G9 embedded test target **702→713**, adapt old boundary tests, +2 WinForms smoke checks. **Expected** focused 10 and 11, meta 4, curated 713, smoke **708**, build. No changes to G17.8 input consent, F12, camera startup, mouse/scroll mapping, Capri Voice/Chat. Wider zones may suppress thumb classification; do not automatically enable OS click/hold. This is not cursor-motion deadzone.

**Next:** owner run [G19.1.3 QA commands](C16_G193_EXTENDED_DEADZONE_QA_20261127.md); G18 extended pose recognizer may be developed offline in a separate branch, with native action mapping still deferred. Avoid `git clean`, reset, bulk stage or overwriting untracked files.

---

## C16-G19.1.2 — Deadzone telapak vertikal independen (2026-11-27 WIB; WINDOWS QA PENDING)

**New branch:** `feature/c16-g19-1-2-vertical-deadzone` from `feature/c16-g19-1-1-winforms-serialization-fix`. [G19.1.2 QA / resume](C16_G192_VERTICAL_DEADZONE_QA_20261127.md) · [Tracker](C16_GESTURE_PROGRESS_TRACKER.md) · [Roadmap G17–G25](C16_G17_GESTURE_CUSTOM_ACTIONS_ROADMAP_20261127.md).

**New observed owner G19.1.1 Windows evidence:** desktop smoke **698/698 PASS (0 failures)**; `.NET build` **SUCCESS** with one existing `SettingsForm.receiveFacts` CS0649 warning. `.\\Start-Capri-Full.cmd` reached Capri voice ready; camera stayed OFF. Owner reports custom deadzone working. This is proof of G19.1.1 Windows build/smoke and positive feedback for previous visual, **not** proof of full native cursor/scroll/F12 or G19.1.2.

**G19.1.2 CODE COMMITTED, NOT YET VERIFIED ON WINDOWS:** width (horizontal) 60–140% retained; height (vertical) gets **independent 60–140% slider** defaulting to 100%. Same depth scaling for Python thumb-in-palm classifier, local live overlay polygon and Night City static hand diagram. C# local JSON profile migration keeps old horizontal settings; G15 Python still accepts old 10-arg (height 100) and new exact 11-arg CLI. Both WinForms runtime-only preview properties have explicit `DesignerSerializationVisibility.Hidden`. No changes to manual consent, G17.8 startup, camera OFF defaults, F12/Stop, voice/chat, or cursor/scroll rules. **Not** a change to cursor-motion jitter deadzone.

**QA targets, not observed:** **11/11 new Python**, previous **10/10** G19.1, **713/713 curated offline**, **706/706 desktop smoke**, .NET build PASS, Settings width/height independently changing cyan zone and saving values while camera OFF. Physical gesture scroll/click/drag remains intentionally deferred until mapping editor is done; eventual stop/release tests mandatory.

**Next:** owner checkout G19.1.2 and run [QA commands](C16_G192_VERTICAL_DEADZONE_QA_20261127.md); then G18 deterministic extended pose catalog, G19 profile/mapping editor, G20 slash/consent/preview, G21+ gated actions. **Do not delete/stage unrelated untracked local files or backup files.**

---

## C16-G19.1.1 — WinForms WFO1000 serialization fix (2026-11-27 WIB; Windows build pending)

**Branch:** `feature/c16-g19-1-1-winforms-serialization-fix` (parent G19.1). [G19.1.1 Windows QA](C16_G1911_WFO1000_WINFORMS_FIX_QA_20261127.md) · [progress tracker](C16_GESTURE_PROGRESS_TRACKER.md).

**Actual owner G19.1 Windows evidence:** Python `test_c16_g191_deadzone_visual_contract.py` **10/10 PASS** and curated gesture offline **702/702 PASS** (camera OFF, cursor_moves=0, cloud OFF). **Desktop smoke FAILED TO COMPILE** and `.NET desktop build FAILED` with **WFO1000** at `CapriGestureDeadzonePreview.cs(60,18)` for `DeadzonePercent`. Existing `SettingsForm.receiveFacts` **CS0649** is only a previously seen warning. **No 697/697 smoke PASS on G19.1**; no Night City visual acceptance yet.

**G19.1.1 fix (COMMITTED / NOT YET VERIFIED ON WINDOWS):** explicitly mark `DeadzonePercent`, which is updated only by runtime Settings, with `[DesignerSerializationVisibility(DesignerSerializationVisibility.Hidden)]` (plus `using System.ComponentModel;`). This follows Microsoft's WinForms WFO1000 recommended serialization policy without disabling security analyzers or changing the user's saved deadzone values. Desktop smoke now has an additional reflection contract checking the `Hidden` attribute, **target 698 checks**, plus .NET build. Python tests should remain 10/10 and 702/702; rerun in G19.1.1 to confirm. **No changes** to hand visualization geometry, 60–140 thumb deadzone behavior, G17.8 native gesture startup, typed G15 consent, F12/Stop, Win32 input lock, Night City Chat/Mic or cloud/privacy.

**Next:** checkout G19.1.1, run Python + smoke + .NET build, and once PASS, inspect Settings → CAPRI AVATAR → Gesture Control while camera OFF. Vary **60 → 100 → 140** and confirm cyan hand deadzone width changes and saved preferences persist. Continue G18 recognizer and G19 custom mapping. Per user request, detailed physical scroll/click/drag testing remains deferred until mapping is customizable, with final F12/Stop and release safety gate unchanged.

---

## C16-G19.1 — Capri Night City customizable thumb deadzone + local hand visualization (2026-11-27 WIB)

**Active branch:** `feature/c16-g19-1-deadzone-hand-visual` from validated G17.8.1. [G19.1 QA + Windows visual acceptance](C16_G191_DEADZONE_HAND_VISUAL_QA_20261127.md) · [milestone tracker](C16_GESTURE_PROGRESS_TRACKER.md).

**Latest real owner Windows acceptance:** `feature/c16-g17-8-1-qa-stability-checkpoint` focused **10/10 Python PASS**, curated gesture offline **692/692 PASS** (camera OFF, cursor moves 0, cloud OFF). Earlier G17.8 desktop smoke **691/0 PASS**, .NET build success with prior CS0649 warning. User reports **real Gesture Start working** after G17.8 native prelock import change. No separate detailed pointer/scroll/F12 safety acceptance yet.

**New owner instruction:** **defer detailed native scroll, click and drag tests until the gesture action→pose mapping can be configured**. This is a change in test sequencing, **not** permission to skip F12/Stop/hold-release safety gate when new actions are implemented.

**G19.1 implementation (CODE COMMITTED / WINDOWS PENDING):** existing thumb-in-palm deadzone input extended from **80–120% to 60–140%** while preserving default **100%** and local saved JSON compatibility. Windows C# preferences, G15 Python CLI validation, and Python palm classifier/polygon preview use identical new bounds; no change to other cursor-motion deadzone. Settings → CAPRI AVATAR → Gesture Control now includes a locally drawn **Night City schematic hand** with cyan palm deadzone polygon whose width changes immediately with the numeric value, and a numeric percent/relative span caption. This diagram uses the same depth 0.18–0.87 and half-width 0.59 geometry as the classifier and can be viewed with **camera OFF**, without activating any tools, voice or OS input. Save still only persists for the **next explicit G15-authorized session**. It is NOT a live camera view or a fully customizable pose mapper.

**G19.1 Windows test targets, NOT yet owner-run:** **10** new focused fake-only Python cases, **702/702** total curated offline, **697/697** desktop smoke, .NET build and Settings visual check. Existing 692/692 owner evidence applies only to the parent G17.8.1. Full mapping, additional poses, Night City preview visibility/position/size, slash popup and typed `Mulai Gesture` remain planned for G18/G19/G20+. No new physical mouse tests until custom mapping is available; final release requires real camera/scroll/click/Stop checks.

**Resume:** from `feature/c16-g19-1-deadzone-hand-visual`, first run the G19.1 QA, then implement G18 pose catalog and G19 custom action profile editor, with valid hand/deadzone visualization in place. Keep the working G17.8 prelock startup and protect local untracked files/backups.

---

## C16-G17.8.1 — OWNER REPORTS REAL GESTURE STARTUP WORKING; Python QA hotfix (2026-11-27 WIB)

**Checkpoint branch:** `feature/c16-g17-8-1-qa-stability-checkpoint` based on `feature/c16-g17-8-prelock-native-import`. [Detailed owner evidence, test fix, Windows acceptance checklist](C16_G1781_OWNER_STARTUP_ACCEPTANCE_QA_20261127.md) · [living progress tracker](C16_GESTURE_PROGRESS_TRACKER.md).

**Latest owner report:** `saya test sudah bisa berjalan gesturnya, simpan update`. This is **positive real-device startup feedback for G17.8**, which changes the approved G15 process to preload cv2 and mediapipe **after manual consent, before STOP thread/input lock**. Preserve the G17.8 production runtime (no revert to G17.7). The screenshot accompanying this report still shows the **previous no-camera G15 diagnosis timeout** at `opencv_loading`; it does NOT contradict the user's separately reported successful native test. The attached terminal log reaches voice-ready but **does not include active camera/gesture frames/cursor/scroll/F12 details**. Therefore: **G17 startup OWNER-REPORTED WORKING; full safety/interaction acceptance PENDING**; do not claim G17 fully accepted until cursor smoothing, fist scroll cursor-frozen, open palm freeze, F12/STOP, and button-release validated.

**Owner Windows test evidence from G17.8:** G17.8 focused `test_c16_g178_prelock_native_import.py` **10 run, 6 pass / 4 ERROR**; curated offline G17.8 **FAIL** from same four errors (not 692/692 PASS); **691 desktop smoke checks, 0 failures PASS**, .NET build PASS with pre-existing CS0649 warning. Four failures were **test fixture errors**, not a demonstrated production failure: globally mocking `importlib.import_module` interfered with later `unittest.mock.patch` target resolution, triggering `AttributeError`, `KeyError('satou')` and synthetic `OSError` while entering test mocks.

**G17.8.1 test-only change:** replace the four global native-import monkeypatches with a patched **`_capri_preload_dependencies` helper** delegating to the real helper with a fixed fake `importer`. This exercises actual G15 preloading order, failure sanitization, buffered STOP and module injection without modifying global importlib. **NO change to running gesture, camera, Stop/F12, privacy, voice/mic/chat or Night City settings.** New G17.8.1 Windows focused **10/10**, curated offline **692/692** expected but **UNVERIFIED**; previous desktop smoke **691/0** and .NET build already owner PASS on G17.8.

**Next:** checkout G17.8.1, rerun focused and curated tests and desktop smoke; **do not** repeatedly start camera simply to validate this test-only patch. Separately confirm actual pointer, scroll, F12/Stop safety before final G17 acceptance; then proceed G18–G25 roadmapped extended poses, custom mappings, Night City camera preview ON/OFF/position/size, slash and typed `Mulai Gesture`, Mic PTT and keyboard shortcuts. User's untracked files/backups remain untouched. Legacy launcher `model=gemma3:4b` vs planned Groq Companion remains a separate issue.

---

## C16-G17.8 — Real G15 consent-first native library preload (2026-11-27 WIB; CODE COMMITTED / WINDOWS QA PENDING)

**Branch:** `feature/c16-g17-8-prelock-native-import` based on G17.7, preserving G16 Night City Voice, Mic, Chat/All Chat, manual gesture G15 consent and F12. [Owner G17.8 QA](C16_G178_PRELOCK_NATIVE_IMPORT_FIX_QA_20261127.md) · [living tracker](C16_GESTURE_PROGRESS_TRACKER.md).

**LATEST ACTUAL OWNER G17.7 WINDOWS EVIDENCE:** focused Python **8/8 PASS**, curated gesture offline **682/682 PASS** (camera OFF/cursor moves 0/cloud OFF), desktop smoke **686 checks/0 failures PASS**, .NET build PASS (preexisting CS0649 only). The actual Capri Night City **DIAGNOSA G15 · LOCK/STOP · TANPA KAMERA** screenshot returned **`OFF · DIAG G15 timeout | last_stage=opencv_loading | env_flags=00000000 | camera=OFF`** after 60s. The G17.6 managed no-camera doctor **without STOP reader + input lock + unfiltered stdout** had returned `ready; last_stage=landmarker_closed`. These three additional conditions were enabled together by G17.7, so individual causality is not yet proven. **Actual camera gesture is still BLOCKED**, no G17 native acceptance/checkpoint.

**G17.8 implementation (NOT owner-run):** fix the real G15 runtime import ordering. **Only after exact per-session manual consent** is accepted, pre-import `cv2` then `mediapipe` on the main thread **before** starting the STOP listener or acquiring the cooperative desktop-input lock; suppress third-party Python stdout/stderr during each native import, but retain exact Night City progress stages. Then start the original STOP listener and give any already-queued STOP 50ms before lock. Pass preloaded cv2/mp objects into `run_g14` and retain original model/camera/F12/button-release/scroll safety checks. Wrong consent/native exception fail closed with camera OFF; no forced termination of the real gesture process. The legacy G14 CLI remains distinct.

**G17.8 test targets only:** new **10** fake-only regression tests, curated **692/692**, desktop smoke **691**, .NET build. Existing G15/G17.2 mocked CLI tests updated to keep the fake GUI stdin pipe open; STOP queued during import has its own G17.8 regression. All **G17.8 Windows validation PENDING**. If offline passes, try only **one** manually consented native camera session with holds OFF, F12/Stop ready; record actual `CAMERA ON`, `ACTIVE`, cursor/scroll and full release before accepting G17. G18–G25 feature mappings/night-city camera-preview and `Mulai Gesture` consent remain roadmap-only; Groq-vs-gemma3 launcher mismatch remains separate.

---

## C16-G17.7 — Actual managed Capri doctor PASS; G15 STOP/lock parity next (2026-11-27 WIB)

**Current branch:** `feature/c16-g17-7-g15-lock-thread-isolation` based on G17.6, retaining G16 Night City/voice/chat/mic/G15 permission/F12. [QA G17.7](C16_G177_G15_LOCK_STOP_PARITY_QA_20261127.md); [living tracker](C16_GESTURE_PROGRESS_TRACKER.md).

**Latest actual owner G17.6 Windows evidence:** **10/10 focused Python PASS**, **674/674 curated offline PASS** (camera OFF/cursor moves 0/cloud OFF), **682 desktop smoke / 0 failures PASS**, .NET build PASS (CS0649 old). Full Capri Voice F9 ready; Night City Settings **DIAGNOSA STARTUP · TANPA KAMERA** screenshot showed **`OFF · DIAG ready | last_stage=landmarker_closed | env_flags=00000000 | camera=OFF`**. The managed WinForms-launched gesture venv can therefore import cv2/mediapipe and initialize/close HandLandmarker while Voice runs **when no G15 STOP thread and input lock are present**. This is **not** evidence that real camera/gesture works. Last native G15 screen from G17.5 still stuck at `Mengimpor OpenCV (cv2) · 89s`; 89s was the subprocess uptime, not OpenCV import duration. No G17 native checkpoint accepted.

**G17.7 code (owner Windows PENDING):** Add a separately permitted but strictly **no-camera** `--offline-g15-lock-parity` diagnostic, requiring the unrelated internal `AUDIT STARTUP G176` token, which exercises both G15's daemon stdin STOP listener and cooperative Windows input lock while running imports and local HandLandmarker. The Settings Night City page has **DIAGNOSA G15 · LOCK/STOP · TANPA KAMERA**. C# exact-token status allows `stop_listener_ready`, `input_lock_acquired`, `lock_denied`, `operator_stop` without arbitrary stdout; doctor remains cancellable/60s-bounded and does not start actual camera/input. The actual G15 STARTING elapsed label now tracks **time in the current phase** rather than overall child lifetime, correcting misleading `89s`. No change to gesture authority or safety limits.

**G17.7 QA targets, not yet passed:** 8 new fake-only G17.7 tests, curated **682** offline tests, desktop smoke **686** checks, .NET build. After verifying these, launch full Capri Voice but **do not start a real gesture**; run the G15 lock/STOP no-camera doctor once. Record `OFF · DIAG G15 <result> | last_stage=<fixed> | env_flags=<8 bits> | camera=OFF`. If ready, narrow remaining differences to G15 exact session paths, ExclusiveControl lease/camera device; if blocked, investigate lock/STOP interaction before further physical gesture attempts. Groq vs `gemma3:4b` companion routing remains separately pending and has **not** been proven to cause startup stall. G18–G25 custom gesture actions, camera preview settings, and shorter `Mulai Gesture` consent are still roadmap-only.

---

## C16-G17.6 — Comprehensive managed Capri gesture startup audit (2026-11-27 WIB; IMPLEMENTED / WINDOWS QA PENDING)

**Branch:** `feature/c16-g17-6-managed-startup-audit`, based on G17.5. **[Comprehensive source/audit/Windows test plan](C16_G176_FULL_GESTURE_STARTUP_AUDIT_20261127.md)** and [persistent milestone tracker](C16_GESTURE_PROGRESS_TRACKER.md).

**LATEST OWNER REAL WINDOWS evidence:** G17.5 focused **9/9 PASS**, curated gesture offline **664/664 PASS**, WinForms smoke **671 checks/0 failures PASS**, .NET build succeeded with pre-existing CS0649. Actual gesture-venv offline model preflight created/closed the local MediaPipe HandLandmarker: `result=ready; last_stage=landmarker_closed; camera=OFF`. But the latest **real Capri** screenshot after `.\\Start-Capri-Full.cmd` shows **`STARTING · Mengimpor OpenCV (cv2) · 89s`**, no CAMERA ON/ACTIVE or desktop input. The 89s are measured **since G15 child launch**, not specifically cv2 import time. Native G17 is **BLOCKED**, no accepted checkpoint. Voice launcher still uses `model=gemma3:4b` instead of intended Groq Companion, a separate routing discrepancy; no evidence this setting itself caused CV2 stall.

**Comprehensive source finding:** Voice Python launches WinForms using inherited environment/redirected stdin/stdout, which then launches a **separate gesture venv child** with its own redirected stdin/stdout. All prior successful G17.3/4/5 dependency tests were run from **PowerShell**, not in this real parent-child environment while Voice was active. Permission/hand model/OS input lock stages are separate; the G17.5 snapshot proves an `importing_opencv` phase was last received, but not necessarily the specific stuck native call. Blind reinstall or changing gesture thresholds is unsupported.

**G17.6 implementation (not yet tested by owner):** Add the Night City Settings button `DIAGNOSA STARTUP · TANPA KAMERA`. New G176 Python child requires an unrelated fixed no-approval token `AUDIT STARTUP G176`, imports the exact local gesture runtime, OpenCV/MediaPipe and model HandLandmarker, then closes it without opening webcam/reading hands/moving cursor/using mic/cloud. New managed `CapriGestureStartupDoctor.cs` launches this child using the same **gesture Python path, inherited WinForms environment, working directory and redirected stdin/stdout** as Start; it reports bounded whitelisted stage/elapsed/result plus a fixed eight-bit **environment *presence* mask** (never secret values or paths). Automatic **60s timeout** may terminate **ONLY this no-device child**; real G15 gesture keeps cooperative Stop/F12/no Kill and original typed per-session consent. During diagnostic, Start is guarded and Stop cancels the diagnostic. **Windows targets:** **10** G17.6 fake-only tests; **674/674** curated gesture offline; **682** desktop smoke; .NET build. All **PENDING owner execution**.

**Next:** Follow [G17.6 QA](C16_G176_FULL_GESTURE_STARTUP_AUDIT_20261127.md). After tests, start Capri Voice but **do not click START GESTURE**. Use the new Night City diagnostic button once and record `OFF · DIAG <result> | last_stage=<phase> | env_flags=<mask> | camera=OFF`. If the no-camera child blocks, audit inherited environment/native import/resource contention. If it succeeds but G15 Start blocks, audit the remaining differences: G15 stdin STOP listener, desktop input lock and timing. G18 poses and G19/G20 preview controls and `Mulai Gesture` consent remain roadmap-only.

---

## C16-G17.5 — Actual HandLandmarker model preflight (2026-11-27 WIB; CODE COMMITTED / WINDOWS QA PENDING)

**Branch:** `feature/c16-g17-5-landmarker-preflight`, parent G17.4, preserving G16 Night City Chat/Mic/avatar, manual G15 consent and F12. [QA G17.5](C16_G175_LANDMARKER_PREFLIGHT_QA_20261127.md), [living tracker](C16_GESTURE_PROGRESS_TRACKER.md).

**G17.4 actual Windows proof:** focused **9/9 PASS**, curated offline **655/655 PASS**, camera OFF, cursor moves zero, cloud OFF. Actual gesture venv combined imports all succeeded: `isolated_pair=ready`, `normal_pair=ready`, `runtime_pair=ready` (all `last_stage=mediapipe_ready`). These tests did **not** initialize the MediaPipe HandLandmarker task, open a webcam, or arm the cursor; **native gesture remains BLOCKED**, and no current G17.4 live startup stage was supplied. Previous 671 desktop smoke PASS was observed at G17.3, not newly in the G17.4 log.

**G17.5 implementation:** a restricted `gesture_landmarker_preflight_g175 --offline-landmarker` probe uses the local `workspace/models/hand_landmarker.task` model with the **same** MediaPipe VIDEO/num_hands=2 task graph as the gesture runtime in a 60s-bounded diagnostic child. Fixed `result` and `last_stage` report model validation, OpenCV/MediaPipe import, task initialization/close without camera, mouse, mic, cloud or unrelated file content. This child may safely be terminated on diagnostic timeout because it never acquires a desktop-input lease or opens VideoCapture; **do not apply forced termination to live gesture child**. New **9 fake-only tests**, curated G17.5 target **664**, desktop smoke target remains **671**. **Owner Windows G17.5 test execution PENDING; no PASS claimed yet.**

Next: run [G17.5 owner commands](C16_G175_LANDMARKER_PREFLIGHT_QA_20261127.md) using gesture Python venv. If model preflight times out or fails, do not initiate real camera gesture. If it succeeds with Capri stopped, repeat once with Capri Voice F9 ready but gesture OFF to isolate resource contention; only then test native startup with explicit consent. Groq-vs-legacy `gemma3:4b` remains a separate model routing discrepancy. G18–G25 custom poses, Night City preview settings and `Mulai Gesture` consent not implemented.

---

## C16-G17.4 — Combined-import startup isolation (2026-11-27 WIB; CODE COMMITTED, WINDOWS QA PENDING)

**Branch:** `feature/c16-g17-4-startup-import-matrix`, base `feature/c16-g17-3-import-hang-diagnostics`. [G17.4 QA](C16_G174_GESTURE_IMPORT_MATRIX_QA_20261127.md), [durable progress tracker](C16_GESTURE_PROGRESS_TRACKER.md).

**Owner Windows G17.3 outcomes (now verified):** `test_c16_g172_startup_stop_lifecycle.py` **8/8 PASS**, G17.3 focused **10/10 PASS**, gesture offline **646/646 PASS** with camera OFF/cursor moves zero/cloud OFF; desktop smoke **671 checks/0 failures PASS**; .NET build PASS with known CS0649 warning. Gesture-specific Python 3.12.4 isolated import probe: **cv2=ready, mediapipe=ready**. Full Capri voice launcher reaches F9 ready; owner reports gesture **still cannot start**. No current G17.3 Native Settings startup phase or `stop_at` was provided in this latest log. The earlier combined loading stage at **189 seconds** belongs to the G17.2 attempt. Native G17 remains **BLOCKED**, not accepted, no checkpoint. Legacy Capri `model=gemma3:4b` remains a separate provider-routing issue.

**Code-only G17.4:** add three controlled, timeout-bounded **offline-only** import checks using the actual gesture venv: Python `-I` imports cv2 + mediapipe sequentially, normal Python imports the same pair sequentially, then normal Python loads `satou.control.gesture_runtime_g14` before those imports. Parent reports fixed `ready/timeout/import_failed/launch_failed` and last fixed stage only, no private stdout/frames, no camera, desktop input, Mic or cloud. This isolates whether G17.3 single-isolated imports hid a same-process conflict, `-I` environment difference, or runtime import interaction. **No startup performance cure claimed yet**. New G17.4 tests: **9 mock-only**, curated offline target **655**, desktop smoke remains 671. **G17.4 Windows validation PENDING.** Next run `& ".\\workspace\\.venv-gesture\\Scripts\\python.exe" -m satou.control.gesture_startup_matrix_g174 --offline-matrix` after the offline gates; optionally repeat while managed Capri Voice is ready but **before** any gesture start. Use results to pick the smallest validated repair. No G18–G25 changes yet.

---

## C16-G17.3 — Isolate import hang, fix G17.2 offline discovery (2026-11-27 WIB; WINDOWS QA PENDING)

**Current implementation branch:** `feature/c16-g17-3-import-hang-diagnostics` based on `feature/c16-g17-2-startup-stop-lifecycle`, G16/G17.1 preserved. [G17.3 exact test plan](C16_G173_DEPENDENCY_IMPORT_HANG_QA_20261127.md), [durable progress tracker](C16_GESTURE_PROGRESS_TRACKER.md).

**Latest real owner G17.2 evidence:** `test_c16_g172_startup_stop_lifecycle.py` printed **14/14 PASS**, but six tests were unintentionally imported from G14 `unittest.TestCase` fixture; curated offline bundle **FAILED** at `observed=14; expected=8`, so **636/636 never passed**. Desktop smoke **667 checks, 0 failures PASS**, .NET build PASS with old CS0649 warning. Native Capri gesture **still BLOCKED** at `STARTING · Memuat OpenCV / MediaPipe · 189s`; no real camera/ACTIVE/scroll/cursor acceptance. Exact stalled native import **unknown**. Launcher ready F9 with separate `gemma3:4b` cloud-routing discrepancy.

**G17.3 code changes:** G17.2 unittest imports its mock fixture **module**, not `G14MockRuntimeTests` TestCase directly; G15 consented startup now shows fixed separate stages `importing_opencv`, `opencv_ready`, `importing_mediapipe`, `mediapipe_ready`; Capri Night City Settings displays exact stage/elapsed and rejects arbitrary subprocess output. New **offline-only** `satou.control.gesture_dependency_probe_g173 --offline-import-check` launches only the gesture Python itself with restricted `cv2` and `mediapipe` isolated subprocess imports (30s timeout each, no camera, input, mic, cloud or file output); STOP can abort at the safe boundary between imports. **No package installations, no reconfiguration, and no claim imports are repaired yet.** Existing G15 manual typed approval/F12/Stop/voice remain unchanged.

**G17.3 tests are written, NOT owner-validated:** target **8/8 G17.2 tests**, **10/10 G17.3 synthetic tests**, **646/646 curated offline**, **671 desktop smoke** plus .NET build. If this passes, run the offline import probe using `.\\workspace\\.venv-gesture\\Scripts\\python.exe` before any new real camera session. If `cv2` or `mediapipe` times out, diagnose that module rather than continuing to G18. **No G17 native checkpoint accepted yet**; G19/G20 custom Night City preview and `Mulai Gesture` still pending.

---

## C16-G17.2 — Capri gesture STARTING and STOP lifecycle (2026-11-27 WIB; CODE COMMITTED, WINDOWS QA PENDING)

**Current branch:** `feature/c16-g17-2-startup-stop-lifecycle` based on G17.1, safeguarding G16 full Capri Night City voice/chat/mic. **[G17.2 QA and exact Windows commands](C16_G172_GESTURE_STARTUP_STOP_LIFECYCLE_QA_20261127.md)**, **[persistent owner acceptance tracker](C16_GESTURE_PROGRESS_TRACKER.md)**.

**User's G17.1 actual Windows verification:** focused **11/11 PASS**, curated gesture offline **628/628 PASS** (`camera=OFF`, `cursor_moves=0`), desktop smoke **659 checks/0 failures**, .NET build PASS with preexisting `CS0649`. Full launcher reached `Siap menerima input F9`. **Native gesture BLOCKED:** after manual START, Capri stayed `STARTING · Izin terkirim; kamera hanya untuk sesi ini`; clicking Stop/Release appeared to start gesture briefly and stop. Do NOT mark cursor/scroll/native camera reliable or G17 accepted. Existing owner backups/untracked files must remain untouched.

**Audit and new code:** Python G15 child used `input(prompt)` whose redirected prompt has **no terminating newline**. The first `[C16-G15] camera_active` marker could be concatenated to that prompt and fail WinForms' exact-line matcher. G17.2 emits line-delimited prompts and fixed progress stages for consent, input lock, model check, dependency load, HandLandmarker initialization, camera open and prearm. Capri shows stage + elapsed seconds; on Stop final OFF may include `stop_at=` phase; all fields are fixed local tokens, never camera frames, coordinates or arbitrary Python output. Python checks cooperative Stop before entering slow camera hardware steps, after native opening and before centering; Stop-before-camera never opens camera. Stop during an already-running noninterruptible native call may finish upon return, but camera is released and input is not armed. No change to G15 typed consent, G16 voice/mic, safety gates or G19/G20 Night City preview/`Mulai Gesture` roadmap.

**G17.2 TEST TARGETS ONLY:** 8 new fake-only focused tests, **636** curated offline, **667** desktop smoke and .NET build; **NO owner results yet**. Review [G17.2 QA](C16_G172_GESTURE_STARTUP_STOP_LIFECYCLE_QA_20261127.md) before consented native retest; capture the last stage and `OFF · ... stop_at=` if blocked. Provider `model=gemma3:4b` remains a separate model-routing discrepancy, not established as cause of gesture startup. G18 new poses and G19/G20 customizable Night City mapping/preview/consent remain blocked on G17 native acceptance.

---

## C16-G17.1 — Pointer OS readback & easier scroll, Capri diagnostics (2026-11-27 WIB; CODE COMMITTED / WINDOWS QA PENDING)

**Active implementation branch:** `feature/c16-g17-1-pointer-scroll-diagnostics` (parent `feature/c16-g17-gesture-custom-actions-roadmap`, preserving owner-verified G16). Source changes: `gesture_three_modes_g14.py` now reconciles a successful SetCursorPos with **actual bounded ≤6px readback** and preserves fractional pointer movement, classifies invalid positions separately, and retains fail-closed physical takeover / no retry on Windows rejection. Fist scrolling uses normalized trigger **0.014** (was 0.018) and axis dominance **1.10** (was 1.20), still rejects truly diagonal scroll and **never moves cursor** while scrolling. F12, session caps, OS input lock, button release and separate G15 consent unchanged.

**New local audit:** `gesture_runtime_g14.py` emits once-only non-private counters; `CapriGestureAuditPolicy.cs` strictly parses 6 numeric-only fields; Capri Gesture Settings OFF status shows M!/R!/A/T/S! and Night City explanation. No screenshot/camera point/media, mouse coordinates, LLM tools or cloud payloads. New source QA: **11 synthetic tests** added to fixed gesture offline suite (target **628**, compared with previous observed G16 617), **6 new desktop smoke checks** (target **659**, compared with previous observed G16 653). **G17.1 actual Windows execution and native cursor/scroll acceptance are still PENDING.** The previous G14.4 `cursor_move_failed`/takeover outcomes are not proven resolved. The future `Mulai Gesture`, custom gesture rows, `/` popup, camera preview ON/OFF/position/size and keyboard/Mic hold remain ROADMAP ONLY.

**Read:** [G17.1 source/QA/hardware tests](C16_G171_CURSOR_SCROLL_RELIABILITY_QA_20261127.md), [living acceptance tracker](C16_GESTURE_PROGRESS_TRACKER.md) and [complete G17–G25 plan](C16_G17_GESTURE_CUSTOM_ACTIONS_ROADMAP_20261127.md). Do not clear owner's untracked files, roll back G16, force-push or report test targets as PASS. Next: run 11+628+659 offline/build on the owner Windows, then optional explicitly consented camera input tests before any G18–G24 OS action expansion.

---

## C16-G17–G25 — Gesture remapping / slash confirmation / Mic PTT ROADMAP (2026-11-27 WIB; PLAN ONLY)

**New planning branch:** `feature/c16-g17-gesture-custom-actions-roadmap` (based on G16; no production gesture or input behavior changed). **[Detailed G17–G25 roadmap](C16_G17_GESTURE_CUSTOM_ACTIONS_ROADMAP_20261127.md)** and **[persistent progress/acceptance & resume tracker](C16_GESTURE_PROGRESS_TRACKER.md)** are the authoritative G17+ handoff; update them plus `PROJECT_STATUS.md` and the current milestone QA with every completed subtask and every owner-verified acceptance. The roadmap records milestones for: G17 native pointer+scroll reliability, G18 expanded poses (🤙/👌/👍/🤘/🤟/ring-only), G19 versioned custom mapping (dwell/hold/cursor flags + five keyboard slots), G20 Capri `/` local popup requiring typed per-session consent, G21 mouse/scroll, G22 forward/back, G23 Mic hold-to-talk using existing VoiceEngine, G24 allowlisted keyboard combos and G25 integrated Windows acceptance. **Not yet implemented**, and destructive OS input is disabled until separate consent and device QA. Keep previous G15 gesture mappings and all release/stop limits.

**Owner's G16 Windows results received in this continuation chat:** 5/5 G16 source contract tests PASS, 617/617 offline gesture suite PASS (`camera=OFF, cursor_moves=0, cloud=OFF`), 653/653 desktop smoke PASS, and `Start-Capri-Full.cmd` built successfully with old `CS0649` warning. A manual F9 recording successfully produced Whisper transcript, AI answer and Supertonic audio. **This is not a live camera+voice concurrency test**; prior real `cursor_move_failed` / `manual_pointer_takeover` remain unresolved. The owner log also showed `model=gemma3:4b` and `response_runtime=legacy` (separate provider routing discrepancy; don't silently claim active Groq companion in that observed run). Preserved G16 baseline: `feature/c16-g16-capri-unified-voice-chat-gesture`. User's numerous local untracked files must not be deleted or swept into commits.

**Latest requested design additions (PLANNED, not yet implemented):** Camera preview ON/OFF independent from approved gesture detection; preview position (4 corners or custom drag), size (small/medium/large/custom), preserve aspect ratio/multi-monitor bounds; no camera startup from toggling preview; all Capri Gesture Settings, preview window, / palette, confirmation popup and status elements in Night City/Dock style. Replace the old manual consent text input with **`Mulai Gesture`**, typed manually each session and validated by **both** C# and Python after an atomic versioned protocol update; the current G15 runtime still requires the older phrase until the G20 implementation is tested. Camera preview OFF cannot disable F12/Stop; `cv2.imshow` / window-close lifecycle must be refactored to support hidden preview. Every progress increment must have branch, source changes, test observed/expected, native owner acceptance status, blockers, checkpoint and exact resume command documented in the tracker.

---

## C16-G16 — Capri Voice + Chat + Gesture unified control surface (2026-11-27 WIB; WINDOWS QA PENDING)

**Active G16 branch:** `feature/c16-g16-capri-unified-voice-chat-gesture` (parent G15.1 recovery preserved). **One entrypoint:** `Start-Capri-Full.cmd` from root (incremental desktop build + existing `python main.py --voice --avatar --character capri`). A single Capri GUI now presents **VOICE & CHAT** links inside **Settings → CAPRI AVATAR → Gesture Control**: same Chat, same answer-only All Chat, same managed Python Mic toggle, and live read-only voice status. No duplicate ChatPanel/audio engine; Mic disabled in preview, until `voice.ready`, or during conflicting pending/busy actions. G15 consent-gated camera/OS gesture process, F12 release, Python local-only data boundary and all older UI features are unchanged. Gesture does **not** start automatically or from voice/AI.

**Implementation:** `CapriUnifiedSessionPolicy.cs`, SettingsForm/AvatarForm wiring, `Start-Capri-Full.cmd`, seven new .NET smoke checks, readme. **New G16 expected desktop smoke 653, actual result NOT YET VERIFIED**, Python curated 617 historical G15 count not rerun here; .NET build and real concurrent Mic/camera/gesture acceptance **PENDING owner Windows QA**. Known `cursor_move_failed` / `manual_pointer_takeover` are unresolved. Do **not** treat previous 640/646 results as new G16 PASS.

**Full QA and safe commands:** [C16 G16 unified Capri Voice+Chat+Gesture acceptance](C16_G16_CAPRI_UNIFIED_VOICE_CHAT_GESTURE_QA.md). Preserve `feature/c16-g15-1-capri-preview-identity-voice-launch-recovery`, S15 C6.13 checkpoints and user's untracked files. Never reset/clean to recover UI.

---

## C16-G15.1 — Cross-chat GitHub reconciliation (2026-11-27; DOCUMENTATION ONLY, WINDOWS QA PENDING)

**Continue on** `feature/c16-g15-1-capri-preview-identity-voice-launch-recovery`. The current branch inherits S15 C6.13 Capri Night City Chat/All Chat/voice and G15 Gesture Control. The detailed code-level preview identity and launch recovery is already implemented in G15.1; this handoff updates documentation **only** and is not a new Windows test or a new Mic fix. Follow **[C16 G15.1 cross-chat handoff](C16_G151_CROSS_CHAT_HANDOFF_20261127.md)** for the up-to-date safe checkout commands, baseline/checkpoint refs, source-of-truth warning about the legacy uploaded ZIP, and the *separate* visual/voice/Gesture acceptance gates.

**Still pending:** G15.1 on-device Python offline tests, desktop smoke (.NET build), visual Night City Chat/All Chat and Capri Gesture Settings, and real Python-managed Capri Mic/voice.ready. The prior **617/617 Python** and **640/640 desktop smoke** PASS apply to G15, not to G15.1. G14.4 `cursor_move_failed`/`manual_pointer_takeover` still require independent follow-up. Never reset to S15, erase owner's untracked files, or treat bare `dotnet run` as a Mic session.

---

## C16-G15.1 — Restore Capri Night City preview identity, Gesture Settings and correct Mic launch (2026-11-27; Windows QA PENDING)

**Active recovery branch:** `feature/c16-g15-1-capri-preview-identity-voice-launch-recovery`, based on owner-verified G15 `feature/c16-g15-capri-gesture-settings-controller`. The user reported missing **Gesture Control**, old-looking **Chat / All Chat**, and inactive Mic after launching the **bare desktop dotnet preview** instead of the Capri Python-managed voice entrypoint.

**Immutable checkpoints:** `checkpoint/s15-c613-capri-ui-voice-baseline-20261127` (S15 Capri Chat/Mic/voice baseline), `checkpoint/c16-g15-617py-640desktop-build-20261127` (owner-verified G15 offline QA/build baseline). Neither ref should be used as a blanket rollback: compare and selectively port changes while preserving current C16 features.

**Forensic branch finding:** the latest S15 Capri UI/mic-specific branch is `feature/s15-c6-13-dock-seat-overlay-precedence`; GitHub compare to G15: **530 commits ahead, 0 behind**, with `ChatPanel.cs`, `CapriHoverBar.cs` and VoiceEngine/voice-bridge files inherited (no loss or revert). Historical S15 C5.7 accepted bubble, C6.2 Night City Chat/answer-only All Chat, C6.5 mic/timer, C6.7.4 manual mic, C6.8–C6.13 voice confirmation and z-order are preserved.

**Root cause:** standalone `dotnet run --project apps/satou-desktop/Satou.Desktop.csproj` is explicitly a no-voice preview; `SATOU_VISUAL_EVENTS_STDIN` and `SATOU_MANAGED_CHARACTER` are missing, so voice Mic lacks `voice.ready`. Standalone `AvatarForm` also assigned Satou chat identity even when the selected/restored visual pack was `capri-desktop`, so ChatPanel chose Satou's legacy layout. Gesture Control is Capri-only in Settings; when default/Satou pack was active it was legitimately absent, and changing pack did not immediately rebuild the existing settings page list.

**G15.1 fix:** added explicit visual-only `--preview-capri` to the dotnet entrypoint; unmanaged Capri preview identity now follows Capri Desktop sprites for Night City Chat/answer-only All Chat, with managed voice character identity unchanged. Appearance pack switching updates ChatPanel theme/identity and asynchronously rebuilds Settings pages, exposing `CAPRI AVATAR → Gesture Control` without restart. Mic in preview explicitly tells user to launch the Python voice owner rather than attempting to record. **Full Capri (Mic/Chat/All Chat): `python main.py --voice --avatar --character capri`**. **Visual preview (no Mic/AI): `dotnet run --project apps/satou-desktop/Satou.Desktop.csproj -- --preview-capri`**.

**Previous verified G15 QA:** 24/24 focused Python, 5/5 center, 617/617 aggregate offline, 640/640 desktop smoke and .NET build success with old CS0649 warning. **G15.1 owner acceptance pending:** expect unchanged 617 Python mock tests, **646 desktop smoke checks** (+6 preview identity regressions), .NET build PASS, visual preview Night City Chat/All Chat + Gesture page, and managed voice Mic handshake and recording separately. These expected values are not new PASS claims.

**Recovery evidence and safe commands:** [C16 G15.1 complete branch comparison, root-cause and QA](C16_G151_CAPRI_UI_MIC_LAUNCH_RECOVERY.md), [S15 C6.13 Capri baseline](S15_C6_13_DOCK_SEAT_OVERLAY_PRECEDENCE.md), [S15 C6.2 Night City Chat/All Chat](S15_C6_2_NIGHTCITY_CHAT_ALLCHAT_SPLIT.md), [S15 C6.5 GUI Mic](S15_C6_5_INTERACTIVE_MIC_AND_TIMER.md), [G15 Gesture Settings](C16_G15_CAPRI_GESTURE_INTEGRATION_QA.md). Do **NOT** reset to S15 or discard C16 changes. Protect .env, model assets, local audio manifests and other untracked files. G14.4 native `cursor_move_failed` / `manual_pointer_takeover` remain separate pending issues.

---

## C16-G15 — Capri Gesture Control Settings + owned local process (2026-11-27; OWNER WINDOWS QA PENDING)

**Latest branch:** `feature/c16-g15-capri-gesture-settings-controller`, based on G14.4 `feature/c16-g14-4-subpixel-pointer-easy-scroll`. The user prioritized direct integration with Capri Settings so future changes to gesture speed, cursor smoothing, scroll and thumb deadzone can be made without repeated source edits.

**Implemented:** Capri-only `Gesture Control` page in the Night City Settings theme; locally persisted bounded speed/sensitivity/smoothing/scroll/thumbnail deadzone values; explicit left/right hold toggles default OFF and fist scroll ON; separate, Capri-owned Python gesture process using verified local `workspace/.venv-gesture/Scripts/python.exe`; manually typed `IZINKAN KONTROL GESTUR DESKTOP G15` consent every Start; status `STARTING / CAMERA ON / ACTIVE / OFF`, per-session Stop through private stdin with Python event + `finally` cleanup, F12/ESC/Q/takeover still active; no autostart, no Groq/LLM tool path, no frame/coordinate transfer or saved consent. Save has no device side effect. Switching away from Capri or closing avatar requests graceful stop.

**Owner G14.4 evidence:** the focused slow-pointer tests **14/14 PASS**; the G14.4 startup-center suite **4/5** failed one test expecting cursor to still be at screen center after intentional finger movement. That test is corrected to assert the FIRST center placement and one-time invocation. The aggregate runner therefore **did not pass 593/593** in that evidence. Two real G14.4 sessions reported `cursor_move_failed` (1747 frames, 965 moves) and `manual_pointer_takeover` (1321 frames, 474 moves, 2 scrolls). Both remain unresolved native issues; new Capri integration does not hide them.

**G15 QA status:** +24 pure mock/consent/profile tests; curated aggregate **617/617 target across 34 suites**; desktop smoke and WinForms build **not yet run on owner Windows**. The assistant has not opened user's camera or issued physical mouse input. Test before hardware use:
`python -m unittest discover -s tests -p "test_c16_g15_capri_gesture_settings.py" -v`,
`python -m satou.control.gesture_qa_bundle_g9 --offline`,
`dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj`,
`dotnet build apps/satou-desktop/Satou.Desktop.csproj`.

**References:** [Full G15 implementation and safety acceptance](C16_G15_CAPRI_GESTURE_INTEGRATION_QA.md), [previous G14.4 tuning and startup baseline](C16_G144_SUBPIXEL_SCROLL_CENTER_QA.md). Capri settings UI acceptance and graceful OS left/right release still need physical Windows verification. Preserve G14.4 parent, untracked files, local model assets and environment. Do not force push or destructively reset.

---

## C16-G6.3B.2.1 — Two mock fixture corrections after owner Windows audit (2026-11-26; QA PENDING)

**Evidence:** owner G6.3B.2 Windows gate 44 run / **43 passed, 1 failed** (`frame_gap` returned where test expected `tracking_lost`); fake camera bridge 32 run / **31 passed, 1 failed** (clipped right-edge fingertip expected 1 move but correctly produced 0); prior G6.3A **26/26 pass**. Total **100 passed / 2 failed**. Three separately consented live camera/Win32 sessions reported: **45 moves / 131 frames / move_limit**, **0 moves / 1 frame / manual_pointer_takeover**, **45 moves / 144 frames / move_limit**, **zero clicks**. This is partial real cursor evidence, not full-quality/safety acceptance. A stop on `manual_pointer_takeover` remains valid and should **not** be suppressed to hide it.

**Audit checkpoint:** `checkpoint/c16-gesture-g6-3b-2-two-mock-fail-audit-20261126` preserves the exact code that owner tested, including failing fixtures. **Fix branch:** `feature/c16-gesture-g6-3b-2-1-test-fixture-alignment`. Production gesture/camera/Win32 code is **unchanged**. First fixture now feeds regular continuous loss timestamps, testing real 1.2-second tracking-loss expiration without contradicting the separate 700ms frame-gap safety branch. Second fixture moves fingertip *inside* the mapped display range; a new 33rd camera bridge test explicitly expects zero movement for positions clipped at the right edge. Target **44 + 33 = 77 G6.3B.2.1 mocks**, plus G6.3A/G6.2/G6 regressions, **OWNER WINDOWS QA PENDING**. [G6.3B.2.1 QA guide](C16_GESTURE_G6_3B21_TEST_FIXTURE_QA.md).

**No new real hardware action** performed by assistant; camera and physical cursor trials should not be repeated before mocks pass. Existing F12/ESC/Q, held mouse-button/manual takeover, 12s/400-frame/45-move/12px-per-frame/±120px limits, no real click/drag, process-local GESTURE lease and S16 private-data/cloud guard unchanged. Capri UI, voice, avatar, memory and user untracked files preserved.

---

## C16-G6.3B.2 — Distinguish unreliable palm geometry from lost camera tracking (2026-11-26; owner QA PENDING)

**Owner-accepted G6.3B.1 evidence:** Windows mocks **89/89 passed** (37 gate, 26 bridge, 26 G6.3A). Two real, separately approved local camera+cursor sessions: A `move_limit; frames=91; cursor_moves=45; detected_hand_frames=59; open_hand_frames=59; clicks=0`; B `tracking_lost; frames=136; cursor_moves=44; detected_hand_frames=136; open_hand_frames=77; clicks=0`. The 4-frame startup closure is solved and **89 actual bounded cursor move commands** were reported, but smooth tracking, global exclusivity and manual physical F12/takeover remain unproven. Recovery checkpoint: `checkpoint/c16-gesture-g6-3b-1-partial-live-motion-qa-20261126` (partial acceptance, **not** production gesture-control acceptance).

**New branch** `feature/c16-gesture-g6-3b-2-tracking-state-audit`: root-cause code review found runner had mapped all `paused/blocked` GesturePreview states into `tracking_lost`, including `paused: hand_too_small` when MediaPipe still sees 21 landmarks. Distinguishes `hand_unreliable` as a **zero-movement, zero-click pause** separate from truly absent/ambiguous/invalid tracking; old anchor cleared and first qualified open-hand frame only rearms. **True missing tracking still fails closed after original 1.2s bound**, startup 3.5s unchanged. Aggregate-only diagnostics add `unreliable_hand_frames`, `no_hand_frames`; no images/pixel positions/cloud. **44 pure gate + 32 fake camera integration tests = 76 new-branch tests, owner Windows QA PENDING**. Original G6.3B.1 field logs lack per-frame reasons, so this is the likely cause, not retrospective proof. Full [G6.3B.2 QA](C16_GESTURE_G6_3B2_TRACKING_STATE_AUDIT.md).

**Unchanged:** 12s/400 camera frames/45 move commands, per-frame 12px, ±120px starting-cursor reach, F12, physical held-button safety, manual takeover, explicit consent, no physical clicks, no cloud/private-camera output, process-local GESTURE-only lease; not wired to Capri UI/voice/PC Control. Existing user untracked files/models/venv untouched.

---

## C16-G6.3B.1 — Owner Windows live motion **partial acceptance** (2026-11-26)

Owner Windows on G6.3B.1: **37/37 pure movement tests**, **26/26 camera-cursor bridge tests**, **26/26 G6.3A regression tests** = **89/89 passed**, no failures. Two separately authorized real local webcam sessions:

- Trial A: `stopped: move_limit; frames=91; cursor_moves=45; detected_hand_frames=59; open_hand_frames=59; clicks=0; cloud=OFF.`
- Trial B: `stopped: tracking_lost; frames=136; cursor_moves=44; detected_hand_frames=136; open_hand_frames=77; clicks=0; cloud=OFF.`

**Interpretation:** G6.3B.1 fixed the earlier near-instant four-frame shutdown. Real MediaPipe camera input reached the native Windows movement backend and delivered 45 and 44 bounded cursor move commands, with 0 physical clicks reported. Native visual smoothness, mouse-pointer tracking quality, manual F12/takeover and global cross-process exclusivity were **not independently confirmed by owner**; do not mark those accepted. Trial B's `tracking_lost` after **136/136 recognized single-hand landmark frames** reveals a likely **classification defect** rather than literal missing hands: the runner maps `preview.kind in ("paused","blocked")` to `PixelPreview("paused", "tracking_lost")` even when G6 reports `paused: hand_too_small` for a detected but geometrically unreliable hand. This can trigger a false 1.2-second tracking-loss timeout. Exact per-frame causes were not logged, so this is code-supported diagnosis, not proof of what the model saw in that trial. **No replay or private camera imagery required**.

**Checkpoint:** `checkpoint/c16-gesture-g6-3b-1-partial-live-motion-qa-20261126` preserves this partially successful, still safety-limited state; separate from the earlier failed-startup checkpoint and G6.3A fully accepted move smoke. Next G6.3B.2 distinguishes true missing/ambiguous/invalid hands from valid-but-unreliable hand geometry. During any uncertain posture, movement remains frozen, F12/button/takeover remain enforced, and 12s/400-frame/45-move/120px caps stay. Real physical click remains **DISABLED**. No production Capri integration or cloud path.

---

## C16-G6.3B.1 — Startup tracking fix after 4-frame webcam shutdown (2026-11-26; Windows QA pending)

**Owner evidence:** Original G6.3B 29/29 gate + 19/19 camera bridge + 26/26 G6.3A regression mock tests **all passed**, but two real webcam trials exited immediately: `stopped: tracking_lost; frames=4; cursor_moves=0; clicks=0`. The webcam/model opened; four missing-hand frames at startup, not a real device failure, triggered the overly strict cutoff. This is **NOT** live finger-controlled cursor acceptance. The exact failing, audit-documented version is preserved in `checkpoint/c16-gesture-g6-3b-early-tracking-audit-20261126`.

**Fix branch:** `feature/c16-gesture-g6-3b-1-tracking-reacquisition`. Replaced four-frame cutoff with **3.5-second initial hand-acquisition grace** and **1.2-second post-acquisition tracking-recovery grace**, measured using monotonic timestamps; no OS movement while waiting/reacquiring, fresh open-hand anchor before movement resumes. Frame cap updated to 400 (unchanged 12s / max 45 moves / max 12px per frame / max ±120px from start). F12, physical mouse-button, manual takeover, camera failure, GESTURE lease, distinct user consent and zero-click rules remain. Added local preview state and constant-only aggregate `detected_hand_frames` / `open_hand_frames` counters for diagnosis. **37 gate + 26 bridge mocked tests = 63 total G6.3B tests; new tests NOT yet executed on owner Windows.** No further real webcam/OS cursor session has been run. [Detailed G6.3B.1 QA](C16_GESTURE_G6_3B1_TRACKING_REACQUISITION.md).

**Preservation:** Capri Chat/All Chat, voice F9/F8/F7, avatar/dock, Supertonic, memory, G5.2 Agent Desktop and S16 synthetic-only Groq policy unchanged. The GESTURE lease is still process-local; independent PC control processes must be stopped manually before an optional live test. Untracked owner backups/models/venv untouched.

---

## C16-G6.3B — Owner Windows early-tracking shutdown audit (2026-11-26)

Owner executed G6.3B **29/29 pure gate tests**, **19/19 fake MediaPipe camera/Win32 tests**, G6.3A **26/26 regressions**, all **74/74 passed**. Environment probe printed `dependencies_ready=true; model_present=true` (Python 3.12 64-bit). Two separate, explicitly approved **real camera + cursor** sessions initialized MediaPipe CPU/XNNPACK and then immediately ended:

```text
[C16-G6.3B] stopped: tracking_lost; frames=4; cursor_moves=0; clicks=0; cloud=OFF.
```

Owner observed webcam appearing and closing in under a second. **This is NOT live finger-controlled cursor acceptance.** The exact safety trigger is the G6.3B gate's `MAX_LOST_FRAMES=4`, counted for **all** missing hand detections, including the very first four camera frames before any hand has ever been acquired. At camera startup, this four-frame rule is too aggressive even when media capture and model initialization work. The G6.1 independent camera preview had previously processed 400 frames with one pinch preview, so a model-installation failure is not supported by the evidence. LiteRT warnings are not deterministically fatal; exact hand detection data was not collected and should not be assumed.

**Next fix:** distinguish initial hand acquisition grace from post-acquisition tracking loss, use monotonic-duration thresholds instead of four frames, keep cursor motion frozen while waiting/reacquiring, reset movement anchor on reentry, retain F12/physical-button/manual-takeover checks, hard 12-second session and bounded OS movement. Diagnostic snapshot checkpoint: `checkpoint/c16-gesture-g6-3b-early-tracking-audit-20261126` (failure **preservation**, not accepted live QA). New experimental branch `feature/c16-gesture-g6-3b-1-tracking-reacquisition` gets fix + tests. **No automatic retries or real re-tests by assistant.**

---

## C16-G6.3B — Hand-to-Windows cursor movement (strict opt-in; 2026-11-26; QA PENDING)

**Accepted parent:** `checkpoint/c16-gesture-g6-3a-live-move-qa-20261126`. Owner G6.3A Windows: **26/26** tests, G6.2 **27/27**, G6 **26/26**, and an explicitly approved real cursor-only smoke ended `completed: short_pattern_observed; moves=4; clicks=0; camera=OFF; cloud=OFF`. This is real native cursor delivery, not webcam-based pointer movement. F12/manual takeover acceptance remains simulated only.

**New branch:** `feature/c16-gesture-g6-3b-finger-move-gated`. Implemented pure bounded movement policy `gesture_finger_move_gate_g6_3b.py` and optional local webcam-to-Win32 runner `gesture_finger_cursor_g6_3b.py` with **48 offline mocked tests** (29 pure gate + 19 fake webcam/Win32 bridge); **OWNER WINDOWS QA PENDING**. Never opens a camera/moves a cursor unless manually launched with `--finger-move` and separate exact typed `IZINKAN KAMERA DAN KURSOR G6.3B`. Requires active local GESTURE-only lease, open hand, and initial no-jump anchor. Max **12s / 160 frames / 45 cursor moves**, **12px per frame**, **120px from start**. F12, ESC/Q, manual mouse takeover, pressed mouse button, lost hand, lease revocation and failures all stop; no click, drag, scroll, typing, cloud or file/frame persistence. 21-point MediaPipe is processed only locally. [Detailed G6.3B guide](C16_GESTURE_G6_3B_FINGER_CURSOR.md).

**Safety limitation:** current GESTURE lease is process-local, not a cross-process mutex with Agent Desktop. Therefore stop any other desktop control engine before the OPTIONAL physical trial. A frame-loop F12 poll is best effort, not a hard-real-time emergency stop. G6.4 (physical click) / G7 runtime integration not implemented. All existing Capri chat/voice/avatar/memory and S16 Groq synthetic-only privacy unchanged. Preserve previous checkpoints and owner's local untracked files.

---

## C16-G6.3A — Owner Windows cursor MOVE-ONLY acceptance (2026-11-26)

**Owner native Windows evidence:** G6.3A **26/26** mock tests, G6.2 **27/27** regression tests, and G6 core **26/26** tests passed, total **79/79 tests**. After explicit typed `IZINKAN GERAK KURSOR G6.3A`, owner executed `python -m satou.control.gesture_cursor_smoke_g6_3a --move-smoke`, returning:

```text
[C16-G6.3A] completed: short_pattern_observed; moves=4; clicks=0; camera=OFF; cloud=OFF.
```

**Acceptance:** Fixed bounded Win32 `SetCursorPos` movement smoke was completed on owner's Windows machine after specific consent, **four move commands delivered**, no click/camera/cloud use reported. The CLI result is evidence of successful calls/checks; an independent visual claim about each cursor location or F12/manual-takeover behavior was **not supplied**. F12/takeover are covered by mocks but not yet real-world manually exercised. This does not demonstrate live finger-driven cursor movement, physical clicking, full-screen accessibility, OS-global PC/Gesture mutual exclusion or integration with Capri Chat/Voice.

**Recovery checkpoint:** `checkpoint/c16-gesture-g6-3a-live-move-qa-20261126`. Earlier G6.2/G6.1/G6/G5.2 checkpoints retained. Next isolated G6.3B must connect MediaPipe and the G6/G6.2 classifiers to an *explicitly approved* local **movement-only** cursor adapter with startup arming, bounded movement and emergency stop. Real PC/Gesture cross-process arbiter still pending.

---

## C16-G6.3A — Fixed-pattern Windows cursor movement smoke (2026-11-26; owner Windows QA pending)

**G6.2 accepted parent:** owner log G6.2 mapper **27/27**, G6 core regression **26/26**, six-frame synthetic demo 2 pointers / 2 holds / 1 inert pinch candidate / 1 paused and **zero physical mouse operations**. Accepted checkpoint `checkpoint/c16-gesture-g6-2-pointer-mock-qa-20261126`; earlier G6.1 real camera read-only preview accepted separately.

**New branch** `feature/c16-gesture-g6-3a-pointer-movement-smoke` adds optional `satou/control/gesture_cursor_smoke_g6_3a.py`. Its single `--move-smoke` route requires exact typed approval `IZINKAN GERAK KURSOR G6.3A`, and attempts at most FOUR small fixed Windows cursor movements of max 24px horizontal/12px vertical displacement. Uses lazy Win32 `GetSystemMetrics`, `GetCursorPos`, `SetCursorPos`, `GetAsyncKeyState(F12)` for bounded manual takeover + emergency stop; maintains process-local exclusive GESTURE lease, no PC-mode use. **Never clicks, types, drags, opens webcam, accesses clipboard or cloud**. No background activation or Capri UI wiring. A process-local control lease does not arbitrate independent PC Control applications; owner must close those before a live smoke.

**26 new offline mocked tests** added; owner Windows G6.3A test and optional real movement **NOT YET RUN**. Do not report any physical pointer success. Next stage G6.3B would separately connect webcam tracking to bounded movement only after acceptance. [Owner QA and safety guide](C16_GESTURE_G6_3A_CURSOR_SMOKE.md). S16 synthetic-only, chat/voice/avatar and all owner untracked files untouched.

---
## C16-G6.2 — Owner Windows offline pointer mapping accepted (2026-11-26)

Owner Windows log confirmed **27/27 G6.2 mapper tests passed**, **26/26 G6 core regression tests passed**, and deterministic six-frame demo returned **pointer_previews=2; hold_previews=2; pinch_candidates=1; paused=1**. The demo reported webcam OFF, OS mouse moves 0, physical clicks 0, cloud OFF. No real camera was run for G6.2, and NO native cursor control was tested at this stage.

**Accepted rollback:** `checkpoint/c16-gesture-g6-2-pointer-mock-qa-20261126`. Earlier `checkpoint/c16-gesture-g6-1-live-camera-qa-20261126` and G6/G5.2 recoveries remain unchanged. Next isolated G6.3A is a separate consented *fixed-path minimal Windows cursor movement smoke*, **not yet a hand-to-OS-mouse bridge**: keep clicks OFF, no camera use, explicit F12 emergency stop, bounded movement, and manual mouse takeover cancellation. Unified cross-process PC/Gesture ownership still pending.

---
## C16 Gesture G6.2 — Offline screen-space pointer preview (2026-11-26; owner QA PENDING)

**G6.1 owner live camera accepted:** Python 3.12.4 in isolated venv; MediaPipe 1.2.3 and model probe successful; owner ran real local camera session after exact typed consent and got stopped: session_limit; frames=400; click_previews=1, no physical mouse action. Camera tests 29 PASS/1 symlink SKIP, G6 26 PASS, environment helper 17 PASS/1 symlink SKIP. Recovery: checkpoint/c16-gesture-g6-1-live-camera-qa-20261126. ESC and visible indicator were not separately owner-verified.

**New G6.2 branch:** feature/c16-gesture-g6-2-screen-pointer-preview adds pure gesture_pointer_mapping_g6_2.py to map 21-landmark G6 normalized previews into safe, bounded screen-space coordinates (including negative monitor origin). Handles fixed margins, X/Y invert, clipping, lost tracking and PC/GESTURE lease exclusivity; click_preview is inert pinch_candidate **not an OS click**. Added six-frame synthetic demo and 27 offline mocked tests, **owner Windows execution pending**. No hardware access, mouse movement, camera capture, MediaPipe import or cloud in the G6.2 modules. See docs/C16_GESTURE_G6_2_POINTER_PREVIEW.md.

**Next gate:** after G6.2 mock QA, design separate explicit opt-in, emergency-stop protected **movement-only** G6.3 physical cursor adapter, then consider live clicking after stricter acceptance. DO NOT wire pinch_candidate directly to OS input. Existing Capri UI, Chat, Mic, avatar and S16 synthetic-only cloud guard unchanged.

---
## C16-G6.1 owner Windows LIVE CAMERA acceptance (2026-11-26)

**Tests:** camera mock 30 run: 29 passed/1 skipped (Windows symlinks); G6 core 26/26; environment helper 18 run: 17 passed/1 skipped (Windows symlinks). Isolated Python 3.12.4 MediaPipe 1.2.3 and model preflight: dependencies_ready=true; model_present=true.

**Owner live trial:** First typed approval contained a leading space, correctly rejected before opening the webcam. Exact second approval opened the webcam; MediaPipe initialized XNNPACK CPU inference. Final output: stopped: session_limit; frames=400; click_previews=1. The 400-frame cap was reached, not a camera/inference failure. Physical clicks=0, mouse=OFF, cloud=OFF. Nonfatal LiteRT/XNNPACK warnings appeared. ESC and visible indicator were not individually confirmed by the owner. This proves a **live local camera/gesture preview**, not OS pointer/click control nor global cross-process PC/Gesture arbitration.

**Packaging caution:** Pip installed both opencv-python 4.14.0.94 and opencv-contrib-python 5.1.0.95 into the **isolated** gesture venv. OpenCV advises against multiple packages providing the cv2 namespace. MediaPipe depends on the contrib variant; future instructions should install only mediapipe==1.2.3 and let it install opencv-contrib-python. The working environment does not require an immediate destructive change. If optional cleaning is desired, first inspect the isolated environment, uninstall both OpenCV variants **only there**, reinstall opencv-contrib-python, run pip check and the offline --verify helper. Do not touch the primary Satou Python. Source: https://github.com/opencv/opencv-python

**Accepted recovery:** checkpoint/c16-gesture-g6-1-live-camera-qa-20261126. Earlier G6.1 mock and G6 offline checkpoints are preserved. All Capri Chat, voice, avatar, tools and S16 cloud privacy unchanged. Next G6.2 should start with pure screen-space pointer preview before any OS mouse action.

---
## C16-G6.1 — Owner Windows mock acceptance; Python venv setup repaired (2026-11-26)

**Evidence:** owner executed G6.1 camera mocked unit tests: **30 run, 29 passed, 1 symlink-unavailable skipped**, 0 failures. G6 gesture offline regression **26/26 passed**, and nine-frame demo emitted 2 pinch click *previews* with **0 physical clicks**. The user attempted `py -3.11 -m venv workspace/.venv-gesture` and got `No suitable Python runtime found`; therefore no gesture venv existed and later `workspace/.venv-gesture/Scripts/python.exe` install/run commands failed at shell launch. Model download command completed without a visible error, but model size/contents remain unverified. **Real webcam tracking has not run**.

**Checkpoint of exactly user-tested G6.1 code:** `checkpoint/c16-gesture-g6-1-mock-qa-20261126` (commit `797edfc`). This is **mock QA only**, not webcam/physical pointer acceptance. After that accepted snapshot, G6.1 branch was updated with `scripts/gesture_env_g6_1.py`: explicit offline `--probe`, opt-in isolated `--create-venv` (no pip), `--verify` (bounded import+model size check without camera). Added **18 offline helper tests** `test_c16_gesture_g6_1_env.py`, which are **PENDING Windows QA**. Package instructions now prefer an **already-installed 64-bit Python 3.9–3.14** rather than assuming Python 3.11, and MediaPipe **1.2.3** (Nov 11 2026 release) rather than previously restricted 0.10.x. Official [MediaPipe Python setup](https://developers.google.com/edge/mediapipe/solutions/setup_python) and [PyPI 1.2.3 wheels](https://pypi.org/project/mediapipe/1.2.3/) confirm support (compatible actual local interpreter still unobserved).

**No auto webcam, model download, pip install, mouse/keyboard input, cloud communication or production Capri UI/voice routing has been enabled.** The setup helper is safely inspectable, and all install/network steps are manual. [Updated G6.1 QA and Windows setup](C16_GESTURE_G6_1_CAMERA_PREVIEW.md). Preserve existing local user backups/untracked files; do not remove a partial venv without review.

---

## C16-G6.1 — Optional local MediaPipe webcam preview (2026-11-26; Windows QA pending)

**Base:** G6 offline owner Windows **26/26 passing tests**, demo nine synthetic frames / two preview clicks / **zero physical clicks**. G1 current log contains 11 `ok` test lines and `Ran 11 tests` but not the final summary line; historical accepted G1 checkpoint remains preserved. Accepted G6 checkpoint: `checkpoint/c16-gesture-g6-offline-qa-20261126`.

**New branch:** `feature/c16-gesture-g6-1-local-camera-preview`. Added optional `satou/control/gesture_camera_g6_1.py`, requiring `--camera-preview` and exact typed `AKTIFKAN KAMERA G6.1`. It lazily loads MediaPipe Hand Landmarker `VIDEO` and OpenCV only after approval and fixed local model validation (`workspace/models/hand_landmarker.task`). Uses one fixed camera index, 45-second/400-frame bounds, an on-screen CAMERA ACTIVE indicator, ESC/Q/window close stop, GESTURE-only lease, and `finally` cleanup. Routes the 21 normalized MediaPipe points to existing **preview-only** G6 intent logic; **no OS cursor movement, actual click, file recording, cloud transmission or automatic startup**. Camera dependency/model are not installed or downloaded by this branch. A process-local lease cannot guarantee exclusivity with unrelated already-running PC Control processes: keep those stopped during camera QA; unified manager pending.

Added **30 offline mocked unit tests** at `tests/test_c16_gesture_g6_1_camera_preview.py`. **Owner Windows G6.1 mock QA and optional camera preview remain PENDING**. The real camera has **not** been accessed by the assistant. Full details and isolated Windows venv/model installation are in [G6.1 camera guide](C16_GESTURE_G6_1_CAMERA_PREVIEW.md).

**Unchanged:** Capri avatar/dock, Chat/All Chat, F9/F8/F7 voice, Supertonic, memory, S16 synthetic-only Groq cloud privacy, Agent Desktop G5.2 accepted mock checkpoint, all local untracked files.

---

## C16-G6 — Offline Gesture Core owner Windows acceptance (2026-11-26)

Owner ran `python -m unittest discover -s tests -p "test_c16_gesture_g6_offline_intents.py" -v`: **26/26 tests passed** (0 failures). Synthetic demo returned exactly `frames=9; click_previews=2; move_previews=3; hold_previews=3; paused=1` and `Physical clicks=0; camera=OFF; PC Control=OFF; cloud=OFF`. The provided G1 control regression lists **11 individual `ok` tests**, followed by `Ran 11 tests`; the captured excerpt ends before the final summary `OK`, so the final G1 completion line is not confirmed in this specific log. Earlier accepted G1 baseline exists separately.

**Acceptance:** G6 synthetic-only gesture intent core and nine-frame demo **accepted**. This milestone does not demonstrate camera tracking, MediaPipe inference, pointer movement or real clicks. The recovery branch is `checkpoint/c16-gesture-g6-offline-qa-20261126`. Prior accepted G5.2 mock checkpoint and earlier G5.1/G4/G3/G2/G1 recoveries unchanged. No new device permissions, services, cloud transmission or production Capri runtime route was enabled.

**Next (separate G6.1 branch):** an explicit opt-in, bounded **local webcam preview** with MediaPipe Hand Landmarker (VIDEO mode) and OpenCV, in isolated dependencies; absolutely no OS pointer/click output. Model supplied locally, never downloaded automatically; ensure ESC stop, capture release, camera indicator, and PC/Gesture exclusivity. See [G6 design](C16_GESTURE_G6_OFFLINE_INTENTS.md).

---

## C16 Gesture G6 — Offline-only hand intent core (2026-11-26; Windows QA pending)

**Parent accepted G5.2 checkpoint:** `checkpoint/c16-pc-g5-2-postwrite-mock-qa-20261126` (owner 104/104 tests passed, **no new live automatic Notepad write/postcheck acceptance**). Earlier G5 real write was visually successful; G5.1 actual readback confirmed exact synthetic text and title change.

**New branch:** `feature/c16-gesture-g6-offline-intent-core`. Added `satou/control/gesture_intent_g6.py`, a pure Python GESTURE-only `ExclusiveControl`-gated preview classifier accepting 21 normalized hand landmarks and monotonic timestamps. It provides normalized local movement preview and single debounced pinch click *preview* only; lost/multiple hands, invalid points, time gaps and mode switches pause/reset. It never opens webcam, imports MediaPipe/OpenCV, clicks/moves OS pointer, reads files or sends any network request. Added `satou/control/gesture_demo_g6.py --synthetic-demo` (9 fictional frames) and **26 offline mock tests** in `tests/test_c16_gesture_g6_offline_intents.py`. **Owner Windows G6 QA pending**, not integrated into Capri UI/Voice. [Complete G6 plan](C16_GESTURE_G6_OFFLINE_INTENTS.md).

**Next:** G6.1 separate, explicitly approved, local read-only webcam + MediaPipe Hand Landmarker preview with ESC and physical camera release. G6.2 real input only after independent acceptance. OFF/PC/GESTURE exclusivity, S16 synthetic-only cloud, original UI/avatar/mic functionality and owner untracked files remain protected.

---

## C16-PC-G5.2 — owner Windows mock regression accepted (2026-11-26)

Owner ran the exact updated G5.2 suites on Windows: **31/31 G5**, **27/27 G5.1**, **30/30 G4**, and **16/16 G3**; **104/104 tests passed**, zero failures. This log contains **no new live Notepad action**: the G5.2 postwrite title fix has **synthetic/mock QA acceptance only**. The earlier actual one-shot write and G5.1 readback are documented separately. In particular, do **not** claim that G5.2 automatic postwrite verification has been proven end-to-end on the owner's live desktop.

**Acceptance decision:** code/test checkpoint only; G5.2 preserved as `checkpoint/c16-pc-g5-2-postwrite-mock-qa-20261126`. Strict prewrite Notepad-empty gate remains unchanged, postwrite verifies the original window id and a new snapshot id, and no retry or production Capri tool integration has been enabled. G5 and G5.1 accepted checkpoints remain intact. Future project work may proceed to isolated gesture proof-of-concept without repeating Notepad actions.

---

## C16-PC-G5.2 — Postwrite title compatibility fix (2026-11-26; owner Windows QA pending)

**Basis:** G5.1 owner Windows **24/24 tests**, G5 **29/29 tests** passed; consented existing-Notepad readback returned **`observed: exact_synthetic_text; title_changed=yes`**. This confirms that the G5 synthetic text was readable after the write and Notepad changed its title. Last verified recovery: `checkpoint/c16-pc-g5-1-readback-qa-20261126`. The first G5 one-shot write succeeded visually but its old automatic postcheck is still recorded as **unverified**; do not retroactively mark that run as success.

**New G5.2 code:** `notepad_once_g5.py` keeps the strict `Untitled - Notepad` + empty editor **prewrite** check, but the **postwrite-only** readback uses G5.1's verifier with the **same original window ID** and a required fresh snapshot. Changed title allowed only for readback, never used to grant write access. Synthetic text moved to shared `notepad_fixture_c16.py` to avoid import cycles. Added two G5 and three G5.1 regression tests: **31 G5 + 27 G5.1 = 58 mock tests** awaiting owner Windows execution; G4 30 and G3 16 remain carry-forward accepted historical results, not yet rerun on this branch.

**Preservation:** No new actual PC writing or change to Capri Chat/All Chat, voice F9/F8, bubble, avatar, Supertonic, memory, Gesture engine, provider routing or S16 synthetic-only guard. No automatic retry if a postwrite check fails. The G5.2 branch is experimental; do not checkpoint full live acceptance before new QA. [G5.2 plan](C16_PC_G5_2_POSTWRITE_TITLE_FIX.md).

---

## C16-PC-G5.1 — Readback confirmed on owner Windows (2026-11-26)

Owner ran **24/24 G5.1 read-only mock tests** and **29/29 G5 regression tests**, all passing. With the G5-written Notepad still open, the one-time command `python -m satou.control.notepad_g5_readback --verify-existing` required and received `VERIFIKASI CAPRI G5`, then returned:

```text
[C16-PC-G5.1] observed: exact_synthetic_text; title_changed=yes.
[C16-PC-G5.1] Tidak ada aksi tulis. Observasi bukan izin menulis.
```

**Interpretation:** Agent Desktop can read back the exact synthetic text from the already-edited Notepad, and its window title **changed** relative to the strict pre-write `Untitled - Notepad` allowlist. This strongly explains why the original G5 post-write check returned `post_write_check_failed`: it mistakenly reused a **pre-write title constraint after editing**. The G5.1 checker did not mutate the UI. The readback is concrete local UIA evidence (with Agent Desktop's documented snapshot fallback caveat), not a disk-save guarantee or permission for arbitrary tool control.

**Acceptance and scope:** **G5.1 READ-ONLY verification accepted**. G5 original one-shot input was visually confirmed by the user; G5 original automatic postwrite verification itself has NOT retroactively passed. Safe recovery branch: `checkpoint/c16-pc-g5-1-readback-qa-20261126`. Next fix must relax the title condition *only* in postwrite verification, require the **same original window id**, a fresh snapshot id, matching app/editor identity, exact synthetic readback, and no retries. Maintain G5's strict `Untitled - Notepad` **prewrite approval** unchanged.

---

## C16-PC-G5.1 — Read-only diagnostic of successful first PC write (2026-11-26; owner QA pending)

**Source branch:** `feature/c16-pc-g5-1-readback-audit`; accepted partial recovery branch `checkpoint/c16-pc-g5-manual-write-20261126`. Owner G5 Windows tests **29/29**, G4 **30/30**, G3 **16/16** passed. With one Notepad and specific manual approval `TULIS CAPRI G5`, first SetValue call occurred and **the user visually confirmed `Capri G5 - tes kontrol Notepad lokal.` inside Notepad**. However original G5 CLI reported `unverified: post_write_check_failed`; automatic readback remains unresolved. Do **not** report G5 fully verified or rerun the write.

**New optional G5.1 code:** `satou/control/notepad_g5_readback.py` provides a one-shot **READ-ONLY** `--verify-existing` mode with exact `VERIFIKASI CAPRI G5` consent, one fixed Notepad target, PC-only lease, validated snapshot/element identity, exact synthetic value comparison, and a sanitized `title_changed` boolean to test whether the Notepad tab/window label changed after write. It never calls `set-value`, keyboard, clipboard, camera, cloud or GUI startup. `tests/test_c16_pc_g5_1_notepad_readback.py` adds **24 mocked tests**, owner Windows QA pending. [G5.1 guide](C16_PC_G5_1_READBACK_AUDIT.md).

**Recovery:** preserve `checkpoint/c16-pc-g5-manual-write-20261126`, earlier G4/G3 checkpoints and owner's untracked data. Do not conflate owner visual confirmation with independent UIA verification. No production runtime, avatar, voice or private cloud data changes.

---

## C16-PC-G5 — First Windows mutation confirmed by owner (2026-11-26)

**Actual owner log:** G5 mock suite **29/29 passed**, G4 regression **30/30 passed**, G3 regression **16/16 passed**. Local read-only `--dry-run`, with exact `SETUJU BACA`, returned `dry_run: candidate_only; action_attempted=no`. After explicit `TULIS CAPRI G5` to `--write-once`, CLI returned **`unverified: post_write_check_failed; action_attempted=yes`**. The user independently observed the exact synthetic text **`Capri G5 - tes kontrol Notepad lokal.`** visibly inside Notepad.

**Conclusion:** a real Agent Desktop `SetValue` → Notepad content mutation is **manually confirmed**; the internal automatic post-write check was **not validated** and must not be reported as green. Potential causes include changed Notepad window title/tab label or a failed accessibility read; the raw reason was intentionally hidden, therefore **specific cause is not yet established**. Previous G5 readback reused the pre-write strict title allowlist and grouped any error under `post_write_check_failed`.

**Preservation:** No second `--write-once` is needed on the existing document; never retry automatically when an action may have been delivered. G5 checkpoint **`checkpoint/c16-pc-g5-manual-write-20261126`** preserves exactly this partial acceptance. No model tool routing, camera, microphone or GUI updates were enabled. Next: separate **G5.1 local read-only verification** of the existing Notepad content, using explicit consent and zero mutations; then consider post-write title handling separately only if evidence warrants it.

---

## C16-PC-G5 — One-shot synthetic Notepad UIA write experiment (2026-11-26; Windows QA pending)

**Branch:** `feature/c16-pc-g5-notepad-one-shot-write`, based on accepted read-only recovery `checkpoint/c16-pc-g4-readonly-qa-20261126`. G4 owner Windows **30/30** tests and G3 regression **16/16** passed; exact manual G4 read-only review returned `review_only_candidate; eligible=true; windows=1; candidates=1`. This is *not* proof that writing works; G4 remains READ-ONLY accepted. All earlier G1/G2/G3 checkpoints preserved.

**G5 implementation:** Optional `satou/control/notepad_once_g5.py` adds **`--dry-run`** (separate `SETUJU BACA`, no mutation) and explicit **`--write-once`** (prints fixed `Capri G5 - tes kontrol Notepad lokal.`, requires exact `TULIS CAPRI G5`). Strict one-window English Notepad target, verified PC-only lease, unique named editable textfield, empty `get --property value` read, one `set-value REF --stdin` attempt, fresh post-snapshot and exact-value verification. No retry when delivery is uncertain, and `unverified` is never reclassified as success. **30 offline mock tests** added in `tests/test_c16_pc_g5_notepad_once.py`. The G5 branch is **not connected to Capri UI/Voice/memory, cloud, Gesture or application startup**. Input does not occur without an explicit manual CLI invocation.

**Pending:** Owner Windows G5 **29 mocks**, G4 **30** and G3 **16** regressions, a manual read-only `--dry-run`, and optionally the explicit **single real synthetic Notepad write** with on-screen observation. The source has been committed but NOT verified on owner's Windows. Any action may have occurred even after CLI timeout; never retry automatically. No accepted G5 checkpoint yet. Follow [G5 scoped QA plan](C16_PC_G5_NOTEPAD_ONE_SHOT.md). Keep local untracked files and S16 synthetic-only privacy intact.

---

## C16-PC-G4 — Owner Windows read-only eligibility QA accepted (2026-11-26)

Owner Windows **30/30** G4 `unittest` checks passed and **16/16** G3 regression checks passed after commit `23d6831`. The user then opened one Notepad and explicitly entered `SETUJU` for the read-only inspection, which returned:

```text
[C16-PC-G4] review_only_candidate; eligible=true; windows=1; candidates=1.
[C16-PC-G4] eligibility bukan izin menulis. Tidak ada aksi PC yang dieksekusi.
```

**Decision:** G4 is accepted **only as a manually consented, read-only candidate eligibility check**. The output proves the code found a single candidate and obtained an explicit empty string through the implemented value review path. It does **not** independently prove that a *live* editor read was used (Agent Desktop `get` may fall back to saved snapshot data), that the editor remains empty later, that `SetValue` works, or that a PC mutation is safe. No actual PC mutation, automated tool invocation from Capri, screenshot, cloud API, or gesture input was performed. No new G4 code changes were needed after the owner's latest log.

**Recovery checkpoint:** `checkpoint/c16-pc-g4-readonly-qa-20261126` created from the final documentation commit, preserving G1/G2/G3 checkpoint refs. Keep owner untracked local backups and scratch data untouched.

**Next gated decision:** A *separate G5 feature branch* should test a single deterministic, synthetic, manually approved Notepad action with fresh target identity and value checks, a clear cancel and post-action verification path. Do not rely on the G4 result as a reusable permission ticket. If the bounded G5 spike cannot show safe editing, change the action strategy or back-end instead of weakening guards / endlessly adding compatibility patches.

---

## C16-PC-G4 — Notepad UIA value-read compatibility audit (2026-11-26; Windows rerun pending)

**Owner evidence:** Following the strict app/window-id fix, Windows G4 **22/22 tests passed**, G3 regression **16/16 passed**. One-time consented Notepad read-only review returned **`editor_value_unavailable; eligible=false; windows=1; candidates=1`**. It identified one candidate editor, **but did not prove empty content**. No PC mutation occurred.

**G4 second fix committed:** The inspector now uses the documented Agent Desktop 1.3.1 `get <ref> --property value` command, bound to the exact validated Notepad snapshot ref. It requires returned `data.ref` and `data.property` match and `data.value` be an explicit empty string, while any unknown/nonempty value, bad response or revoked PC lease rejects. `get` may fall back to saved UIA snapshot data, so **even positive eligibility is review-only, never authorization for an action**. Eight additional mocked tests bring the suite to **30 pending owner Windows QA**. No `set-value`, click, keyboard, webcam, cloud model or runtime integration is present.

**Status:** G4 **NOT accepted yet**. Last accepted checkpoint remains `checkpoint/c16-pc-g3-capability-qa-20261126`. Preserve all prior Capri Chat/Mic/avatar/memory behavior, S16 synthetic-only privacy, and the owner's untracked files. No new G4 checkpoint until owner confirms the refreshed tests and safe read-only observation. See [G4 write-target review](C16_PC_G4_NOTEPAD_WRITE_REVIEW.md).

---

## C16-PC-G4 — Agent Desktop app identity compatibility audit (2026-11-26; rerun pending)

Owner Windows evidence: **19/19 initial G4 mock tests passed**, G3 **16/16 regression passed**, but manually authorized read-only Notepad review returned `app_identity_mismatch; eligible=false`. This is an intended fail-closed rejection, **NOT** success of real editor eligibility. Initial code demanded exact `snapshot.data.app == "notepad.exe"`, although Agent Desktop can report a display name; the exact app label seen on the owner's computer is unobserved because the CLI sanitizes it.

**Fix on G4 branch:** exact case-insensitive allowlist of `Notepad` / `notepad.exe` only, strict window-id validation, `snapshot --app notepad.exe --window-id <validated id> -i --compact`, and snapshot window id/title equality retained. `Notepad++`, path lookalikes, unknown or missing labels still denied. Added three tests to protect aliases, spoofed names and unsafe ids: **22 G4 tests now expected; not yet run on owner Windows.** No click, type, SetValue, camera, cloud or Capri runtime routing enabled. [Full G4 audit and QA](C16_PC_G4_NOTEPAD_WRITE_REVIEW.md).

**Recovery:** accepted G3 `checkpoint/c16-pc-g3-capability-qa-20261126` unchanged. No G4 checkpoint until new tests and real safe-eligibility review are accepted. Preserve untracked `.env.backup` and other owner scratch files; do not run destructive Git cleaning/reset.

---

## C16-PC-G4 — Strict read-only Notepad write-target review (2026-11-26; owner Windows QA pending)

**Branch:** `feature/c16-pc-g4-notepad-action-safety`; parent accepted `checkpoint/c16-pc-g3-capability-qa-20261126`. Owner Windows G3 accepted: 16/16 G3 tests, 16/16 G2 regressions; one consented Notepad capability inventory: 1 window, 86 refs, 95 nodes, 1 text role, 2 SetValue and 82 Click capabilities. Counts **do not identify a safe edit target**. G1/G2/G3 checkpoint branches remain safe recovery anchors.

**New G4 code:** optional `satou/control/notepad_write_review_c16.py` checks the exact known English Notepad window title, matched window id in a complete snapshot, app identity, unique named textfield, fresh snapshot-qualified ref, SetValue capability, writable/offscreen state, and explicit `value == ""`. It returns **only bounded reason/count metadata** and never executes SetValue, click, type or any PC input. Unsupported modern/localized Notepad layouts intentionally fail closed. Added **19 offline mocked tests** in `tests/test_c16_pc_g4_notepad_write_review.py` (owner Windows QA pending). [G4 safety plan and QA](C16_PC_G4_NOTEPAD_WRITE_REVIEW.md).

**Privacy and preservation:** S16 synthetic-only, current Capri Chat/All Chat, F9/F8 Mic review, avatar, Supertonic, memory, settings and prior checkpoints unchanged. No GUI runtime, voice tool dispatch, webcam, provider, or unrestricted PC control has been enabled. Do not switch modes automatically or delete untracked owner backups. Further PC mutation requires a *separate* approved stage and fresh authorization, not this review.

---

## C16-PC-G3 — Owner Windows read-only acceptance (2026-11-26)

**Owner QA:** G3 offline `test_c16_pc_g3_notepad_preflight.py`: **16/16 passed**, 0 failures. G2 regression `test_c16_pc_g2_agent_desktop_observer.py`: **16/16 passed**. These are the only suites rerun in this G3 log; existing G1 11/11, C16-1 8 pass/1 symlink skipped, S16 92/92, .NET success and desktop smoke 625/0 are carried forward from previous G2 acceptance, **not retested in the latest log**.

**Real one-time local Notepad capability preflight:** user entered `SETUJU` with one Notepad open, result `read_only_ok; ok=true; windows=1; refs=86; nodes=95; text_roles=1; set_value_actions=2; click_actions=82`. This proves capability enumeration for the open Notepad window on the owner's Windows environment; **not** evidence that either SetValue target is the document edit area or that modifications can be safely made.

**Acceptance boundary:** G3 **accepted for read-only semantic capability inventory only**. It did not click, type, set text, screenshot, send cloud data, or activate a Capri production control route. Future action prototype requires a separate branch and explicit additional permission; the G3 snapshot target values must not be logged or sent to Free Tier APIs.

---

## C16-PC-G3 — Notepad semantic-action capability preflight (2026-11-26; Windows QA pending)

**Branch:** `feature/c16-pc-g3-notepad-action-preflight`; parent accepted G2 recovery branch `checkpoint/c16-pc-g2-readonly-qa-20261126`. Owner demonstrated Notepad missing → zero windows/snapshot failure, then one Notepad open → **one window, 75 refs**, and **16/16 G2 tests passed** with agent-desktop **1.3.1**. G2 is accepted for READ-ONLY scope only; original G1 checkpoint also remains.

**New G3 code:** `satou/control/agent_desktop_preflight_c16.py` provides a one-shot, explicitly approved, Notepad-only local UIA capability census. It requires exactly one open Notepad window and valid PC-mode/PC-specific lease; it counts tree nodes, text roles, SetValue and Click capabilities, returning only sanitized numeric results. It never invokes an action, launches apps, moves cursor, reads clipboard, sends network requests or starts camera/LLM. Added `tests/test_c16_pc_g3_notepad_preflight.py` with **16 offline mocked tests**. [Details and owner QA](C16_PC_G3_NOTEPAD_CAPABILITIES.md).

**Pending:** Owner Windows G3 tests and real preflight report. No real PC input has been implemented or tested; controls in Capri Chat/voice and Gesture settings remain unchanged. Only after acceptance should a subsequent milestone add task-specific approval and a bounded safe Notepad action. Maintain rollback branch and do not delete untracked user backups/files. Cloud S16 synthetic-only policy remains unchanged.

---

## C16-PC-G2 — Owner Windows read-only acceptance (2026-11-26)

**Windows evidence after the PC-lease fix:** `python -m unittest discover -s tests -p "test_c16_pc_g2_agent_desktop_observer.py" -v` ran **16 tests; OK** (0 failures). Confirmed installation: Node **v24.18.1**, npm **11.16.0**, `agent-desktop` **1.3.1**, JSON protocol **2.6**, Windows x86_64, `status.ok=true`, UIA accessibility **granted**, `automation/screen_recording=not_required`. Capri read-only probe returned `read_only_ok`. npm emitted a `postinstall` allow-scripts warning; despite it, CLI `version` and `status` worked. Do not claim native postinstall optimization has been approved.

**Notepad deliberately absent:** `--notepad-windows` completed `read_only_ok` with **count=0**; `--notepad-snapshot` returned `command_failed` because there was no matching Notepad UI. **This is an expected negative observation, not a successful snapshot.**

**Notepad explicitly open:** `--notepad-windows` completed `read_only_ok` with **count=1**; `--notepad-snapshot` completed `read_only_ok` with **ref_count=75**. Each observation had the explicit one-time `SETUJU` confirmation. This proves Notepad-scoped read-only UIA access on the owner's Windows, not correct target selection for future actions and not safety of mutations.

**Carry-forward regression evidence from owner previous G2 log:** G1 **11/11**, C16-1 **8 passed / 1 skipped** (symlink unavailable), S16 **92/92**, .NET build succeeded with existing CS0649, Desktop Smoke **625/0**. These regressions were not rerun in the final short 16-test message.

**G2 acceptance boundary:** Read-only Notepad observation **ACCEPTED**. No `click`, `set-value`, `type`, fullscreen screenshots, arbitrary PC automation, live Capri Chat/voice routing, webcam, model API, or cloud private data. Create an immutable-by-convention checkpoint branch after documentation; proceed with a separate G3 experimental branch only.

---


## C16-PC-G2 — Windows failure triage and PC-only authorization repair (2026-11-26; rerun pending)

**Owner evidence (initial G2 run):** 14 G2 tests executed, **13 passed and 1 failed**: `test_gesture_lease_is_denied` showed that a valid Gesture lease could reach the PC observer because the old code tested `control.allows(lease)` but did not require PC mode. This is a real authorization defect, not a skipped or harmless test. Agent Desktop was **not installed** (`not_installed` from probe and both explicit Notepad observations), so real UIA observation is not accepted. G1 11/11, C16-1 8 passes/1 symlink skipped, S16 92/92, .NET build succeeded with existing CS0649, desktop smoke 625/0.

**Fix committed on G2 branch:** `agent_desktop_observer_c16.py` now requires explicit active PC mode **and** a PC-specific lease before checking generation and before binary lookup; added 2 denial tests while preserving the original failing case. **16 G2 tests now require owner Windows rerun**. There has been no real PC input, camera activity, cloud send, or production integration. **Do not mark G2 accepted, and do not create a G2 checkpoint yet**. Restore baseline via `checkpoint/c16-pc-g1-qa-20261126` if needed.

**Next:** rerun G2 tests; separately install/verify the official Agent Desktop CLI in a safe environment without disabling Windows protections, then perform one-time, consented, Notepad-only read-only observation. See [G2 details](C16_PC_G2_AGENT_DESKTOP_OBSERVATION.md).

---

## C16-PC-G2 — Agent Desktop read-only Notepad observation (2026-11-26; owner Windows QA pending)

**Branch:** `feature/c16-pc-g2-agent-desktop-observe`; accepted immutable-by-convention recovery branch: `checkpoint/c16-pc-g1-qa-20261126`. Owner-provided Windows QA validates P1a: **11/11 G1**, **8/9 C16-1 with symlink skipped**, **92/92 S16**, **.NET build success** (pre-existing CS0649), **desktop smoke 625/0**. These are G1 tests, not proof of G2 or live mic/camera/desktop acceptance.

**Implemented on G2:** new optional `satou/control/agent_desktop_observer_c16.py` with PC-lease-gated, Notepad-only `list-windows` / `snapshot` CLI calls, explicit per-invocation `SETUJU`, fixed no-shell argv, bounded JSON, constant-only counts/reasons and no raw UI text logging. Added **14 offline mock tests** in `tests/test_c16_pc_g2_agent_desktop_observer.py` to exercise denial, revocation, sanitized failure and strict target scope. Full instructions and known focus risk in [C16-PC-G2 observation](C16_PC_G2_AGENT_DESKTOP_OBSERVATION.md).

**Pending:** Owner Windows G2 test execution and local Agent Desktop installation/observation. No real `click`, `type`, screenshot, browser, webcam, AI planner, S16 cloud route, Capri runtime/voice/chat/UI or desktop launch integration is activated. The G1 owner working tree contained untracked backup and scratch data: **never clean/reset/stage them indiscriminately**. G2 rollback: return to `checkpoint/c16-pc-g1-qa-20261126` once local changes are protected.

---

## C16-PC-G1 — Exclusive PC/Gesture control foundation (2026-11-26; owner automated Windows QA accepted)

**Branch:** `feature/c16-pc-g1-control-foundation`; parent `feature/c16-1-capri-runtime-chat-audit`. Owner reprioritized Capri for **two real capabilities**: PC Control with Vercel Agent Desktop and camera gesture via MediaPipe/OpenCV. **Exclusive modes only**; optional cloud models, Windows-MCP and UFO2 are deferred. See [C16 PC/Gesture roadmap](C16_PC_GESTURE_ROADMAP.md).

**Implemented:** Fixed cross-platform C16-1 audit-path checks (POSIX absolute under Windows, Windows drive/UNC and relative traversal, symlinked-parent escape). Added pure `satou/control/exclusive_modes_c16.py` with OFF/PC/GESTURE transitions, invalidated leases on pending switches, explicit stop/start acknowledgments, emergency fail-closed request; it **does not physically stop external engines** until future adapters implement stop/release. Added optional `satou/control/agent_desktop_probe_c16.py` accepting ONLY `status`/`version`, with bounded/filtered result, no user desktop content. Added 11 offline unit tests in `tests/test_c16_pc_g1_control_foundation.py`. Extended original path regression tests.

**Not implemented:** Actual Agent Desktop installation/MCP, PC inputs, UI settings, webcam capture, MediaPipe, AI planner, Chat/Voice tool dispatch, live permissions, emergency hardware release, provider production routing. All are separate gated stages. S16 privacy synthetic-only remains unchanged. Agent Desktop Windows headless-focus bug #567 remains an explicit acceptance risk.

**Owner Windows automated QA accepted (2026-11-26):** `test_c16_pc_g1_control_foundation.py` **11/11 passed**; C16-1 audit **8 passed / 1 skipped** (`test_symlinked_source_not_read`: symlinks unavailable; the Windows absolute/traversal test previously failing now passes); S16 A1–A9 **92/92 passed**; .NET Desktop build **succeeded** with prior CS0649 warning for `SettingsForm.receiveFacts`; Desktop Smoke **625 checks / 0 failures**. Owner's `git status --short --branch` showed local untracked files and backups; they remain untouched. These results verify automated checks, **not** manual Capri avatar/Mic/voice interaction, live Agent Desktop or physical camera. Safe recovery reference is the approved branch checkpoint. Next: isolated read-only Agent Desktop observation PoC on a new branch. Do not remove user workspace, .env or untracked data. No branch merge or runtime enable has been performed.

---

## C16-1 — Capri runtime / Chat / Mic / bubble audit and preservation checkpoint (owner Windows QA pending)

**Branch:** `feature/c16-1-capri-runtime-chat-audit`, based on **S16 A9**. Owner explicitly requested to **focus development on Capri** and keep durable milestone documentation as a recovery reference to prevent losing existing features. The latest owner Windows A9 log confirmed **12/12 new tests plus 92/92 combined S16 A1–A9 Python tests**, Qwen terminal persona QA counters and reset working; the actual Python answer still included an unsolicited question undetected by the heuristic. **Those results validate Satou terminal/policy experiments, not Capri desktop voice or Groq production.** Satou Qwen desktop migration paused.

**Completed in code:** source inspection of Capri `AvatarForm.cs`, `ChatPanel.cs`, `CapriAnswerBox.cs`, `CapriQuickComposer.cs`, `CapriVoiceConfirmationPopup.cs`, Python `satou/desktop_bridge/voice_feed.py`, `satou/voice/engine.py`, C6.12 cache/audio and S16 privacy/mock modules. Confirmed **desktop Chat/Quick Input → `chat.submit` → Python validation/VoiceEngine → `Assistant.reply_stream` → `chat.result` → ChatPanel → passive bubble**; **All Chat reuses ChatPanel history**. Capri Mic uses `voice.control` and owner F9 phase, while `voice.confirm.action` requires authoritative nonce/phase validation; accepted Mic questions return via `voice.question`/partial/result. **Key gap:** source-provenance-attested provider selection isn't attached to these live UI/VoiceEngine model calls; S16 Groq synthetic-only rule must remain in force. No provider, Chat/Voice, UI, Mic, settings, audio or runtime code was changed.

**New regression check:** `satou/core/capri_integration_audit_c16.py` describes **16 bounded source gates** (Chat, All Chat, bubble, Mic, confirmation, Python bridge, tool/privacy boundary, audio cache, overlay, desktop smoke) and `/c16-capri-audit` reports gate status without reading secrets, .env, workspace, network, Mic or models. Added **9 offline C16-1 tests**; **Windows Python tests, .NET build/smoke, real voice/visual QA pending**. Read-only code markers are structural tripwires, not permission verification or live feature certification.

**Durable recovery references:** [C16-1 source audit and acceptance](C16_1_CAPRI_RUNTIME_CHAT_INTEGRATION_AUDIT.md) and [Capri feature preservation baseline](CAPRI_FEATURE_REGRESSION_BASELINE.md). Protected prior checkpoints include C6.8.3 accepted bubble/quick correction, C6.10 voice review, C6.12 cached 29 confirmation variants, C6.13 seated-avatar dock foreground, S16 privacy, Chat/All Chat and local untracked user files. Do not `git clean`, reset hard, stage `.env.backup*` or remove milestone documentation. **Next: C16-2 offline mocked Capri source-provenance boundary, only after C16-1 owner QA, not live Groq with private messages.**

---

## S16 A9 — Local Qwen persona QA and manual runtime audit (owner Windows QA pending)

**Branch:** `feature/s16-a9-local-qwen-persona-qa`, based on A8. Owner Windows log accepted **12/12 A8 tests and 80/80 combined A1–A8 tests**, live `/s16-chat on` manual Qwen terminal replies, correct Satou identity, tool slash block and `off` rollback. The live Python response was relevant but ended in an unsolicited follow-up question. A9 refines the local A7/A8 Satou prompt to discourage unnecessary provider self-reference and boilerplate questions while retaining transparent disclosure when asked. A new pure `qwen_persona_quality_s16.py` analyses successful A8 responses with four advisory regex signals: provider mention unrequested, automatic closing question, repeated phrase, and claimed device action. `/s16-chat qa` prints counts only, **no raw text, no network, no provider call**; Qwen mode `off` clears both A8 in-RAM chat context and A9 counters. Added **12 mock tests**; expected combined A1–A9 **92**, owner QA pending. The analysis is heuristic, not proof of accuracy or protection; normal Qwen answers remain unmodified. No `Assistant.reply`, memory, voice, UI, avatar, cloud, keys or tool permissions changed. [S16 A9 details](S16_A9_QWEN_PERSONA_QUALITY.md).

---

## S16 A8 — Owner QA accepted (2026-11-26)

Owner Windows PowerShell log: **12/12 A8 unit tests** passed (0.003s), **80/80 combined S16 A1–A8 tests** passed (0.018s). In typed terminal `/s16-chat on` enabled Qwen; direct identity answered Satou, technical Python question used `Satou [qwen-local-manual]`; `/screen status` was blocked while manual route was on; `/s16-chat off` cleared the separate A8 RAM conversation and restored idle mode. Startup remained `gemma3:4b` by design. Observed Qwen style: answer was relevant but added an unsolicited follow-up question; naturalness remains a QA goal. No Groq key, desktop/voice/.NET acceptance or CPU/GPU temperature log is asserted. Next S16 A9 improves and audits typed Qwen response naturalness without changing model defaults.

---

## S16 A8 — Manual reversible Qwen routing for typed Satou CLI (owner QA pending)

**Branch:** `feature/s16-a8-manual-cli-qwen-route`, based on A7.1. Owner's Windows A7.1 log verified **16/16 identity sandbox tests and 68/68 total S16 regression tests**, with live Satou self-identification fixed, Qwen model disclosed when asked, and 3/3 sandbox RAM history cleared on `off`. One unrelated Python response still unnecessarily mentioned the model and had awkward wording, so broader persona quality remains under evaluation. S16 A8 adds a **manual, terminal-text-only**, separate RAM session: `/s16-chat on|off|status`, Qwen exact model presence/local host guard, typed turns routed before natural screen/tool/web/cloud/Gemma routes, strict slash and provider override blocking while active, and off resets A8 context to restore old CLI routing. Main `Assistant.reply`, personal memory, voice, WinForms Chat/All Chat, Capri dock/avatar, Supertonic, Groq and settings remain unchanged. **12 mocked regression tests**, expected **80** combined S16 tests; Windows QA/live acceptance pending. No Groq API key is needed. See [S16 A8 acceptance guide](S16_A8_MANUAL_QWEN_TERMINAL_ROUTE.md).

---

## S16 A7.1 — Owner QA accepted (2026-11-26)

Owner-provided Windows log: **16/16** A7 identity/sandbox tests passed (0.004s) and **68/68** full S16 A1–A7 regression tests passed (0.016s). Live `/s16-qwen say Halo, siapa kamu?` answered **Satou**, `Kamu menggunakan model apa?` openly acknowledged local Qwen, a Python explanation returned, bounded sandbox status showed **3/3** message pairs, and `off` cleared history. **Quality observation:** Python answer unnecessarily referred to Qwen again and included awkward wording; not a transport failure, but naturalness/persona QA pending. Main production model still `gemma3:4b`; Groq key remains unset. Proceed with manually reversible **typed CLI-only local Qwen route**, keeping automatic routing/voice/desktop tools and memory protected.

---

## S16 A7.1 — Qwen sandbox Satou identity guard (owner Windows QA pending)

**Branch:** `feature/s16-a7-1-qwen-satou-identity-guard`. Owner A7 evidence: **12/12 A7 tests**, **64/64 combined A1–A7 tests**, live terminal sandbox enabled, two Qwen replies received, status **2/3** in-RAM pairs, off cleared history. **New behavioral bug:** in reply to `Halo, siapa kamu?`, Qwen claimed to be Qwen/Alibaba rather than Satou. A7.1 uses existing `character_session.identity_reply` to answer only direct Satou self-identification questions, stripping a conventional leading greeting; stores that fixed answer in the sandbox's bounded RAM history without invoking Qwen, and strengthens the Qwen system message to distinguish Satou's conversational identity from the underlying Qwen technology (which may be disclosed when asked). Four new offline regression tests added (16 A7, expected **68** combined A1–A7). **No production model switch, provider privacy change, Groq key, voice/UI or user-data modification.** Windows QA and live identity acceptance pending. [A7.1 documentation](S16_A7_1_QWEN_SATOU_IDENTITY.md).

---

## S16 A7 — Owner Windows QA accepted; identity regression found (2026-11-26)

**Owner-provided terminal output:** `12/12` A7 tests and `64/64` combined A1–A7 tests passed. Live `/s16-qwen on`, two `say` turns, `status` (2/3 pairs), `off` and status clearing all worked, and production still reported `gemma3:4b`. **Behavioral defect:** Qwen replied to `Halo, siapa kamu?` as an Alibaba/Qwen model rather than Satou despite the sandbox system prompt. This is a genuine character-identity regression not captured by mocked unit tests. Follow-on A7.1 should use existing deterministic Satou identity policy for explicit identity questions and add regression tests, without cloud or model switch. No Windows visual, thermal or .NET smoke tests were provided.

---

## S16 A7 — Local Qwen Chat Sandbox (owner Windows QA pending)

**Branch:** `feature/s16-a7-local-qwen-chat-sandbox`, based on A6. Owner's supplied Windows log confirmed **52/52 A1–A6 tests passed** and real local Qwen `/s16-local-inference` returned **ready with a response in 17.94 seconds**, with A5 tag check ready. Legacy `gemma3:4b` still serves ordinary chat and Groq key is unconfigured; `/s16-readiness` continues to show six production blockers. A7 adds an **explicit, opt-in terminal-only** `/s16-qwen [on|say TEKS|status|off]` local Qwen sandbox, no default route change. It verifies 127.0.0.1:11434 and exact installed Qwen model before enabling, then uses bounded local chat with max three in-memory successful conversation pairs; off discards session. Input/response limits and safe error codes prevent command execution or sensitive error output. It never reads/writes main Assistant history, tools, files, screen, memory, camera or cloud data. Added **12 offline tests**, anticipated combined A1–A7 64. **Owner tests pending**; no Windows UI or runtime integration claimed. See [S16 A7 documentation](S16_A7_LOCAL_QWEN_CHAT_SANDBOX.md). Preserve S15 Capri UI/audio and all user untracked files.

---

## S16 A6 — Owner Windows QA accepted (2026-11-26)

**Owner-provided terminal log:** On `feature/s16-a6-qwen-local-inference-validation`, **10/10 A6 tests passed** (0.002s), **52/52 combined A1–A6 tests passed** (0.011s); `/s16-local-check` reported Qwen installed and `/s16-local-inference` completed a genuine local Qwen response with **status ready, response yes, duration 17.94s**. `/s16-readiness` continued to show **BELUM SIAP** with six blockers; `gemma3:4b` remains the active production model, and Groq key absent. Owner did not supply GPU temperature, VRAM use, response quality or .NET/GUI QA; do not claim those checks passed. Next staged development: S16 A7 manual local Qwen Chat Sandbox, deliberately separate from production conversation memory and tools. User untracked backups and files remain untouched.

---

## S16 A6 — One-shot local Qwen inference validation (owner Windows QA pending)

**Branch:** `feature/s16-a6-qwen-local-inference-validation`. Owner Windows A5 log confirms **10/10 A5 and 42/42 combined A1–A5 tests passed**, and `/s16-local-check` returned **ready; exact Qwen target installed** while `gemma3:4b` remains active. A5 parent acceptance recorded here. A6 adds an opt-in `/s16-local-inference` that checks locally installed Qwen then makes **one synthetic-only local Ollama chat** with a fixed short prompt, ctx 2048, max 32 tokens, 35-second timeout. It reports safe status/duration only, never raw prompt/model output or personal data. Ten mock unit tests added. **Unlike A5 this command uses inference and may load CPU/GPU; no automatic model switch or Groq request.** No Gemini/Groq key needed. Existing Capri S15 UI, Supertonic, privacy tools, settings and all untracked owner files remain unchanged. Windows tests/inference/thermal QA still pending. Details: [S16 A6 documentation](S16_A6_LOCAL_QWEN_INFERENCE.md).

---

## S16 A5 — Local Qwen installation health (owner Windows QA pending)

**Branch:** `feature/s16-a5-local-qwen-health-probe`. Owner's supplied Windows log verified **30/30 offline tests** over A1 (7), A2 (7), A3 (9), and A4 (9). All four audit commands worked as intended; current model remains `gemma3:4b` and no Groq API key is configured. A4 parent received acceptance documentation before branching. A5 adds **explicit** `/s16-local-check` that performs only a bounded, read-only GET to `http://127.0.0.1:11434/api/tags` without proxy, redirect, auto-pull or inference, to check presence of exact `qwen3.5:4b-q4_K_M` target. It prints only status plus boolean, not model inventory, URLs or secrets. Ten pure/mock regression tests were added, and detailed testing instructions are in [S16 A5 checkpoint](S16_A5_LOCAL_QWEN_HEALTH.md). **No model switching, production dual-mode integration, audio/avatar changes or Groq requests.** Owner QA pending; ready tag means installed, NOT validated inference/GPU capacity.

---

## S16 A4 — Owner Windows QA accepted (2026-11-26)

**Owner-provided terminal log**: on `feature/s16-a4-mocked-runtime-adapter`, **all 9** A4 mocked runtime tests passed (0.003s), **all 9** A3 fallback tests passed (0.044s), **all 7** A2 privacy tests passed (0.042s), and **all 7** A1 readiness tests passed (0.045s): **30/30 success**. Typed `/s16-runtime-audit`, `/s16-fallback-audit`, `/s16-route-audit`, `/s16-readiness` all returned expected offline/disconnected and six-blocker status. Model startup still `gemma3:4b`, intentionally unchanged; key missing as expected. This validates offline mock pathways **only**, not real Ollama Qwen/Groq calls, Windows .NET smoke or UI routing. Next staged task: S16 A5 explicit localhost Ollama Qwen model presence/health check with no default change. Owner untracked `.env` backups and work files remain untouched.

---

## S16 A4 — Mocked dual-mode runtime adapter (owner Python QA pending)

**Branch:** `feature/s16-a4-mocked-runtime-adapter` based on A3. Owner reported **9/9 S16 A3 offline fallback tests passed** (0.046s), supplementing prior A2 7/7 and A1 7/7. No `GROQ_API_KEY` is configured; this is safe and expected. A4 adds `satou/core/provider_runtime_adapter_s16.py` implementing an **injected mock-only** adapter composing A2's provenance/consent filter and A3's failure/cooldown policy. Both local/cloud transports must be supplied by tests; neither Ollama nor Groq is instantiated or called by default. Satou and all real Capri typed/voice/file/screen/memory/tool inputs route to injected local Qwen target; only the explicit, exact H39 synthetic fixture can reach an injected mock cloud callback. Any cloud error triggers one local fallback and cooldown, without automatic retries/history upload. Nine mocked regression tests and read-only `/s16-runtime-audit` added. **Current production chat remains Gemma3:4b; no model switch, no desktop/voice/provider integration and no live API call occurred.** Real Windows Python QA pending. Documented in [S16 A4 checkpoint](S16_A4_MOCKED_RUNTIME_ADAPTER.md). Previous Capri C6.13 / C6.12 visual/audio behavior and user local files remain untouched.

---

## S16 A3 — Owner Python QA accepted (2026-11-26)

**Owner evidence:** `python -m unittest discover -s tests -p "test_s16_a3_provider_fallback_policy.py" -v` returned **9 tests / 0 failures, 0.046s** on the A3 branch. This validates offline policy, not any real Groq call or active Qwen fallback. The API key remains unconfigured; this is expected and safe. Previous A1 and A2 7/7 tests each were also reported successful. Owner has not supplied Windows .NET smoke or production provider tests. Preserve local untracked `.env` backups and other files. Next: S16 A4 mocked transport adapter, no default model switch or cloud activation.

---

## S16 A3 — Offline Groq failure / Qwen local fallback policy (owner Python QA pending)

**Branch:** `feature/s16-a3-offline-groq-qwen-fallback-policy`. Owner's Windows logs for A2 provided **7/7 A2 privacy tests plus 7/7 A1 readiness tests passed**, `/s16-route-audit` offline/disconnected and `/s16-readiness` six blockers including **missing `GROQ_API_KEY`**. Missing key is expected and not required for A3. The A2 branch received a checkpoint documentation commit before branching. A3 provides a pure, disconnected, immutable `provider_fallback_policy_s16.py` for **no-key → local**, explicit synthetic-only single cloud *plan*, and failure categories `429`/timeout/network/service/auth/forbidden/invalid response → local-only + bounded cooldown and **zero automatic retries**. It rechecks the exact H39 synthetic fixture and origin/consent contract from A2 before even producing a cloud plan; **all real voice, typed conversation, tool/file/memory/screen/model data remain local**. New `/s16-fallback-audit` read-only terminal status and nine offline tests; **owner Python tests pending**. Nothing connects to live network or current Assistant/VoiceEngine, and the legacy Gemma runtime and C6.13/C6.12 UI/audio baseline remain unchanged. See [S16 A3 details](S16_A3_OFFLINE_FALLBACK_POLICY.md).

---

## S16 A2 — Owner terminal QA accepted (2026-11-26)

**Owner-provided evidence:** On `feature/s16-a2-provider-privacy-contract`, **all seven** `test_s16_a2_provider_privacy_contract.py` tests passed in 0.057s and **all seven** `test_s16_a1_dual_mode_readiness.py` tests passed in 0.051s, for **14/14 Python tests**. Typed `/s16-route-audit` correctly reported that routing is offline and disconnected. `/s16-readiness` correctly reported six blockers and **no Groq key detected**. Startup remained `gemma3:4b` on Satou, intentionally unchanged. An API key is **not required** for these offline tests; never ask the owner to paste a key or commit `.env`. Owner requested continuing to S16 A3 with no key; implement simulation-first. Windows .NET build/desktop QA for S16 A2 were not included in these logs. Preserve user's numerous untracked files including `.env.backup`, `.env.backup-before-settings-fix`, benchmarks, audio manifests, scripts and scratch items.

---

## S16 A2 — Offline provider-routing and privacy-origin contract (owner Python QA pending)

**Branch:** `feature/s16-a2-provider-privacy-contract`, based on C6.13. Owner says latest **C6.13 dock/hover and confirmation panel visuals appear safe**; record this as owner visual feedback rather than proof of .NET build/smoke. S16 A2 defines an **offline, disconnected, fail-closed provider/privacy policy** in `satou/core/provider_privacy_contract_s16.py`: Satou's target is local Qwen; Capri real microphone, desktop chat, typed terminal, file, screen, camera, tools, memory and generated output stay local. Only exact H39 synthetic fixture with explicit opt-in and preview flag can produce a Groq destination **decision**, and nothing is sent. Strict enum provenance, immutable request/decision records and seven offline regression tests added. Typed `/s16-route-audit` prints constant privacy/routing status, without keys, user data, model switching, or provider calls. **Existing production Gemma routing, voice/audio cache, Capri UI/physics, desktop tools and settings remain unchanged; S16 A3/A4 integration, fallback and QA remain pending.** See [S16 A2 details](S16_A2_PROVIDER_PRIVACY_CONTRACT.md).

---

## S15 C6.13 — Capri seated dock-front and review menu dock overlap (Windows QA pending)

**Branch:** `feature/s15-c6-13-dock-seat-overlay-precedence`, based on C6.12. Owner screenshots and observation show Capri seated partly behind own dock when idle, with hover temporarily bringing her forward, and a four-button voice-confirmation popup positioned unnecessarily high because C6.11 avoided the dock rectangle. Owner explicitly permits the **confirmation popup to overlap and draw above the dock**. C6.13 introduces a pure `CompanionScenePolicy.CapriSeatAboveDock` predicate and, during existing `EnsureTopmost`, maintains the visible/topmost dock **behind the seated overlapping Capri HWND** via nonactivating native placement, without altering persisted dock TopMost settings. Hover toolbar Show/Hide triggers immediate repair. Four-button placement now ignores dock collisions but still protects bubble/body and screen bounds; desktop smoke replaces old dock-avoidance assertions with new overlap/position-invariance cases. Owner also reported C6.12 audio appeared safe: previous terminal evidence **9/9 cache tests, 6/6 voice tests, Supertonic MISS 14.75s vs HIT 3.42s** is preserved; real GUI C6.12 acceptance is not inferred from terminal alone. Current model, voice/audio cache, permissions, Chat/All Chat, Settings, sprite physics and private files unchanged. **Windows .NET build/smoke and visual QA for C6.13 still pending.** Details: [C6.13 documentation](S15_C6_13_DOCK_SEAT_OVERLAY_PRECEDENCE.md).

---

## S15 C6.12 — Capri confirmation audio cache & 29 variations (Windows QA pending)

**Branch:** `feature/s15-c6-12-capri-confirmation-audio-cache`, based on C6.11. Default playful Capri confirmation messages increased to **29** (uncertain 13, no speech 8, correction 8). `confirmation_cache.py` separates each locally defined personality message from dynamic Whisper words, and only the **fixed phrase** is eligible for persisted WAV cache. `audio_cache_store.py` validates bounded WAVs and writes atomically to Git-ignored `workspace/audio_cache/confirmation/capri/`. Supertonic `tts.speak(cache_path=...)` plays verified finished Voice Studio styled WAVs on HIT, or synthesizes/assembles the full phrase and stores the result on MISS. User transcript is **never persisted as audio**, only synthesized ephemerally after the cached prompt where applicable; cancellation, confirmation gates, four buttons, existing Capri bubble, Chat/All Chat, manual Mic default, dock/hover z-order, model routing and tool privacy remain unchanged. New offline cache/regression tests added, and C6.10 voice expectations aligned with static/dynamic split. **Windows Python tests, real Supertonic playback, .NET build/smoke and visual acceptance pending.** See [C6.12 documentation](S15_C6_12_CAPRI_CONFIRMATION_AUDIO_CACHE.md).

---

## S15 C6.11 — Capri hover z-order / four-button dock overlap (Windows QA pending)

**Branch:** `feature/s15-c6-11-hover-dock-zorder-voice-actions` from C6.10. Owner screenshot shows the four compact Capri voice-confirmation buttons partly behind dock; hovering Capri briefly sends avatar behind dock for several frames. Root cause: only avatar HWND topmost reassertion at up to 330ms intervals, hover toolbar shown with **dock ownership**, and placement fallback that could select a dock-intersecting rectangle. Fix: hover toolbar now owned by avatar, immediately repairs nonactivating z-order after hover/popup show, and `EnsureTopmost` restores avatar → bubble → confirmation → hover stack in the topmost band. Panel placement now searches nearby collision-free candidates above/below dock and bubble before using on-screen fallback. Added bottom-dock geometry smoke. Accepted voice buttons, Capri bubble, Quick Input and C6.10 local spoken confirmation, manual Mic and model remain untouched. **Native Windows .NET build, smoke and visual QA pending.** See [C6.11 details](S15_C6_11_HOVER_DOCK_ZORDER.md). Preserve local untracked backups, audio manifests and personal files.

---

## S15 C6.10 — Capri audible natural review through existing bubble (Windows QA pending)

**Branch:** `feature/s15-c6-10-capri-spoken-review-bubble` from S16 A1. After owner **7/7 S16 A1 tests passed** and /s16-readiness reported six blockers as intended, work on cloud routing is paused. Root cause of missing confirmation audio: C6.8.1 suppressed all managed Capri review TTS to avoid reading terminal F7/F8/F9 instructions. C6.10 now speaks the **natural locally personality-derived review question** (and short transcript, when safe) using the existing interruptible local Supertonic review worker. It keeps Capri's existing bubble, compact four buttons, right-click Quick Input, pending-confirmation F8 gate and current Gemma routing unchanged. Opening **Ketik Ulang** sends nonce-validated `pause` to stop review TTS without approving text; F8/F9/ESC also stop review audio. No change to Mic, avatar/dock/Settings or tool/privacy boundaries. New offline regression coverage added; **native Windows tests, desktop smoke and real audio/UI acceptance pending**. C6.9 Always on Top acceptance also remains pending. See [C6.10 QA](S15_C6_10_CAPRI_SPOKEN_CONFIRMATION.md).

---

## S16 A1 — Owner Windows acceptance of readiness diagnostics (2026-11-26)

**Owner evidence:** on `feature/s16-a1-dual-mode-readiness-audit`, `python -m unittest discover -s tests -p "test_s16_a1_dual_mode_readiness.py" -v` returned **7 tests / 0 failures in 0.054s**. Launching `python main.py --voice --avatar --character capri` completed startup with the existing `gemma3:4b`, Whisper and Supertonic (reported model preload 22.93s; STT 2.00s; Supertonic CPU 1.82s). Running `python main.py --character satou` and `/s16-readiness` produced the intended **BELUM SIAP** verdict with six blockers and no network request by that diagnostic. **Both characters still use legacy gemma3:4b**; this is intentional until S16 provider migration. No native C6.9 always-on-top acceptance or broader .NET smoke result was provided by this test report; do not mark those passed.

**Local safety:** `git status --short --branch` reported numerous untracked files: `.env.backup`, `.env.backup-before-settings-fix`, `Halo`, `Kelaskan`, `OK`, `Ucapan`, `benchmarks/`, a text-named shell artifact, `cls`, `docs/Satou-AI-Companion-Assistent.code-workspace`, `git`, `nvidia-smi`, `ollama`, `python`, `s12-c1-*.json`, `s12-c2-*.json`, `scripts/e4_quick_review_local.py`, `tests/audio_manifest.backup.json`, and `tests/audio_manifest.local.json`. These are private/user-local and **must never be cleaned, reset, overwritten or included in any commit by default**. The user requested a pause on S16 integration to fix the missing spoken natural confirmation message in Capri's bubble.

---

## S16 A1 — Read-only dual-mode readiness inspection (Windows QA pending)

**Branch:** `feature/s16-a1-dual-mode-readiness-audit` based on C6.9. The S15 C6.8.3 Capri bubble/voice confirmation and four-button Quick Input workflow remains visually accepted; C6.9 foreground still awaits owner Windows acceptance. S16 preparation started **without changing the currently running legacy model**. New pure `satou/core/dual_mode_readiness_s16.py` and trusted typed terminal command `/s16-readiness` compare existing model flags with the user-approved *future target*: Satou Qwen3.5 local, Capri Groq cloud with strict privacy, explicit Qwen local fallback. The report detects lingering H39 dual-local Gemma experiment and warns that desktop routing, synthetic-only privacy boundary, and fallback acceptance are **not yet ready**. No cloud connection, tool execution, memory, screen, voice stream or model activation is performed by this read-only command; no secrets printed. Seven focused offline tests added but **not yet run in Windows runtime**. Production routing and existing Settings, Mic, bubble, avatar, Chat/All Chat and permissions remain unchanged. See [S16 A1 details](S16_A1_DUAL_MODE_READINESS_AUDIT.md).

---

## S15 C6.9 — Capri above dock and Settings (implemented; Windows QA pending)

**Branch:** `feature/s15-c6-9-capri-front-of-dock-settings`. The owner accepted the C6.8.3 confirmation/bubble layout, and asked to keep Capri **always visually in front** of its dock and Settings. Audit found that `EnsureTopmost` previously skipped nonactivating `SetWindowPos(HWND_TOPMOST)` whenever Settings/Chat opened, and that partial seated occlusion clipping also blocked the repair. C6.9 allows the Capri-only z-order correction during Settings/Chat (not while radial/category menus are active), reasserts on dock/Settings Shown/Activated and after opening Settings, and preserves original Satou Settings precedence. Existing focus, keyboard, avatar region clipping, dock controls and all C6.8.3 voice/bubble, Mic/model, privacy and Settings behavior are retained. Policy smoke regression added. **Windows .NET build, native smoke and real visual checks are still pending.** See [C6.9 checkpoint](S15_C6_9_CAPRI_FRONT_OF_DOCK_SETTINGS.md).

---

## S15 C6.8.3 — Owner visual acceptance checkpoint (2026-11-26)

**Owner feedback:** "sudah benar, simpan dokumentasi progress" after testing the latest C6.8.3 Capri Night City bubble/confirmation flow and four compact actions. Treat the **visual confirmation/dialog separation, compact action controls and Quick Input correction** as an accepted regression baseline. The screenshot still shows a noisy/misrecognized Whisper transcript; recognition accuracy is **not** accepted or declared resolved. Windows full build/smoke output for this exact commit has not been supplied; do not infer test results from visual acceptance. Continue development only on a new branch. Preserve the approved bubble, action list, text correction path, voice F7/F8/F9/ESC, manual microphone default, models and Settings.

**Next scoped request:** Capri avatar must stay **in front of its own dock and Settings window** while they are activated/open, without taking keyboard focus or preventing controls from being used. Existing `EnsureTopmost` logic suppresses native z-order enforcement while Settings/Chat is visible. Fix z-order only; keep user-configured Satou behavior and all UI assets intact.

---

## S15 C6.8.3 — Compact voice actions and right-click Quick Input correction (Windows QA pending)

**Branch:** `feature/s15-c6-8-3-compact-actions-quick-correction` from C6.8.2. Owner's four screenshots showed oversize Night City confirmation buttons, positions far from avatar and collisions with dock, plus desire to use existing right-click Capri mini input when selecting **Ketik Ulang**, and ensure **Benar** returns reply to Capri bubble. Now action surface is **144×134** (was 178×170), four buttons **132×28** with smaller font, clipped Night City styling; placement uses 8px gap, avoids visible avatar/bubble/dock where possible and chooses below-bubble positions close to avatar. `Ketik Ulang` opens the **existing CapriQuickComposer**, with current transcript prefilled; Enter sends a nonce/phase-guarded transcript edit to Python (not chat.submit), preserves old unfinished chat draft, disables slash while editing, and still requires authoritative preview echo then **Benar**. The `confirming → processing` path now marks the accepted request as a Capri Mic bubble reply, suppressing automatic full Chat while retaining user-invoked Chat/All Chat priority. No model/provider, Mic auto-stop, avatar animation, TTS, Settings or tool-permission changes. Desktop smoke placement assertions updated. **No Windows build, full tests or live visual/mic QA completed yet.** See [S15_C6_8_3_COMPACT_ACTIONS_QUICK_CORRECTION.md](S15_C6_8_3_COMPACT_ACTIONS_QUICK_CORRECTION.md).

---

## S15 C6.8.2 — Voice confirmation in Capri speech bubble; four-button-only action panel (Windows QA pending)

**Branch:** `feature/s15-c6-8-2-bubble-confirmation-actions-only` from C6.8.1. Owner clarified that Capri must ask natural voice-confirmation questions via the **existing CapriAnswerBox bubble**, not within a separate Voice Check menu. Normal action popup now displays *only* **Bicara Lagi / Ketik Ulang / Benar / Batal** as compact vertical custom Night City/dock buttons; no title, preview or instruction. The existing bubble temporarily renders the full question and transcript, expanded and non-expiring until voice review ends, without altering Chat/All Chat history or remembered answer. A textbox appears only during Ketik Ulang; the validated correction returns to the bubble and still needs Benar/F8. Placement chooses the avatar's available side, below bubble on collision, and avoids dock where possible. Voice owner nonce, F7/F8/F9/ESC, manual Mic, models, permission gates, avatar and Settings unchanged. Python text-layout test and desktop smoke geometry assertions updated. **Implementation committed; Windows build, tests and visual/hardware acceptance not yet verified.** See [S15_C6_8_2_BUBBLE_CONFIRMATION_ACTIONS_ONLY.md](S15_C6_8_2_BUBBLE_CONFIRMATION_ACTIONS_ONLY.md).

---

## S15 C6.8.1 — Four-button Night City voice review (implemented, Windows QA pending)

**Branch:** `feature/s15-c6-8-1-nightcity-confirmation-refinement`, based on C6.8. Voice popup revised per owner screenshots: four vertical buttons **Bicara Lagi / Ketik Ulang / Benar / Batal**, removed the standalone preview box in default display, improved dock palette/neon layout and retained bubble-aware placement. **Batal** uses nonce-checked owner ESC; **Benar** still uses owner F8 and cannot approve empty/unverified edits. Review messages are varied locally based on review reason and the existing Personality formality/humor/mischief settings. Full transcript is shown inline with natural dialogue, never silently truncated. Managed Capri popup disables spoken F7/F8/F9 instruction narration and replaces the verbose terminal prompt with short status; terminal hotkeys remain. Manual Mic OFF-by-default and the current local model/provider are unchanged. New regression tests and [C6.8.1 documentation](S15_C6_8_1_NIGHTCITY_CONFIRMATION_REFINEMENT.md) committed. **No Python/.NET execution or owner Windows visual/audio acceptance yet**.

---

## S15 C6.8 — Avatar Voice Confirmation Popup (implemented; Windows QA pending)

**Branch:** `feature/s15-c6-8-avatar-voice-confirmation-popup`, based on C6.7.5. Owner requested Capri-only Night City/dock-styled transcript confirmation near the avatar with vertically stacked **Bicara Lagi / Ketik Ulang / Benar** and bubble-aware fallback below the speech bubble. Implemented a bounded Python↔GUI confirmation bridge bound to random pending nonce, owner VoiceEngine CONFIRMING phase and managed Capri identity. Visual prompts now cover uncertain, suggested-correction and empty STT transcripts (empty cannot be accepted until the user enters text). Button actions reuse F9 (retry), transcript-editor validation + required F8 (edit/confirm), and existing F8 (accept); GUI edits require the owner echo before Benar enables. Terminal F7/F8/F9/ESC remain fallbacks. C6.7.4 manual-safe Mic default, C6.7.5 duplicate Settings repair, C5.7 bubble, Chat/All Chat, current Ollama provider, avatar physics, tools/privacy remain unchanged. Dedicated Python tests and desktop placement smoke assertions were added, but **no native Windows build, Python execution or owner visual/microphone QA for C6.8 has been reported yet**. See [S15_C6_8_AVATAR_VOICE_CONFIRMATION_POPUP.md](S15_C6_8_AVATAR_VOICE_CONFIRMATION_POPUP.md) for safety contract and acceptance checklist.

---

## S15 C6.7.5 — Settings save repairs duplicate allowlisted .env keys (Windows QA pending)

**Branch:** `feature/s15-c6-7-5-env-duplicate-safe-save`. Owner found Settings warning `Ada kunci konfigurasi duplikat: SATOU_TTS_CHUNK_CHARS`. The existing `SafeEnvSettings.TrySave` rejected valid saves if an updated .env key appeared twice. Now it keeps one normalized instance of **only the validated key being edited**, removes its later duplicates, and preserves unrelated settings and secret-bearing lines verbatim. Smoke coverage added for duplicated Voice field, private/unknown key preservation, experimental Mic OFF and invalid input rejection. **Windows .NET build, smoke and UI acceptance for this branch still pending**. Neither existing model configuration nor VoiceEngine, Chat, avatar or Mic experimental behavior changed. [Details](S15_C6_7_5_SETTINGS_DUPLICATE_ENV_RECOVERY.md).

---

## S15 C6.7.4 — Default manual Capri Mic; optional experimental auto-stop (Windows QA pending)

**Branch:** `feature/s15-c6-7-4-mic-manual-safe-experimental`. Owner's C6.7.3 Windows tests and smoke passed (7+11+10 focused policy tests, .NET build with existing warning, smoke 609/0), **but physical Mic still cut speech, waited through silence, and could stop mid-utterance**. Therefore the FFT/acoustic auto-stop remains unreliable on the owner's microphone. C6.7.4 makes the GUI Mic **manual click-to-start/click-to-submit by default**, and moves C6.7.3 auto-stop behind the restart-required **Settings → Voice → Experimental · Mic auto-stop** ON/OFF flag (`SATOU_MIC_AUTO_STOP_EXPERIMENTAL`, default false). Manual GUI Mic shares the existing F9 recorder; F9/F8/F7/ESC, Whisper/Supertonic, Chat/bubble and all model/provider settings remain unchanged. Auto-stop ON retains known noise/clipping limitations; no claims of a fixed VAD. **C6.7.4 native Windows tests/build/smoke and UI acceptance still pending.** Details and safe recovery: [S15_C6_7_4_MANUAL_SAFE_EXPERIMENTAL_MIC.md](S15_C6_7_4_MANUAL_SAFE_EXPERIMENTAL_MIC.md).

---

## S15 C6.7.3 — Acoustic-only speech-end before the 8s idle timer (implemented; Windows QA pending)

**Branch:** `feature/s15-c6-7-3-acoustic-speech-end` based on C6.7.2. The owner tested C6.7.2 on Windows: 11/11 new C6.7.2 Mic tests, 8/8 C6.7, 10/10 C6.6 and 9/9 C6.5 passed; inherited C6.7.1 was 9/10 because one assertion still expected a hard 8s submit. .NET build succeeded (pre-existing CS0649 warning) and desktop smoke was 609 checks / 0 failures. Real Whisper/Capri replies succeeded but short uncertain utterances often stayed open to ~8 seconds, and longer ones ~18–20 seconds; `fft_strong=False` and `fft_possible=False` frequently produced `decision=verify`.

**Fix:** `MicSilencePolicy.deadline` now triggers a local Whisper + mandatory F8 `verify` **three seconds after the last acoustic modulation even if 8 seconds have not elapsed**. Existing strong/possible speech still `submit` after 3 seconds of quiet; untouched silent/noise-only capture still `discard` at 8s, and 20s remains the hard cap. One outdated C6.7.1 deadline test is aligned with actual 3s silence policy, and seven C6.7.3 offline regression cases were added. Does **not** change FFT thresholds, voice recording bridge, Capri Chat/bubble, avatar, privacy/tools or existing model routing (provider migration deliberately deferred).

**Validation:** all changes committed on the new branch; **Windows Python, .NET, desktop smoke and live microphone tests have not yet been run for C6.7.3**. See [S15_C6_7_3_ACOUSTIC_SPEECH_END.md](S15_C6_7_3_ACOUSTIC_SPEECH_END.md) for commands, acceptance limitations and safe rollback. The owner's 609/0 applies to C6.7.2, not C6.7.3.

---

## S15 C6.7.2 — Audited Mic 8-second false discard; separate acoustic activity from speech confidence (implemented; Windows QA pending)

**Active branch:** `feature/s15-c6-7-2-mic-timeout-evidence-audit`, based on C6.7.1. Owner's latest Windows evidence: C6.7.1 **37 Python Mic tests passed**, .NET build succeeded (existing CS0649 warning) and desktop smoke **609 checks / 0 failures**; nevertheless real Capri Mic sessions still repeatedly logged `Mic timeout: tidak ada indikasi ucapan` + `Rekaman dibatalkan` while the owner reports speaking. Other sessions on the same microphone successfully reached Whisper (`Hello?`, `Tidak apa.`) and Capri replied. Therefore the destructive **pre-Whisper no-speech verdict after exactly 8s** was unsafe.

**Fix:** independently track multi-frame **raw acoustic energy modulation** even when the FFT VAD labels nothing. With ongoing acoustic evidence, the 8s no-voice clock **does not interrupt active capture**; 3s after the activity ends or the 20s hard cap, the engine uses a new `verify` action, passing captured PCM into the **existing local Whisper VAD**. Uncertain text **requires F8 human confirmation** before any model response/tool path; if confirmation is disabled, uncertain text is not executed. Quiet/stationary noise still discards after 8s and brief noise impulses do not qualify. FFT failure now retains a sampled PCM level rather than silently treating all audio as zero. An opt-in `[MicAudit]` profile line records only aggregate signal/decision statistics without raw audio.

**Validation:** 14/14 checks passed in a **temporary local policy mirror** (not the complete repository); new offline repository regression tests were added. Native Windows build, new Python test execution, real Mic behavior and owner visual acceptance are **still pending for C6.7.2**; 609/0 applies to C6.7.1 only. Detailed source-to-log audit, safety limits, commands and recovery: [S15_C6_7_2_MIC_TIMEOUT_AUDIO_AUDIT.md](S15_C6_7_2_MIC_TIMEOUT_AUDIO_AUDIT.md). No model/provider, tool, avatar bubble/Chat UI, voice settings or private-file changes.

---

## S15 C6.7.1 — Recover genuine speech discarded by GUI Mic (implemented; Windows QA pending)

**Current branch:** `feature/s15-c6-7-1-mic-speech-recovery`, based on C6.7. The owner supplied Windows evidence: original C6.7 unit tests **7 pass / 1 fail** (`test_hard_limit_even_for_persistent_voice_like_sound`), while C6.6 (**10/10**), C6.5 (**9/9**), .NET build (one older CS0649 warning), and desktop smoke (**609/0**) worked. A GUI Mic session repeatedly exited at 8s with `tidak ada ucapan` / `Rekaman dibatalkan` despite speaking; the same Mic, when manually stopped, was transcribed by Whisper into a real Indonesian question and answered by Capri. Root issue is the excessively strict C6.7 FFT gate and its use of the first spoken frame as the noise floor, not a broken STT or bubble.

**Fix:** Split voice evidence into strong/possible, prevent immediate user speech from contaminating calibration, and allow **speech-like but uncertain** PCM to go through the existing local Whisper VAD on auto-stop instead of unconditionally discarding at 8 seconds. Strong voice continues to stop after 3s quiet; truly noise-only recordings still discard at 8s; 20s hard cap remains. An uncertain-voice status line is printed with no raw audio. Keyboard F9, Whisper/Supertonic, model runtime, tool confirmation, bubble and Chat/All Chat remain unchanged. Dedicated regression tests cover soft voice over traffic, initial speech during calibration, persistent fan/hiss and safe fallbacks.

**Validation:** Local synthetic sanity reproduction 8/8 pass (NOT a native run of GitHub branch). New tests have been committed, while actual Windows unit-test, build, smoke and Mic acceptance for C6.7.1 are pending. Do not attribute the earlier C6.7 desktop smoke result to this branch. Detailed test plan and safe recovery: [S15_C6_7_1_MIC_SPEECH_RECOVERY.md](S15_C6_7_1_MIC_SPEECH_RECOVERY.md). Owner's untracked `.env.backup`, local audio manifests, scripts and benchmarks must be preserved.

---

## S15 C6.7 — Noise-resilient Capri GUI Mic and hard auto-stop (implemented; Windows QA pending)

**Active branch:** `feature/s15-c6-7-noise-resilient-mic-silence`, based on C6.6. Owner reports that fan/road noise can continuously register as "voice" under the previous fixed RMS>=460 threshold and prevent auto-stop. C6.7 replaces that gate **only for GUI Mic captures** with a short local noise-floor calibration, relative speech energy, FFT voice-band/hiss/rumble rejection, and sliding temporal variation requirements (existing NumPy). The event loop still owns stop/discard; the audio callback cannot perform STT or close hardware. **3s quiet after detected speech → submit; 8s without speech → discard; 20s absolute GUI Mic cap even if ambient noise remains loud**. A deadline is also polled when device callbacks stall. F9 manual remains unchanged, as do voice bubble, Chat/All Chat and model/tool/privacy rules.

**Testing:** New `tests/test_s15_c6_7_noise_resilient_mic.py` covers traffic, tonal fan, hiss, mixed synthetic speech/noise, one-shot and hard deadlines. Prior C6.6 callback test was updated for the enhanced spectral gate. Lightweight local feature/timeout simulation was checked, but full branch unit tests, .NET build, smoke suite and Windows mic/hardware acceptance remain pending. [Detailed C6.7 validation and recovery](S15_C6_7_NOISE_RESILIENT_MIC.md). This lightweight heuristic is not speaker identification; distant human voices/music may still require sensitivity tuning or offline VAD.

---

## S15 C6.6 — Auto-stop GUI Mic on silence, answer via Capri bubble, stable Chat placement (implemented; Windows QA pending)

**Current branch:** `feature/s15-c6-6-mic-silence-bubble-chat-position` (based on C6.5). Owner requested: Mic auto-stop after silence, replies from the hover Mic in existing Capri **speech bubble**, and fixing the Chat window jumping down after it was dragged up during voice phases. All Chat must remain unaffected.

**Implementation:** GUI-initiated Mic capture uses local PCM RMS noise gating: ≥460 amplitude sustained 0.18s recognizes speech; **3.0s silence after speech auto-submits**, while **8.0s no speech discards**. Callback only queues a `mic_silence_timeout` event; the original Python VoiceEngine event loop stops the single F9 recorder. Keyboard F9 remains manual; STT/TTS, permissions and model unchanged. The C# UI tracks GUI Mic turn → validated `voice.question` → existing reply, displaying it in the accepted C5.7 bubble instead of automatically opening Chat; explicit Chat/All Chat still takes priority. Capri Chat's adaptive `FitWindow` **preserves current Top** rather than anchoring content changes to old Bottom, preventing repositioning during recording/processing/speaking/idle. All Chat remains fixed-height with unchanged scroll/repaint behavior.

**Tests / recovery:** new Python offline silence unit tests, pure C# bubble/reflow smoke contracts and full Windows checklist at [S15_C6_6_MIC_SILENCE_BUBBLE_CHAT_POSITION.md](S15_C6_6_MIC_SILENCE_BUBBLE_CHAT_POSITION.md). **Tests are committed but have not been run in Windows here; native build/audio/manual QA pending.** C6.5's existing Mic timer remains intact. No new settings fields, model/provider routing or private-file edits.

---

## S15 C6.5 — Interactive Capri Mic with elapsed clock (implemented; Windows QA pending)

**Active branch:** `feature/s15-c6-5-mic-voice-bridge-timer`, built from owner-accepted C6.4. The owner requested **a small timer immediately to the right of Mic while recording**. The Capri hover toolbar now grows from **126×38 px idle** to **178×38 px recording**, displaying an 8pt Night City `00:00` counter to Mic's right and highlighting the active icon. The timer begins **only after Python publishes authoritative `voice.phase=recording`**, never from an optimistic button click. It stops and collapses automatically with the recording phase.

**Voice bridge:** the C# button sends one strictly bounded `voice.control` toggle over the preexisting inherited Python GUI pipe, with per-request ID and a **650ms double-click debounce**. Python validates character/action/schema, dispatches to the same `VoiceEngine._handle("f9")` owner loop, and replies with phase/ack. A `voice.ready` handshake disables early mic clicks; errors/busy/confirmation or an unavailable bridge fail closed. A GUI-Mic-started recording temporarily defers Chat auto-open so its clock stays visible; terminal F9 auto-open behavior remains unchanged. The original STT/TTS, F8/F7/ESC confirmation, tool permission, cloud privacy, and model routing remain unchanged.

**New tests / docs:** `tests/test_s15_c6_5_mic_voice_bridge.py` (offline mocked reader/F9 guards); `CapriMicTimerPolicy.cs` and `CapriMicControlPolicy.cs` plus desktop smoke contracts. Full security boundary, backup instructions, and Windows checklist: [S15_C6_5_INTERACTIVE_MIC_AND_TIMER.md](S15_C6_5_INTERACTIVE_MIC_AND_TIMER.md).

**Validation:** Code and assertions committed to GitHub; **new Windows build/smoke, offline test execution, and visual/audio acceptance remain pending**. Last measured owner smoke was C6.3 (603 checks / 0 failures); C6.4 was subsequently reported successful by the owner. Do not attribute C6.3's smoke total to C6.5. Preserve all local untracked files, C5.7 UI styling and C6.2.2 resize fix. Model provider work is explicitly deferred.

---

## S15 C6.4 — User + Capri message pairs in Chat and All Chat (implemented; Windows QA pending)

**Current implementation:** `feature/s15-c6-4-chat-user-question-pairs`, based on C6.3. The owner confirmed C6.3 was good; the supplied Windows logs show **successful .NET 10 build** with the existing `CS0649 SettingsForm.receiveFacts` warning, **603 smoke checks / 0 failures**, and working Capri voice/response playback. These figures belong to C6.3, **not** C6.4.

**C6.4 UI:** Chat (input + latest pair) and All Chat (read-only Single page or scrollable Semua) display both the original submitted **KAMU question**, right-aligned, and its **CAPRI answer**, left-aligned, in the accepted Night City palette. Pages now include pending user questions before an answer is ready. Reuses existing `ChatPanel.turns`; no transcript copy, model request, new consent path or persistent history. `CapriConversationTurnPolicy` and smoke assertions protect the visibility and no-input contracts.

**Validation:** Source edits committed; Windows build/smoke/visual acceptance for C6.4 pending. See [S15_C6_4_CHAT_USER_MESSAGE_PAIRS.md](S15_C6_4_CHAT_USER_MESSAGE_PAIRS.md) and [S15_C5_7_ACCEPTED_BASELINE_RECOVERY.md](S15_C5_7_ACCEPTED_BASELINE_RECOVERY.md). No change to the C5.7 bubble, C6.2.2 resize fix, C6.3 scroll policy, user settings, voice, permissions or deferred model provider routing.

---

## S15 C6.3 — Answer history viewport and selection continuity (implemented; Windows QA pending)

**Current branch:** `feature/s15-c6-3-answer-history-scroll-continuity`, branched from C6.2.2. The owner confirmed **C6.2.2's Night City resize stripes are resolved visually** ("sudah aman") on 26 November 2026. No separate Windows build/smoke numbers were provided for C6.2.2; do not attach the earlier C5.5 value (586/0) to this new acceptance.

**C6.3 code changes:** history scroll offsets are restored after RichEdit `EndUpdate`; **Semua** follows new answer lines only when the reader was at the bottom (including initial no-scroll content), otherwise stays near the prior reading position. New turns, recording phase and preference changes no longer reset a read-only All Chat viewport. **Single** keeps the selected response across 50-turn eviction, falling forward to the nearest surviving answer instead of jumping latest. Reading inside the RichEdit body and custom scrollbar counts as activity for the auto-hide timer. New pure policy + smoke assertions cover these rules.

**Protected:** C5.7 bubble constants and C6.2.2 accepted Night City rendering remain unchanged; Capri Chat input and read-only All Chat Single/Semua, trusted tool consent, privacy, model and voice behavior remain untouched. No persisted chat history was added; this is a session UI stability pass.

**QA pending:** Windows `dotnet build`, smoke, scrolling and live voice/resize tests required. See [S15_C6_3_ANSWER_HISTORY_SCROLL_CONTINUITY.md](S15_C6_3_ANSWER_HISTORY_SCROLL_CONTINUITY.md) and [S15_C5_7_ACCEPTED_BASELINE_RECOVERY.md](S15_C5_7_ACCEPTED_BASELINE_RECOVERY.md). Preserve all owner untracked files and do not change model routing.

---

## S15 C6.2.2 — Night City All Chat resize/repaint stabilization (implemented; Windows QA pending)

**Active branch:** `feature/s15-c6-2-2-nightcity-resize-repaint-stability`, built on C6.2.1. Owner screenshot shows repeated L-shaped diagonal border trails on All Chat → **Semua** when the window is enlarged. Source review identified the native clipped `RoundedPanel.Region` being recreated every resize with incomplete old-pixel clearing. C6.2.2 draws one current-size chamfer on an opaque cleared child surface, enables `ResizeRedraw` and final invalidation, invalidates the old/new dirty rectangle and introduces stateless geometry with regression smoke checks. Existing Single/Semua, Chat input, dark dock colors and accepted C5.7 speech-bubble geometry remain unchanged. **No model/provider, memory, voice, permission or settings JSON edits.**

**QA status:** source-reviewed and committed, **not yet compiled/visually tested by the Windows owner**. The empty history text visible in the screenshot is the existing in-memory no-answer state and is separate from this graphics fix. Full details, safe checkout, validation matrix, recovery: [S15_C6_2_2_NIGHTCITY_RESIZE_REPAINT_STABILITY.md](S15_C6_2_2_NIGHTCITY_RESIZE_REPAINT_STABILITY.md). Last owner-provided numeric smoke remains C5.5 (586/0), C5.7 owner-accepted visually; later C6 stages remain Windows-QA-pending.

---

## S15 C6.2.1 — All Chat Single / Semua answer toggle (implemented; Windows QA pending)

**Current branch:** `feature/s15-c6-2-1-allchat-single-all-toggle`, based on C6.2. Capri All Chat now offers a small header button: **Semua** lists all assistant answers chronologically in the existing read-only scrollable viewer; **Single** restores a selected answer and the `< / >` page navigation. No user questions, input, submit controls or separate history database are introduced. UI uses the Night City dock palette; Chat mode, Satou theme, accepted C5.7 bubble, existing tool permission flow and draft handling are unchanged.

**Status:** GitHub code and smoke assertions committed. Windows build/smoke and visual QA for this follow-up are still pending. See [`docs/S15_C6_2_1_ALLCHAT_SINGLE_ALL_TOGGLE.md`](S15_C6_2_1_ALLCHAT_SINGLE_ALL_TOGGLE.md). No provider/model changes.

---

## S15 C6.2 — Capri Night City Chat / All Chat presentation split (implemented; Windows QA pending)

**Current implementation branch:** `feature/s15-c6-2-nightcity-chat-answer-history-split` based on C6.1. Owner requested replacing the old Capri Chat/All Chat gray UI with dock/bubble-matched minimal Night City. **Chat** is current assistant answer + active text input. **All Chat** is a read-only *single assistant answer* viewer with `<`/`>` navigation and no input, send, slash, user question or concatenated transcript. Both consume the original `ChatPanel.turns` with unchanged transport and permission pathways. Satou keeps the earlier minimal-dark ChatPanel. Capricorn/Cyberchip themed chrome, chamfer body, slim neon rails and matching scrollbar are provided for Capri only.

**Owner acceptance:** C6.2 not yet tested on Windows; C6.1 remains independently QA-pending. The accepted visual checkpoint is still S15-C5.7 (bubble geometry frozen). Test and rollback contract: [`S15_C6_2_NIGHTCITY_CHAT_ALLCHAT_SPLIT.md`](S15_C6_2_NIGHTCITY_CHAT_ALLCHAT_SPLIT.md), [`S15_C6_1_OVERLAY_INTEGRATION_STABILITY.md`](S15_C6_1_OVERLAY_INTEGRATION_STABILITY.md), and [`S15_C5_7_ACCEPTED_BASELINE_RECOVERY.md`](S15_C5_7_ACCEPTED_BASELINE_RECOVERY.md). Preserve untracked local files and `.env`; model provider changes remain intentionally deferred.

---

## S15 C6.1 — Capri UI overlay lifecycle / draft stability (implementation, Windows QA pending)

**Next active branch:** `feature/s15-c6-1-overlay-lifecycle-draft-stability`, branched from owner-accepted C5.7. Source review identified overlapping UI layers, hidden Quick Input drafts lost on dock-theme recreation, and stale Capri controls during managed identity switches. C6.1 adds a pure `CapriUiOverlayPolicy` for passive overlays versus Chat/Settings/radial/emote menus, lets `CapriQuickComposer` restore an unsent local draft after dock-theme changes, hides Quick Input without sending when active panels open, and disposes Capri-only cached answer/input controls on a managed character switch. It adds deterministic smoke tests for blocked overlays and negative-X secondary monitor geometry.

**C5.7 styling is frozen:** 10px text top / 8px bottom, 18px connected footer, small expand tab, latest justified paragraph, four-direction tails, no layout algorithm changes. Model/Groq/Ollama, voice recording bridge, memory, tools and permissions remain untouched.

**Windows QA:** not yet reported for C6.1. Current latest owner-provided numeric desktop smoke remains C5.5 = 586 checks / 0 failures; C5.7 was subsequently accepted visually. See `docs/S15_C6_1_OVERLAY_INTEGRATION_STABILITY.md` for the full manual matrix and `docs/S15_C5_7_ACCEPTED_BASELINE_RECOVERY.md` for safe settings backup/rollback. Next after acceptance: C6.2 microphone button through an explicitly authorized Python voice bridge, no key injection and no second recorder.

---

## S15 Night City Chat — C5.7 accepted UI baseline (owner confirmed 26 November 2026)

**Active accepted checkpoint:** `feature/s15-c5-7-bubble-consistent-bottom-spacing`. Owner confirms C5.7 "sudah aman" after visual feedback and multiple bubble refinements; the **last build/smoke logs explicitly supplied** are C5.5: Windows `dotnet build` success (one pre-existing `SettingsForm.receiveFacts` CS0649 warning) and **586 smoke checks / 0 failures**. There is no separate C5.7 smoke log in conversation; visual acceptance is not a new measured smoke result.

**Recovery/continuation entry point:** [`docs/S15_C5_7_ACCEPTED_BASELINE_RECOVERY.md`](S15_C5_7_ACCEPTED_BASELINE_RECOVERY.md). It captures the pre-documentation accepted code SHA `9d7f0c91a009e96114d075e6ce947ca5f2f877c4`, visual padding 10px top/8px bottom, 18px footer and compact attached expand tab, all four speech-tail orientations, latest-paragraph justified reply/expanded bubble, default ChatPreferences schema, five local visual-settings JSON paths, safe offline PowerShell backup/restore and rollback instructions. **The actual owner's customized settings are local and were not uploaded**; run the documented backup commands on Windows before editing settings. Do not touch untracked local files or `.env`.

**Next:** preserve this UI checkpoint and continue S15 C6 integration/QA only when requested. Model routing/Groq/Qwen remains intentionally postponed. Older S13 avatar/memory/tool workstreams retain their independent acceptance status. Stage history: [`S15_CAPRI_NIGHTCITY_CHAT_STAGE_PLAN.md`](S15_CAPRI_NIGHTCITY_CHAT_STAGE_PLAN.md).

---

## Avatar V7.8.1 — Capri Rift settings appear in Capri Pose and affect Capri (2026-11-25; Windows QA pending)

Owner feedback: V7.8's new Rift option was **missing from Capri Pose**;
the similar **Appearance** selector changed `TransitOtherStyle`, which
does not affect Capri Desktop. In V7.8.1, the actual Capri effect
preference `TransitCapriStyle` is exposed at the top of **Capri Pose**,
as well as the Capri and Appearance pages. These three editors are
synchronized, and Appearance's separate choice is explicitly labeled
"Efek model selain Capri Desktop". A pure
`DockTransitPolicy.WithStyle` helper and smoke assertions verify
that the two style preference fields cannot be confused.

A new **Uji efek (teleport acak)** action invokes the already existing
explicit Capri scene teleport and its configured recall FX, rather
than creating another animation system. The button intentionally
moves Capri to a random position; it requires idle voice, non-Static
mode, the 'Jangan Teleport' lock off, and a scope including Recall.
Owner-facing hints explain why a preview cannot run.
All previously canceled external PNG integrations remain absent.
The V7.8 procedural Capri Rift drawing, native FX styles, V7.6
physics and pack/voice boundaries remain unchanged.

Branch: `feature/s13-avatar-v7-8-1-capri-rift-settings-preview`.
Details: `docs/S13_AVATAR_V7_8_1_CAPRI_RIFT_SETTINGS_PREVIEW.md`.
**Build, smoke, and Windows visual acceptance pending.**

---

## Avatar V7.8 — optional Capri Rift, procedural center-out neon teleport (2026-11-25; Windows QA pending)

The owner supplied a reference **preview**, not a request to create
sprite images: clean sharp magenta/pink slashes begin at a center,
expand outward, and include occasional green streaks and a late
central fracture. To match this without restoring the canceled
`form.png` / `disapires.png` integrations, V7.8 adds a new
**`capri-rift`** transit style as *original, entirely procedural GDI+
artwork*. Four to five limited, tapered neon slashes and a small
starburst animate in 14 deterministic steps localized at departure
and arrival endpoints. This is separate from the existing dense
route-wide `capri-glitch` effect.

The new selectable style is available in Capri and other visual-model
FX settings. Existing styles and default Capri `electric` are
unchanged, and custom colors/speed/intensity remain supported.
`DockTransitOverlay` uses a style-specific bounded 170px margin for
center-out energy; it retains the safe 6M-pixel surface cap and
transparent/no-activation composition. No PNG, new VFX window, script,
network request, tool/permission change, or local file deletion.
`form.png`, `disapires.png`, `heart`, and `chair` remain unused.

Branch: `feature/s13-avatar-v7-8-capri-rift-procedural-teleport`.
See `docs/S13_AVATAR_V7_8_CAPRI_RIFT_PROCEDURAL_TELEPORT.md` for
Windows acceptance. The assistant has authored extra smoke coverage
but **cannot run native Windows build/GUI validation**; owner testing
is still required.

---

## Avatar V7.7.5 — canceled optional sprites, native teleport restored (2026-11-25; owner Windows QA pending)

The owner canceled **both** experimental external teleport sprites:
`sprites/form.png` and `other/disapires.png`. They must **not** be
loaded or rendered by Satou. The native summon, recall, hide, scene
teleport, electric/capri-glitch beam overlays, and the accepted V7.6
avatar behavior remain. **No physical PNG assets are deleted** from
the owner's local Windows workspace; this is a code and documentation
rollback only.

Branch `feature/s13-avatar-v7-7-5-native-teleport-only` removes the
entire experimental `CapriTeleportEffects.cs` loader/renderer, its
additional afterglow timers, state/paint/opacity/topmost hooks, the
smoke project include, and all synthetic or real-file PNG tests.
`AvatarForm.cs`, `apps/satou-desktop-smoke/Program.cs`, and
`Satou.Desktop.Smoke.csproj` are restored **byte-for-byte to the
owner-accepted V7.6 source**, making the original transitions the
only visual teleport implementation. Historical V7.7 sprite-specific
docs have been removed from this branch because those experiments
are no longer active (their Git history remains available).

**Windows .NET build/smoke/GUI confirmation has not been run by the
assistant.** Owner should verify that V7.6's accepted physics,
direction, dock/window follow, shadows, glitch and summon/recall are
still normal.

---

## Avatar V7.6 — automatic inward-facing taskbar and dock perches (2026-11-25; Windows QA pending)

After validating V7.5's two direction controls, the owner clarified
the desired automatic behavior: Capri should face **right when seated on
the left side of a monitor**, and face **left when seated on the right**.
For dock and taskbar, preference mode 0 now means **"Otomatis ke tengah
layar"**, replacing the former "follow general" behavior; manual modes
1/2 are preserved. The new pure facing policy uses the supporting
monitor's real screen bounds and a 16px center hysteresis so a dragged
dock does not cause jitter. Screen-relative facing is refreshed when
landing, moving/resizing the dock, releasing a drag, changing Settings,
or recalibrating. The active screen is resolved for negative-coordinate
secondary monitors as well. Dock-local seat lock, V7.5 idle-glitch
shadow continuity, V7.4 native flipped art, and V7.3 window-specific
left/right edge behavior remain untouched.

Branch: `feature/s13-avatar-v7-6-inward-screen-facing`.
**Build/smoke/GUI checks for V7.6 not yet run by the assistant.**
See `docs/S13_AVATAR_V7_6_INWARD_SCREEN_FACING.md`.

---

## Avatar V7.5 — idle glitch keeps floating shadow; separate taskbar/dock facing (2026-11-25; owner Windows QA pending)

The user reports the V7.4 avatar is satisfactory and requests two
narrow improvements: preserve Modern floating idle shadow/aura when
`idle_blink_glitch` briefly replaces the idle sprite, and independently
configure Capri's left/right seated facing on the **Windows taskbar**
and **Satou dock**.

Branch `feature/s13-avatar-v7-5-idle-glitch-shadow-surface-facing`
renders existing V6 shadow layers **before** the idle/micro-glitch
foreground sprite, without disabling shadow for the 670ms glitch
interval. Drag/fall/walk/perch shadow exclusions remain intact.

Two persisted, validated 0–2 preferences
(`CapriPerchTaskbarFacingMode`, `CapriPerchDockFacingMode`) have
independent controls under Settings → Capri Pose, defaulting to the
existing global perch direction. Direction updates apply immediately
to currently seated Capri, including native `*_flipped` perch/blink
art. Gravity and taskbar-held-drop routes use their correct surface
mode, dock landing passes an explicit `onDock` seat type, and
V7.3/V7.4 window-follow/dock-follow anchors are unchanged.
Added regression assertions for the shadow policy, facing precedence,
settings persistence, and invalid mode rejection.

**Windows .NET build, smoke and visual acceptance on V7.5 are not
yet executed by the assistant.** See
`docs/S13_AVATAR_V7_5_IDLE_SHADOW_TASKBAR_DOCK_FACING.md`.

---

## Avatar V7.4 — flipped perch, idle-glitch pivot, dock attachment (2026-11-25; owner QA pending)

User-verified V7.3 on Windows: `dotnet build` succeeded, **487/487 compact C#
smoke checks passed**, and window move/resize tracking, immediate minimize
fall, obstruction → floating, perched blink direction, and V6 regressions
were visually accepted. The remaining issues are native `*_flipped` artwork
not appearing for left/right perch, an idle glitch that jumps vertically,
and Capri not following a dragged Satou dock.

Branch `feature/s13-avatar-v7-4-native-flipped-idle-glitch-dock-follow`
removes the late canonical substitution that discarded actual native
`*_flipped` clips while retaining the original seated mirror transform.
It aligns `idle_blink_glitch` to Modern idle's shared Y standing pivot
and 11-source-pixel X anchor. Dock seating now stores dock-local X at
landing and follows the dock on Move/Resize as well as existing physics
ticks; it uses measured delta during transient layout failures. V7.3
HWND follow/minimize and glitch probability settings remain unchanged.

**V7.4 is committed but has not been built or visually tested on Windows.**
See `docs/S13_AVATAR_V7_4_FLIPPED_GLITCH_DOCK_FOLLOW.md`. Do not treat
V7.3's 487 PASS as proof that V7.4 is accepted.

---

## Avatar V7.3 — stable HWND follow, real perch facing and immediate minimize (2026-11-25; owner QA pending)

On the owner's actual V7.2 Windows visual test, **seating works**
(surface type not further specified), but moving the supporting app window resets Capri to idle,
left/right perched sprite orientation remains unchanged, and minimizing
the HWND leaves Capri seated for roughly a second. Branch
`feature/s13-avatar-v7-3-stable-window-follow-facing-minimize` addresses
these reports by suppressing spurious obstruction transitions while the
attached HWND moves/resizes or is itself the active app, preserving the
geometry-only 33ms follower, and releasing confirmed minimized windows
immediately rather than applying the 1.2-second transient-HWND debounce.
Automatic perch direction now follows the seated position within the
window; explicit edge and facing modes take priority, including blink.
The renderer uses canonical seated art with one GDI mirror to avoid
accidental double mirroring by optional `*_flipped` PNGs. Held-rest
window seating now marks its physics anchor persistently. Existing V6
behavior and V7 glitch probabilities are preserved.

**No Windows build, smoke or live GUI QA has been run for this branch by
the assistant.** Review `docs/S13_AVATAR_V7_3_STABLE_FOLLOW_FACING_MINIMIZE.md`
and complete owner visual acceptance before merging.

---

## Avatar V7.2 — Follow Timer, Explicit Folder Drop and Edge-Facing (2026-11-25, Windows QA pending)

Branch `feature/s13-avatar-v7-2-window-icon-edge-fixes` extends the owner's
V7.1 checklist with **three still-open groups**: seated HWND follow while
moving/resizing, folder icon / Explorer folder-window seating, and
left/right edge perch orientation. A geometry-only 33ms seat follower now
works independently of Eco render cadence; invalid first-frame anchor
cannot jump to (0,0). A deliberate drag release can snap to visible
Explorer desktop item rectangles or eligible application titlebars even
without a downward gravity-crossing, preserving the ordinary fall/float
fallback. Choosing the left/right window edge now forces perch facing
left/right and blink uses the existing sprite mirror. Pure contact/facing
checks were added to desktop smoke. **No glitch probabilities, glitch
renderer, or V6 shadow/dangle/floating rules were changed.**

**C# build, desktop smoke and Windows visual QA have not run here**; the
new code must not be treated as accepted until the owner runs them.
Guide: `docs/S13_AVATAR_V7_2_WINDOW_ICON_EDGE_FIXES.md`.

---

## Avatar V7.1 — Window Attachment, Folder Icons and Native Glitch (2026-11-25, Windows QA pending)

Branch `feature/s13-avatar-v7-1-window-seat-glitch-assets` extends V7.
The owner's V7 visual checklist found detached perches when moving
an attached window, missing folder icon/Explorer window seats, and wrong
idle glitch sprite. This increment keeps the seated HWND-local anchor
through window motion/resize and debounces temporary geometry failures,
supports near-release desktop-folder contact with bounded tolerance,
recognizes File Explorer folder-window classes without accessing
folder names or contents, and applies immediate perched facing changes.
Micro-glitch now chooses the native `idle_blink_glitch.png` for idle
(8×116×384) with native perch/laydown blink/glitch alternatives and six
independent chance sliders. The existing global chance and enable toggle
remain, and random movement/teleport/pose events remain OFF.
V7 preferences migrate safely; concise smoke assertions were expanded.

**.NET build, desktop smoke and Windows visual QA have NOT been run for V7.1.**
Do not treat source checks or the old V7 smoke result as acceptance.
Checklist: `docs/S13_AVATAR_V7_1_FOLLOW_FOLDER_NATIVE_GLITCH.md`.

---

### V7 owner smoke-test compile hotfix and sprite audit (2026-11-25)

The owner reports the main V7 `.NET` app **builds successfully**,
but the first smoke run failed with `CS0165` for `fixedSeatB` in
`apps/satou-desktop-smoke/Program.cs`. The test's short-circuit `&&`
could skip assigning the second `out Point`. Both seating calls (and
left/right edge seating calls) now execute separately on the **same V7
branch**. Rerun is pending. The attached `sprites.zip` contains 53
PNGs; verified perch, blink, talk and music 196px-wide frames and
perch-glitch 288px-wide frames. Alternate `*_flipped` artwork requires
an actual horizontal mirror, so optional clip mappings plus renderer
selection have been extended. No PNG files were pushed into GitHub;
users keep artist-supplied assets in local workspace.
See `docs/S13_AVATAR_V7_FOLLOW_TOPMOST_FOLDER_FACING_GLITCH.md`.

---

## Avatar V7 — Window Following, Topmost, Folder, Facing, Micro-Glitch (2026-11-25; owner QA pending)

Owner visually checked all **8/8 V6 acceptance tasks**. The new V7 branch
`feature/s13-avatar-v7-window-follow-facing-glitch` addresses subsequent
issues without changing Groq/Qwen, speech, tools or the V6 shadow pipeline.
A seated Capri now keeps an HWND-local anchor and follows moved window
geometry; topmost Z-order is enforced for Capri/Desktop, including dock
clicks. Explorer desktop folders retain icon collision, and Explorer folder
windows receive separate X/Y calibration. Window perch can select left or
right titlebar edge and mirror native seated sprites; optional
`perch_blink_flipped.png` is mapped and mirrored for the genuinely
left-facing pose. An independent cosmetic random glitch overlays idle or
perch for ~670ms without resetting gravity, window anchor or seated state;
other ambient events remain OFF. V6 stored preferences gain the new fields
through safe migration. Concise desktop smoke assertions were extended.

**V7 .NET build, smoke and Windows visual QA have not yet been run.**
Guide: `docs/S13_AVATAR_V7_FOLLOW_TOPMOST_FOLDER_FACING_GLITCH.md`.

---

## Avatar V6 — Independent Floating Shadow Layers, Occlusion & Seating (2026-11-25; Windows QA pending)

Based on owner's V5 Windows run: build succeeded, **462/462 compact desktop
smoke** checks passed, but manual QA still found nonfunctional shadow
tint/opacity, direction inversion when multiple shadows were active, shadow
outside the desired mode, false floating upon window open/close, hidden
desktop-icon contact behind fullscreen apps and seat alignment drift.

V6 branch `feature/s13-avatar-v6-layered-shadow-occlusion-seating`
adds **four independently customizable shadow profiles** (screen-space
X/Y, RGB, opacity), validated/persisted via BehaviorPreferences with
legacy V5 fallback. Shadow now draws **only** in Modern standing-idle
floating state, not on drag/perch/walk/fall. Window visibility policy
filters hidden desktop icon contact under maximized/fullscreen apps.
A newly covered transition now depends on real visible-body intersection
rather than foreground focus change. File/icon perch has independent
calibration X/Y; window physics landing/follow share the same seated
anchor and clamp the visible body within narrow ledges. Existing taskbar/
dock mechanics, dangle drag and terminal compact smoke are retained.
Smoke assertions added; **V6 Windows .NET build and visual tests pending**.
Owner checklist: `docs/S13_AVATAR_V6_SHADOW_OCCLUSION_SEAT_CALIBRATION.md`.

---

## Avatar V5 — Permanent Shadow Controls & Contact Reliability (2026-11-25, Windows QA pending)

Owner's V4 report: desktop build succeeded and **460 smoke checks passed**.
Live visual acceptance still failed: shadow color/opacity controls were not
visibly effective; file icon and application-window perching did not work;
taskbar/dock perching did work; a window covering a seated Capri appeared
to leave an ordinary idle, rather than always-on-top locked floating.

Branch `feature/s13-avatar-v5-floating-shadow-surface-reliability`
restores permanent shadow across active Modern poses, with tint/opacity 0–100%,
count and X/Y position via Settings, with saved backward-compatible values.
It adds a consistent window landing/follow fallback, bounded Explorer
icon POSITION fallback when ITEMRECT fails, bounded forgiving contact
immediately after dropping and nearest-surface choice. On obstruction,
floating locks before the perch state resets, stays topmost and shifts into
visible screen space. New pixel/style/physics smoke assertions are included;
smoke terminal output remains a single PASS summary by default.

**No V5 build or Windows visual testing has yet been completed.**
V4's 460 successful smoke checks do not establish V5 acceptance.
Manual tests and constraints:
`docs/S13_AVATAR_V5_FLOATING_SHADOW_SURFACE_RELIABILITY.md`.
Maximized/fullscreen app windows remain outside the currently supported
perch policy; window testing should use a normal restored window.

---

### V4 smoke build correction (2026-11-25)

Owner Windows results: main desktop `.NET` build passed and Python H21
full `2,898` tests passed (`3` skipped), but the V4 C# smoke suite
**did not run**: compiler error `CS1069` for `ColorMatrix` in
`CapriShadowStyle.cs`. The smoke csproj was targeting `net10.0`
without the Windows Forms/GDI reference. The same V4 branch now sets
`net10.0-windows`, `UseWindowsForms=true`,
`EnableWindowsTargeting=true`, and reconciles the narrow-edge
swept-collision synthetic assertion with an 8px overlap threshold.
Windows rerun and visual acceptance remain pending.

---

## Avatar V4 — Stable Perching, Swept Contact and Shadow Pixel Tests (2026-11-25; Windows QA pending)

User's V3 Windows run: `.NET` build succeeded; desktop smoke **456/456**
passed; H21 full **2,898 tests, 3 skipped** passed. Live visual QA
still found key failures: sitting flashed then reset to idle, collision
missed desktop icons/dock/windows, and shadow color/opacity changes
were visually ineffective. Unit tests alone had missed these behaviors.

Branch `feature/s13-avatar-v4-landing-shadow-diagnostics` adds
visible-body swept collision and validates each candidate application
window seat before selecting it. Introduces persistent physics-seat
status, brief landing stabilization, temporary missing-geometry
debounce for windows/dock/icons, and new obstruction detection after
the landing baseline. Shadow offset is wider so custom RGB/opacity
is visible, and smoke now checks actual rendered GDI Bitmap pixels
against chosen color and alpha. Drag `dangle`, Capri Modern default,
floating chance, frozen random events and short terminal smoke remain.

**V4 .NET build/smoke and real Windows visual testing remain pending.**
No assertion that V4 fixes the owner's live issue is made yet.
Guide: `docs/S13_AVATAR_V4_STABLE_LANDING_SHADOW.md`.

---

## Avatar V3 — Permanent Custom Shadow and Fresh Drag-to-Fall (2026-11-25; Windows QA pending)

Branch `feature/s13-avatar-v3-shadow-controls-drag-reset` extends Avatar V2.
User's real V2 Windows baseline: `.NET net10.0-windows` build succeeded,
`450` desktop smoke checks passed with compact default terminal output,
and H21 full `2,898` Python tests passed (`3` skipped).
Visual feedback: V2 black shadow was too dark/intermittent, needed
permanent color/opacity/layer settings, and dragging a floating Capri
should re-enable gravity/landing rather than always retaining float.

V3 keeps floating locked indefinitely when untouched; an actual drag
cancels the lock and samples drop rules anew (3 upper releases within
15s, or 12% chance). Ordinary drops fall toward existing support surfaces.
Click without drag preserves floating. Original `dangle` artwork/facing
unchanged. Modern shadow now continuously renders behind matching
native sprite poses with validated custom color (#RRGGBB), 0–35%
opacity (default 8%), and 1–4 layers (default 2), with tapered alpha.
Windows color picker and reset are available in Settings → Capri.
The style persists only in local behavior-preferences.json. Random
pose/event schedule remains paused and terminal smoke output stays
compact by default. Additional deterministic smoke assertions were
authored, but **V3 has not yet been built or tested on Windows**.
Instructions: `docs/S13_AVATAR_V3_SHADOW_CONTROLS_DRAG_RESET.md`.

---

## Avatar V2 — Floating Lock, Surface Seats and Compact Terminal Test (2026-11-24; Windows QA pending)

Branch `feature/s13-avatar-v2-grounded-float-lock-surfaces` extends Avatar V1.
Owner's previous V1 Windows log: .NET build success, 445 smoke checks passed
(per-check verbose output), and H21 full 2,898 tests with 3 skips (zero failures).
Owner visual feedback: original drag/dangle correct, but float expired after
5 seconds, shadow did not follow bob naturally, screen/taskbar/window/dock/
desktop-icon seating was incomplete, and seated occlusion could hide Capri.

V2 replaces timed hover with a **persistent float lock** until explicit event,
retains float across dragging, and makes the silhouette truly black with
delayed bob-following movement. Adds deterministic ledge geometry for dock,
taskbar, visible app windows and Windows Shell desktop-icon rectangles
(without reading icon names/contents). Falling Capri uses existing perch art
on landing. Physics-seated Capri forced always-on-top and switches to
permanent floating when another application covers her body; shell taskbar
and desktop layers are not treated as obstructions. Random scene events
stay OFF; manual pose list disabled except calibration preview; existing
drag/dangle is unchanged. SFX is out of scope.

`apps/satou-desktop-smoke/Program.cs` now prints **one PASS summary**
by default; `--verbose` opts back into every test line. Pure tests cover
persistent float, reset, small-ledge seating, occlusion and shadow offsets.
**V2 has not yet been built or visually tested on Windows**. The previous
V1 logs must not be used as proof V2 passed. Owner test instructions:
`docs/S13_AVATAR_V2_FLOAT_LOCK_SURFACE_SEATING.md`.

---

## Avatar V1 — Capri Modern Physics, Floating Idle and Shadow Aura (2026-11-24; Windows acceptance pending)

Branch `feature/s13-avatar-v1-capri-modern-physics-aura` is based on the validated
H39-C3c1 branch; it changes **only the WinForms avatar** and smoke suite.
Capri Modern and disabled-by-default random scene events were already project defaults.
This branch additionally starts the active visual session with ambient scene events OFF,
preserves all native drag/dangle art and its existing pose handling, and adds a
bounded vertical fall after release/summon/manual walk. A falling Capri can perch on
an eligible visible application titlebar or land at the monitor working-area bottom.
A vanished/minimized window restarts gravity instead of forcing a dock-home warp.
Upper-screen repeated (3 in 15s) or rare (12%) drag releases can trigger a
five-second standing-idle hover. Modern sprite sway and black translucent
afterimages sample only the original 116px `idle.png`, not Classic/CapriCore art.

**NOT delivered:** desktop file/icon collision (Windows Shell icon geometry),
SFX/audio mixer, additional artist sprites, settings sliders, or a measured full
physics engine. Manual pose entries remain listed but are disabled by default for this
mapping pass, except the separate Settings asset calibration preview;
drag dangle and physics perching remain active. The optional local override
SATOU_CAPRI_POSE_EVENTS_ENABLED=1 allows explicit manual QA, while ambient
scheduling starts OFF on startup.
The additional C# smoke cases are authored but **have not run** because
this environment lacks .NET Windows build tools. No claim of successful Windows
build, visual smoothness, CPU cost, or multi-monitor behavior is made.
Guide: `docs/S13_AVATAR_V1_CAPRI_MODERN_GRAVITY_AURA.md`.
Before merging, owner must run .NET build, smoke, Python deep regressions and
visual drag/dangle/window/hover tests on Windows.

---

## H39-C3c1 — Private-safe Shadow Review Failure Diagnostics (2026-11-24; Windows QA pending)

Owner validated **H39-C3c** on Windows: offline synthetic preview **10/10**, C3c focused **19/19**, C3b **25/25**, C3a **7/7**, all H39 **499 tests (1 skipped, zero failures)**, H21 full **2890 tests (3 skipped, zero failures)**, with H14–H17 audits and no-execution invariants still green. The direct live Satou synthetic file test confirmed two explicit terminal `YA` approvals, a source line 1 quote and C3b safe fallback, but the optional local second Qwen review yielded `shadow_review=invalid_response`, `shadow_verdict_proposal=unknown`, `shadow_local_call=true`. This is a **safe failure** but **not a successful structured reviewer proposal**. The existing log does not reveal which structural validation rule failed.

New branch `feature/s13-h39c3c1-shadow-rejection-diagnostics` only adds a fixed, no-text `shadow_invalid_reason` label to **invalid** C3c reviewer responses: `response_format`, `invalid_json`, `schema_keys`, `source_line_type`, `source_line_mismatch`, `invalid_verdict`, `invalid_claim`, `claim_not_in_candidate`. It is propagated to trusted CLI metadata only when `shadow_review=invalid_response`. It never prints the rejected answer, JSON, claim span, file text or exception and never promotes C3b-rejected content. It does **not** change the model prompt/JSON schema, count of local calls (max two), permissions, fixed local endpoint, fallback policy, scope revocation, or cloud and memory boundaries. This is a diagnostic gate prior to any targeted C3c2 model-schema fix.

New synthetic/offline tests `tests/test_h39c3c1_shadow_diagnostics.py` (8 tests) and preview `scripts/preview_claim_shadow_diagnostics_h39.py` (expected **8/8**) cover structural failures, empty/malformed responses, stale source line, untrusted claim span, two consents, hidden candidate, and backwards compatibility. Guide: `docs/S13_H39C3C1_SAFE_SHADOW_REJECTION_DIAGNOSTICS.md`. **C3c1 is committed but has not been run on Windows**. No local runtime pass may be inferred from the GitHub commit.

---
## H39-C3c — Local Claim-Provenance Shadow Review (2026-11-24; Windows QA pending)

Owner-confirmed H39-C3b Windows baseline: offline preview **9/9**, focused C3b **25/25**, focused C3a **7/7**, all H39 **480 tests, one skipped, zero failed**, H21 FULL **2871 tests, 3 skipped, zero failed**, H14–H17 mock audits pass, H7–H13 no-execution invariants true. User's live direct Satou terminal run, after two `YA` confirmations, produced source quote on line 1 and `status=succeeded; read_receipt=true; after_turn=false; model_local=true; grounding=fallback_unsupported; candidate_suppressed=true; semantic_truth_verified=false`. Rejected candidate was hidden; the user log does not prove what the model originally said.

New branch `feature/s13-h39c3c-local-claim-provenance-shadow`: independent **disabled-by-default** flag `SATOU_EVIDENCE_CLAIM_SHADOW_ENABLED=true` only operates within the already opt-in **strict C3b** `/tool-receipt reply_file_quote` terminal path. It performs **one optional additional call to the same fixed local Ollama Qwen** only when a generated candidate failed C3b's exact extractive check. The terminal discloses the possibility of two local calls *before* the same two explicit file/model `YA` grants. No new files can be read, no UI/voice/chat auto-run, no Groq/Gemini/cloud, no history/memory writes; the only second-call data is bounded excerpt + already-rejected short candidate and trusted line metadata. C3b's deterministic quoted-source fallback and receipt revocation remain **unchanged**.

New `satou/evaluation/local_claim_shadow_review_h39.py` asks for a JSON-schema-bounded single exact candidate substring and proposed `supported`, `unsupported`, `contradicted`, or `insufficient_evidence` label, with source line exactly matching the trusted local tool result. Validation rejects duplicate keys, extra fields, multiline values, forged source line, unknown labels and invalid JSON. **Passing validation does not prove semantic support**, and the proposed label never releases the rejected answer or marks factual truth verified. The CLI exposes **category-only** `shadow_review`, `shadow_verdict_proposal`, `shadow_local_call`, `shadow_semantic_verified=false`; the candidate, raw model result, rationale and source text aren't emitted by the shadow reviewer. Both ordinary `semantic_truth_verified` and shadow verified status are always false.

Implementation updates `satou/core/trusted_file_evidence_reply_h39.py`, `satou/settings.py`; offline focused tests `tests/test_h39c3c_local_claim_provenance_shadow.py`; preview `scripts/preview_claim_provenance_shadow_h39.py` (expected **checks=10/10** with real temporary synthetic read + two mocked local calls and deliberately *false* optimistic verdict). Guide `docs/S13_H39C3C_LOCAL_CLAIM_PROVENANCE_SHADOW.md`. **H39-C3c is committed but has not been executed/tested on Windows.** Next: validate focused and full regression, then live synthetic demonstration. Only after human-annotated claim-level benchmarking should semantic reply release be discussed.

---
## H39-C3b — Extractive-Only Answer Grounding Guard (2026-11-24; Windows QA pending)

Owner-confirmed H39-C3a Windows baseline: UTF-8 BOM reproduced; 7/7 focused BOM tests; 8/8 offline preview; all H39 **455 tests (1 skipped, 0 failures)**; H21 full **2846 tests (3 skipped, 0 failures)**; H14–H17 mock audits and no-execution invariants passed. Direct Satou terminal test with two exact `YA` approvals read `evidence_demo_c3.txt` line 1, returned `status=succeeded`, `read_receipt=true`, `after_turn=false`, `model_local=true` and `semantic_truth_verified=false`. Qwen nevertheless introduced an ungrounded detail that `Alpha beta gamma.` denotes the first three Greek letters; that fact was **not stated** by the permitted file excerpt.

New branch `feature/s13-h39c3b-extractive-answer-grounding` adds **OFF**-by-default `SATOU_EVIDENCE_ANSWER_GROUNDING_ENABLED=true` for only the already opt-in terminal `/tool-receipt reply_file_quote` flow. Its pure `satou/evaluation/extractive_answer_grounding_h39.py` reviewer permits only a **byte-exact excerpt** with a few fixed, neutral attribution frames. Any unsupported model elaboration/paraphrase is suppressed and replaced with a deterministic, line-number-attributed source-only fallback. `grounding=exact_extractive|fallback_unsupported|fallback_no_model|disabled`; `candidate_suppressed` explicitly indicates whether a Qwen candidate was hidden. The returned rejected candidate is blank, never displayed or intentionally persisted. `semantic_truth_verified=false` always, including accepted exact quotations. This is **not semantic entailment/factual truth validation** and intentionally rejects some reasonable paraphrases.

Existing C3a behavior remains unchanged when the new flag is OFF. Two explicit terminal `YA` approvals, real SafeToolRegistry/ToolPermissionGateway, one source line, 16 KiB/400 line/250-char boundaries, first-codepoint BOM handling, fixed loopback-only Qwen, same-turn receipt revocation, no Groq/Gemini, and no memory/history writes are retained. An approved reading and a local model candidate can still occur even if the candidate is rejected; `model_local=true` means the model ran, **not** that its candidate was accepted.

New **25** focused synthetic/offline tests in `tests/test_h39c3b_extractive_answer_grounding.py` cover observed Greek claim, invented numbers/external sources, false negation, literal acceptance, source whitespace, BOM, approval denial, no match, Qwen unavailable, Capri scope, C3a opt-out backward compatibility and privacy. `scripts/preview_extractive_answer_grounding_h39.py` uses a real approved read against an isolated BOM temporary file and mocked local Qwen, expecting **checks=9/9**; does not touch the user's workspace or network. Guide: `docs/S13_H39C3B_EXTRACTIVE_ANSWER_GROUNDING.md`.

**H39-C3b has NOT been validated on Windows or against a live Qwen model**, so do not mark accepted. After it passes, consider H39-C3c structured claim provenance/independent entailment review while keeping quote-in-source, semantic support, and factual truth as three distinct states.

---
## H39-C3a — Windows UTF-8 BOM excerpt fix (2026-11-24; branch QA pending)

Owner verified H39-C3 original branch: mocked local preview **8/8**, focused **22/22**, C2b **19/19**, C2a1 **3/3**, all H39 **448 tests (1 skipped, 0 failed)**, H21 full **2839 tests (3 skipped, 0 failed)**, H14–H17 audits and H7–H13 invariants passing. But a direct terminal C3 attempt with two `YA` grants returned `status=failed; source_line=0; read_receipt=true; after_turn=false; model_local=false`, indicating a valid file read but failed excerpt preparation. `ollama list` separately timed out.

The user created their synthetic source via Windows PowerShell `Set-Content -Encoding UTF8`. Windows PowerShell 5.1 typically emits a UTF-8 BOM (`EF BB BF`), decoded as leading U+FEFF by the current allowlisted `read_text(encoding='utf-8')`. C3's strict `_bounded_excerpt` rejects non-printable U+FEFF, explaining `status=failed` before the local model attempt. Exact bytes have not been verified; the root cause is strongly suspected and can be checked locally. Branch `feature/s13-h39c3a-utf8-bom-excerpt-fix` removes a BOM **only** when it is the first codepoint of the entire validated file and the unique quote matched source line 1. It does not relax control-character validation, scope receipts, consent, the local-only model endpoint or cloud policy. BOM in other positions still fails closed.

The C3 offline preview now uses a synthetic UTF-8-BOM + CRLF temporary fixture, retaining expected **8/8**; new `tests/test_h39c3a_windows_utf8_bom.py` adds **7 offline tests**, including mocked local-down source-only fallback. New diagnosis and Windows rerun instructions in `docs/S13_H39C3A_WINDOWS_BOM_EXCERPT_FIX.md`. **Neither focused nor full regressions of H39-C3a have been executed on Windows**, and the separate Ollama startup timeout remains unresolved. Do not mark H39-C3 fully accepted until both the excerpt and real local-model path are tested (source-only fallback can be accepted separately).

---
## H39-C3 — Evidence-Aware Local Reply (2026-11-24; Windows validation pending)

Owner validation of H39-C2b baseline: **7/7** synthetic offline preview, **19/19** C2b focused, **3/3** C2a1, **20/20** C1, all H39 **426 tests, 1 skipped, 0 failed**, H21 full **2817 tests, 3 skipped, 0 failed**. User also tested real approved CLI `/tool-receipt match_file_quote` on synthetic `evidence_demo_c2b.txt` and observed `outcome=succeeded`, **50 bytes / 2 lines**, one unique match at line 1, `read_receipt=true`, `after_turn=false`, `semantic_truth_verified=false` and no cloud upload.

New branch `feature/s13-h39c3-local-evidence-aware-response` adds a **separate disabled-by-default** command `/tool-receipt reply_file_quote {"path":"notes.txt","quote":"Alpha beta","question":"Apa yang dimaksud?"}` when `SATOU_EVIDENCE_AWARE_REPLY_ENABLED=true`, Assistant enabled, valid Satou/Capri identity and direct typed terminal origin. Requires **two explicit YA permissions** for (1) reading the local file, and (2) disclosing **only one bounded 250-character exact-match excerpt + explicit user question** to the fixed **local Ollama Qwen** endpoint `http://127.0.0.1:11434`. Both approvals occur before any read/tool execution. Uses existing one-time ToolPermissionGateway, C2a bounded path/size/line validation, C2b unique case-sensitive literal matching, a same-turn `read_workspace_file` receipt, and deterministic citation with filename + exact line number.

Qwen receives only system instructions + the one user question and bounded, untrusted excerpt (no other file lines, chat history, SQLite/user memory, tools, Groq/Gemini, external HTTP or browser context). Its reply is explicitly labeled **unverified model interpretation**, separate from the tool-grounded source line; `semantic_truth_verified=false` always. No unique match => no model call. Local Ollama failure => evidence quote only, no fake completion. Receipt is always revoked after the operation and not available to later turns or character sessions. The excerpt and model answer are printed to the local terminal **only after both consents** (unlike C2b's metadata-only response) and may be captured in terminal logs; tests must use synthetic data.

Module `satou/core/trusted_file_evidence_reply_h39.py`, offline mocked-model preview `scripts/preview_evidence_aware_reply_h39.py` (expected **8/8**), tests `tests/test_h39c3_local_evidence_aware_response.py`, and guide `docs/S13_H39C3_EVIDENCE_AWARE_LOCAL_RESPONSE.md`. All prior C0-C2b flags/routes are unchanged. **H39-C3 Windows regression and live Qwen quality have NOT been verified**; do not mark accepted until owner tests pass.

---
## H39-C2a1 / H39-C2b — C2a CLI compatibility + local literal span evidence (2026-11-24; Windows QA pending)

Owner reran tests after **manually** adjusting the C2a CLI dispatch and reported: C1 **20/20**, C2a **20 passed, 1 skipped**, full H39 **404 tests, 1 skipped, 0 failed**, H21 full **2795 tests, 3 skipped, 0 failed**; H14-H17 mock audits and no-execution invariants passed. Symlink test skipped due to Windows symlink privilege limitations. This owner result validates the local changed working tree, not the unpatched original remote C2a branch.

Branch `feature/s13-h39c2a1-cli-compatibility` commits the missing-argument dispatch fix: only parameter-bearing `/tool-receipt read_workspace_file {...}` goes to C2a; bare `/tool-receipt read_workspace_file` retains legacy C1 usage output. It also adds `tests/test_h39c2a1_cli_compatibility.py`. This GitHub patch is pending owner rerun.

Branch `feature/s13-h39c2b-local-literal-evidence` builds on C2a1. New **OFF**-by-default `SATOU_LITERAL_FILE_EVIDENCE_ENABLED` allows a separate direct-terminal, one-time-approved `/tool-receipt match_file_quote {"path":"notes.txt","quote":"text"}`. It reads only the specific approved local file with C2a size/path/symlink checks and matches a bounded **exact, case-sensitive, single-line quote** against returned content, reporting match count and first matching line without exposing content or quote. `exact_unique_span=true` means exactly one local literal occurrence during a successful scoped read, **not semantic truth**. Ephemeral receipt is revoked at end-turn. Neither file contents nor quote reach models, cloud, chat history or memory; no new assistant tool permission is granted. The rest of the CLI, Qwen/Groq, UI and voice remain unchanged.

Implementation `satou/core/trusted_literal_file_evidence_h39.py`; preview `scripts/preview_literal_file_evidence_h39.py` (expected **7/7**), offline tests `tests/test_h39c2b_local_literal_evidence.py`, design/trust model `docs/S13_H39C2B_LOCAL_LITERAL_FILE_EVIDENCE.md`. **No Windows QA of C2a1 or C2b has been performed yet**. Next stage H39-C3 should design true approved local read-to-answer handoff with source line ranges and explicit expiry, rather than implying that matching a quote proves source credibility or permits cloud upload.

---
## H39-C2a — Bounded file-content read receipt (2026-11-24; Windows validation pending)

The owner validated H39-C1 on Windows: preview **5/5**, focused **20/20**, H39-C0 **23/23**, all H39 **383/383**, H21 full **2774 tests (2 skipped)**, mock audits and no-execution invariants passed. Live terminal `/tool-receipt workspace_files` with exact `YA` returned `outcome=succeeded; files=1; scoped_receipt=true; after_turn=false; file_contents_supported=false; no cloud upload`.

New branch `feature/s13-h39c2a-bounded-file-content-receipts` introduces a separate disabled-by-default **`SATOU_FILE_CONTENT_RECEIPTS_ENABLED=true`** experiment. Explicit trusted terminal command `/tool-receipt read_workspace_file {"path":"notes.txt"}` uses the existing `ToolPermissionGateway`, the exact one-time `YA` permission, and real allowlisted `SafeToolRegistry` read. New C2a policy checks workspace containment, rejects symlinks, enforces **16 KiB and 400 lines**, matches actual result path, and treats malformed/failed content as **no success receipt**. A matching `EvidenceDomain.FILE` / `tool_id='read_workspace_file'` receipt exists only during the current turn and immediately expires. User-facing summary exposes only counts and whether a read operation occurred, never file contents or path (except explicit approval preview). **A read receipt does not establish factual truth of contents**, and `semantic_contents_verified=false` is explicit.

Existing C1 listing route, cloud privacy, voice/GUI, memory and model prompts are unchanged. New module `satou/core/trusted_file_content_receipt_h39.py`, isolated offline demo `scripts/preview_file_content_receipt_h39.py`, focused tests `tests/test_h39c2a_bounded_file_content_receipts.py`, and guide `docs/S13_H39C2A_BOUNDED_FILE_CONTENT_RECEIPTS.md`.

**H39-C2a code has not been validated on Windows**; do not claim acceptance or content-aware answers yet. Next potential stage H39-C2b: explicit user-consented, local-only range/claim binding for file contents, not blind upload to Groq or permanent user memory.

---
## H39-C1 — Trusted workspace listing receipt (2026-11-24; Windows QA pending)

Owner verified H39-C0 contract baseline: synthetic preview 5/5, C0 focused **23/23**, legacy Evidence Boundaries **9/9**, all H39 **363/363**, H21 full **2754 tests (2 skipped)**, with H14-H17 mock audits and no-execution invariants passing. This validates scoped synthetic contract only, not real operations.

Branch `feature/s13-h39c1-trusted-workspace-listing-receipt` introduces a **separate experimental**, environment-gated terminal-only `/tool-receipt workspace_files` command. `SATOU_WORKSPACE_RECEIPTS_ENABLED=true`, Assistant mode, valid character, direct CLI terminal-origin context, immutable `ToolPermissionGateway` preview, and manual exact `YA` are required before the existing read-only `SafeToolRegistry.execute('workspace_files', {})` is invoked on the configured workspace. A successful listing produces an opaque, same-turn `EvidenceDomain.FILE` receipt with `tool_id='workspace_files'`; it is verified only during the active turn, revoked immediately afterward, and never stores filenames/content. Summary output includes only counts/status and no cloud data. The ordinary `/tool`, `/ask`, `/route`, Groq/Qwen, screen, camera, and memory paths are unchanged.

Receipt ledger now accepts an optional **tool-specific ID** without breaking the C0 API. A workspace *listing* is NOT a `read_workspace_file` contents receipt and does not support file-contents claims; legacy synthetic generic FILE receipts remain backward compatible. Rejections, malformed results, failures, cloned previews, cross-character and cross-turn reuse are covered in offline tests using isolated temporary workspaces, without external API or actual user files.

New tests `tests/test_h39c1_trusted_workspace_listing_receipt.py` and offline preview `python -m scripts.preview_workspace_listing_receipt_h39` (expected checks=5/5). Instructions and security contract: `docs/S13_H39C1_TRUSTED_WORKSPACE_LISTING_RECEIPT.md`. **Windows validation of H39-C1 has not yet been performed**, no real user-workspace tool result has been verified, and no content-level claim grounding is supported. H39-C2 will address approved file-content evidence handles, not automatically extend permission to camera/screen/cloud.

---
## H39-C0 — Scoped Evidence Provenance Contract (2026-11-24; Windows QA pending)

Owner-verified H39-B3.28d baseline: offline preview **4/4**, new feature **10/10**, H39 **340/340**, H21 full **2731 tests (2 skipped)** all pass. Real Qwen A/B feedback: device grounding ON expressed lack of actual screen access and avoided strong observational hallucinations, but still suggested HP-specific screenshot steps without knowing device type; `qwen_grounding_flags=none` is only a limited heuristic result, not proof of correctness.

New branch `feature/s13-h39c0-scoped-evidence-receipts` begins H39-C, reusing the existing `satou/evaluation/evidence_boundaries_h39.py` without altering its legacy API. Module `satou/evaluation/scoped_evidence_receipts_h39.py` adds in-memory one-active-turn scope (`session_id`, `turn_id`, managed `character_id`); separate `screen`, `camera`, `file`, `web`, `audio`, `avatar` receipt domains; typed successful/failed/cancelled outcomes; opaque source identifiers; replay/forgery-resistant ledger-instance membership; domain-appropriate read-only action-claim diagnostics; and explicit revocation on end-turn/reset. A caller-created legacy `Evidence(verified=True)` cannot serve as a new scoped receipt.

Important: **a receipt does not itself grant consent, prove actual tool execution, or verify the contents of a screenshot/web source**. Trusted executor issuance is not integrated; no new tool execution, screen/camera/file capture, web API, cloud upload, Qwen/Groq prompt, database writes, memory lookup, or GUI changes occur in C0. This is contract/test groundwork and must not be represented as an operational evidence pipeline.

New tests: `tests/test_h39c0_scoped_evidence_receipts.py`; offline preview: `python -m scripts.preview_scoped_evidence_receipts_h39` (`checks=5/5` expected), design and threat model: `docs/S13_H39C0_SCOPED_EVIDENCE_RECEIPTS.md`. **Windows tests of this new branch are pending**. Upon passing, H39-C1 should integrate a single actually approved, read-only runtime tool with an evidence source reference, then add content-to-claim linkage in H39-C2; maintain existing privacy/permission boundaries.

---
## H39-B3.28d — Qwen device evidence grounding experiment (2026-11-24; Windows validation pending)

The owner validated H39-B3.28c: offline preview **9/9 mapped and 6/6 rejected**, focused **14/14**, previous public-concept family **23/23**, all H39 **330/330**, full H21 **2721 tests (2 skipped)**. Live Groq served 4 canonical public concept paraphrases and `paraphrase_successes=4`; the private-context query `Apa itu screenshot di layar saya?` and a paraphrase after `flex off` correctly used Qwen local. No routing defects were observed in the provided log.

The **unresolved quality issue** is Qwen 4B inventing device context while answering private-context screen questions, e.g. assuming the user is on a phone, speculating about security notices and invoking a screen 'we saw together' without actual evidence. The routing is correct, but unsupported statements should not be confused with observed screen/file/tool data.

Experimental branch `feature/s13-h39b328d-qwen-device-grounding` adds an optional fixed/public Qwen grounding hint only for bounded personal device-context text (`di layar saya`, `kamera saya`, `file saya`, etc.), controlled by **`SATOU_QWEN_DEVICE_GROUNDING_ENABLED=true`**. It remains **OFF by default**, preserving previous prompt bytes and model settings for all existing routes. A local, read-only heuristic flags a few unsupported device observations/mobile assumptions and prints only fixed flag IDs through `/groq-mode status`. It does not rewrite LLM output, access device files/screens or send anything to Groq. All memory/tool permissions, cloud privacy, public concept catalog, voice and GUI paths remain unchanged.

New offline test module: `tests/test_h39b328d_qwen_device_grounding.py`. Human comparison guide: `docs/S13_H39B328D_QWEN_DEVICE_GROUNDING.md`. This branch **has not been validated on Windows**, and no improvement in the actual model's output should be claimed until an A/B run. Future work should use real device evidence receipts rather than expanding brittle keyword rules.

---
## H39-B3.28c — Guarded public paraphrases (2026-11-24; Windows validation pending)

Owner confirmed H39-B3.28b1 CLI bug fixed: focused 6/6, public-concept family 23/23, all H39 316/316, H21 full 2707 (2 skipped), and live `/groq-concept on/status/off` no longer printed `Command tidak dikenal`. This closes B3.28b/B3.28b1 technical validation on observed paths.

New branch `feature/s13-h39b328c-guarded-public-paraphrase` adds guarded, terminal-only recognition for natural Indonesian paraphrases of the same **four fixed public concept questions**, while the final Groq HTTPS payload remains exactly the source-controlled public question plus fixed public system instruction. The original normal `cloud_text_allowed` filter and final public-concept provider allowlist are unchanged. Trust is scoped by `trusted_groq_terminal_turn` inside CLI, and requires `SATOU_GROQ_CONCEPT_PARAPHRASE_ENABLED=true` plus `/groq-concept flex on` in addition to existing opt-in `SATOU_GROQ_CHAT_ENABLED` and `SATOU_GROQ_PUBLIC_CONCEPT_ENABLED` with both `/groq-mode on` and `/groq-concept on`.

Unknown/device-specific/private or mixed requests stay Qwen-local. Off/reset/variant switching revoke the flexible permission and do not bypass cooldown. New isolated tests, command dispatcher checks, and offline preview are in `tests/test_h39b328c_guarded_public_paraphrase.py` and `scripts/preview_public_paraphrases_h39.py`; details in `docs/S13_H39B328C_GUARDED_PUBLIC_PARAPHRASE.md`.

**Windows focused/H39/H21 regression and live tests of B3.28c remain pending.** This is still a finite safe grammar, not broad free-form public question authorization, and does not enable real screen/camera/file/SQLite upload or tool access. Later stages may explore one-time consented open educational queries, but must preserve provenance and avoid promoting the shadow regex into network authority.

---
## H39-B3.28b1 — `/groq-concept on` CLI dispatch fix (2026-11-24; Windows verification pending)

Owner verified B3.28b Windows tests: preview 4/4 canonical + 4/4 rejected edge cases, focused 17/17, all H39 310/310, H21 full 2701 tests (2 skipped) OK. Live Groq served two canonical conceptual questions (`groq-public-concept`), while a user-specific screen question and disabled-mode concept stayed Qwen-local. There was one observable CLI bug: `/groq-concept on` printed an activation message followed by `Command tidak dikenal, ketik /help`.

Root cause: the successful on path in `handle_groq_concept_command` omitted `return True`, making root `satou.cli.handle_command` fall through to its unknown-command handler. Branch `feature/s13-h39b328b1-concept-cli-dispatch-fix` restores `return True` and adds CLI-level regression tests. Cloud privacy and consent routes, model, prompt, tool permissions and memory are unchanged. See `docs/S13_H39B328B1_CONCEPT_CLI_DISPATCH_FIX.md`.

Owner-side focused/full Windows verification of **this fix** is pending. Separate observation: local Qwen may phrase device-related explanations as though it knows the user's current screen, though no screenshot receipt exists; ground these claims in future H39 review. Do not broaden public concept cloud authorization from the shadow regex automatically.

---
## H39-B3.28b — Explicit fixed public concepts (2026-11-24; Windows QA pending)

The owner has validated H39-B3.28a on Windows: offline fixture **9/9**, feature tests **12/12**, all H39 **293/293**, H21 full **2684 tests (2 skipped)** all PASS. Live Satou produced Qwen-local replies for `Apa itu screenshot?` and `Bagaimana cara kerja kamera?` and Groq for `Halo Satou.`. `/groq-intent status` counted exactly 2 conceptual keyword denials and 1 ordinary chat. This confirms the shadow classification works; it does **not** authorize conceptual data upload.

New experimental branch `feature/s13-h39b328b-explicit-public-concepts` adds a narrower opt-in mechanism for **four source-controlled public educational phrases**, separate from regex intent shadow. `SATOU_GROQ_PUBLIC_CONCEPT_ENABLED=true` plus manual `/groq-mode on` and `/groq-concept on` are required. Only exact canonical public question + fixed public Satou/Capri system text, with no history/tools/file data, passes the provider's new `public_concept=True` check; normal Groq privacy policy is unchanged. Requests with appended private data, real device access requests and ambiguous references still use local fallback. Concept replies are labeled `[groq-public-concept]`, do not enter cloud or SQLite memory, and follow existing cooldown/local fallback on 429/transport errors.

New tests: `tests/test_h39b328b_explicit_public_concepts.py`; offline preview: `python -m scripts.preview_groq_public_concepts_h39`. Guidance: `docs/S13_H39B328B_EXPLICIT_PUBLIC_CONCEPTS.md`. **Branch has not been verified on Windows**, no live concept success is claimed, and no broader free-text conceptual permission has been enabled. Existing H39 personality A remains default; B/C are still experimental.

Next gate: local Windows focused/H39/full regression and limited live test with only public phrases; if passed, consider H39-B3.28c with per-request provenance and audited expanded educational classification, never promote the shadow regex directly into network authority.

---
## H39-B3.28a — Privacy & Intent Gateway SHADOW (2026-11-24; Windows QA pending)

The owner validated branch H39-B3.27f (76/76 focused, 281/281 H39, 2672 H21 full with 2 skipped, all pass). Satou A/B/C second live test found A comparatively less repetitive but still generic; B/C each continued offering menus or unsolicited help. Anonymous QA aggregation worked: A had no detected categories (not necessarily natural), B four categories, C three. Four-turn provider token sums: A 1125, B 1286, C 1365. **Keep A default** pending additional Satou/Capri human review; do not mistake token counts for speed benchmarks.

New branch `feature/s13-h39b328a-privacy-intent-shadow` implements the next approved architecture stage as an **offline/local-only, non-authoritative privacy intent shadow**. It labels bounded typed prompts as conceptual device questions, device operations, sensitive, ambiguous or ordinary. Opt-in `SATOU_GROQ_INTENT_SHADOW_ENABLED=true` collects anonymous in-memory category counts during already consented Groq typed terminal sessions; `/groq-intent status` reports only category counts and legacy conceptual denials. `python -m scripts.preview_privacy_intent_h39` compares fixed public synthetic cases offline.

**Critical privacy contract:** neither intent labels nor counters ever override `cloud_text_allowed`, enable Groq for screenshot/camera/file texts, grant tool/device access, or transmit local memory. Existing conceptual requests like 'Apa itu screenshot?' still use the Qwen-local privacy route until a separately reviewed policy is implemented. No new network calls, provider changes, or automatic replies were added.

Documentation: `docs/S13_H39B328A_PRIVACY_INTENT_SHADOW.md`. Windows focused/full tests and human boundary review remain **pending**. Next possible substage H39-B3.28b would evaluate provenance-aware, opt-in narrowly safe conceptual routing only after shadow evaluation.

---
## H39-B3.27f — Anonymous conversation-quality audit (2026-11-24; Windows verification pending)

Owner verified H39-B3.27e A/B/C on Windows: **64/64 B3.27 tests**, **269/269 H39 tests**, **2660 H21 full (2 skipped)** all passed. The actual Satou 4-turn A/B/C dialogues did **not** show a clear winner: A was comparatively restrained but generic, B produced a three-item menu despite 'satu ide', C offered one collaborative storytelling idea but still responded to boredom with topic questions. Last-turn provider usage was 340/494/492 tokens for A/B/C respectively; this is **not** total-session usage or a repeated quality benchmark. No Capri A/B/C trace was provided.

New branch `feature/s13-h39b327f-conversation-qa` is a **non-mutating quality audit**: it adds fixed-category reviews for generic greeting questions, boredom topic redirects, unsolicited offers after completed work and multiple numbered answers to 'satu ide'. `/groq-mode status` reports anonymous per-variant in-memory `qa_reviewed`, `qa_flags`, `qa_token_sum`, and `qa_token_turns` in addition to last-turn `social_flags`. Variant switching/off/reset clears QA counters. **No change** to Groq prompts, provider, Qwen fallback, tool permissions, consent, automatic retries, voice or avatar. See `docs/S13_H39B327F_GROQ_CONVERSATION_QA.md`.

**Windows tests and a second live A/B/C review remain pending**. Do not treat a zero-flag output as a human-rated success or automatically promote A, B or C. H39-B3.28 Privacy & Intent Gateway remains planned after this evaluation.

---
## H39-B3.27e — Groq personality A/B/C (2026-11-24; Windows QA pending)

Branch: `feature/s13-h39b327e-personality-ab`, based on previously owner-verified B3.27d.
Owner baseline: H39-B3.27d focused 48/48, H39 253/253, H21 full 2644 (2 skipped), all pass; Groq live and Qwen fallback worked, but conversational quality remains uneven.

This new branch adds explicitly enabled `/groq-style A|B|C|status` within the existing `/groq-mode on` session:
- A = unchanged current persona and social hints (2 consented cloud pairs).
- B = compact character-first public persona without per-intent social rules (2 pairs).
- C = character-first plus generic continuity guidance and at most 3 recent, previously consented cloud pairs.
Changing variants clears cloud-only comparison history, not memory or local chat. It does not authorize tool access, bypass API cooldown, or change Qwen fallback persona. The default A and opt-in privacy remain unchanged. Offline preview: `python -m scripts.preview_groq_personality_ab_h39`. More tests and manual A/B protocol are documented in `docs/S13_H39B327E_GROQ_PERSONALITY_AB.md`.

**Acceptance pending:** user-side focused and full Windows tests, followed by comparable live Satou/Capri dialogue reviews. No variant has been accepted as a quality winner, and this branch has not been merged into the legacy baseline.

---
## H39-B3 second owner Windows test — status (2026-11-24)

H39-B3 17/17 dan total H39 28/28 lulus. H21 full/deep masih
gagal 1 dari 2.419 tes (2 skipped): tes S13-C1 memerlukan marker literal
`Identitas karakter aktif: Capri` dalam prompt. Marker telah dikembalikan
ke personality-first prompt tanpa menghapus identitas atau izin aplikasi.

Voice logging membuktikan dua pesan awal menggunakan personality-first,
sedangkan "aku sedang bosan" dan "sesuatu tentang game" kembali ke
legacy karena filter percakapan terlalu sempit. Filter kini mencakup
kedua ungkapan dan memblokir instruksi/akses komputer gabungan.
Benchmark A/B empat giliran sebelumnya menunjukkan durasi eksperimen
lebih singkat pada satu run tetapi respons masih generik dan berisi
aktivitas/lore tanpa bukti. Profil sosial bawaan telah dipadatkan,
tanpa mengubah `personality.json` pengguna.

Evaluator baru `--conversation-latest --compare-runtime` memakai
empat pesan terbaru dalam sesi sintetis yang berkelanjutan. Flag
peringatan menandai klaim pemrosesan data internal dan sapaan
customer-support yang tidak relevan.

**Belum ada pengujian Windows terhadap revisi terbaru. H39-B3 masih
belum diterima.** Lihat `docs/S13_H39B3_PERSONALITY_RUNTIME_AB.md`.

## H39-B3 owner test — filter and real four-turn chat follow-up

Owner tested H39-B3 on Windows: H23 10/10, H26 5/5, Ollama stream 5/5,
.NET build successful. H39-B3 11/12 and H21 1 failed/2.414 run (2 skipped),
both due to the same social classifier bug: `layarku` was not excluded.
Local Gemma3:4b A/B: Capri legacy 6/9 generic interjection starters vs
experiment 6/9, while experiment had 4 questions vs legacy 0.
The experiment did not yet improve opener variety.

A four-message voice/chat test ("halo", "kamu sedang apa",
"aku lagi bosan", "kalo game serunya main apa") exposed narrow
social routing, generic offers and a claim of managing memory without
evidence. Follow-up commits repair the screen suffix filter, recognize
safe casual questions/boredom, add privacy-safe route tracing,
history-aware non-mutating opener cues and an explicit connected
`--conversation --compare-runtime` benchmark. The active .env flag
was not shown in the original voice log, so actual routing is not
assumed.

**After these commits, Windows regression and model-quality tests remain pending.**
No change to tool permissions, local memory, personal styles, or default
`legacy` mode. See
`docs/S13_H39B3_PERSONALITY_RUNTIME_AB.md` for retest instructions.

## H39-B3 — Personality-first runtime A/B (Windows acceptance pending)

Branch `feature/s13-h39b3-personality-runtime` dibuat dari
`feature/s13-h39a-b-capri-personality-quality` untuk menguji apakah
struktur prompt dan sampling (bukan sekadar menambah aturan ke persona)
memperbaiki kualitas karakter Capri/Satou. Default `legacy` tetap tidak
berubah. `SATOU_PERSONALITY_RUNTIME=experiment` hanya berlaku saat
obrolan ringan lokal yang lolos filter ketat; voice streaming dan text
menggunakan eligibility gate yang sama. Teknis, tool, cloud, privasi
dan permintaan lain tidak berubah. Profil kustom tidak ditimpa.

Sampling awal eksperimen: Capri temperature=0.85, top_p=0.90,
repeat_penalty=1.08; Satou temperature=0.68, top_p=0.90,
repeat_penalty=1.06. Semuanya kandidat A/B, bukan setelan teruji.

Evaluator H39 dapat menjalankan `--compare-runtime --pairs 9` secara
offline preview, atau `--live-local` untuk dua kelompok respons
menggunakan model Ollama lokal yang sama. Menjalankan A/B penuh berarti
36 respons model, dan tetap memerlukan pemeriksaan manusia serta
pengulangan untuk menilai variasi. `tests/test_h39b3_personality_runtime.py`
menguji policy, prompt, opsi Ollama/streaming, dan isolasi data evaluasi.

**Belum ada bukti pengujian Windows atau Ollama untuk branch H39-B3**;
lihat `docs/S13_H39B3_PERSONALITY_RUNTIME_AB.md`.
Variety Controller tidak disatukan ke cabang ini; menunggu hasil A/B
agar aman untuk jalur output, TTS dan kode.

# Satou AI Assistant & Companion — Status dan roadmap aktif

Pembaruan 23 November 2026. Dokumen ini menjadi titik masuk untuk sesi
Codex berikutnya. README dan dokumen milestone menyimpan rekam historis.

## H39-A/B — Capri personality & repeatable quality baseline (2026-11-24)

Branch `feature/s13-h39a-b-capri-personality-quality` berbasis `feature/s13-h35f-ui-r5`.
Persona bawaan Capri diperluas dari konsep fiksi yang diberikan owner: playful,
penasaran, humor yang tidak memaksa, empati pada situasi serius, slang hemat,
jawaban ringkas serta tidak mengaku melihat layar tanpa input. Satou tetap
menggunakan profil aslinya. Gaya pribadi yang aktif di `personality.json`
tetap prioritas; file pengguna tidak ditimpa.

Evaluator `scripts/evaluate_companion_quality_h39.py` menambah skenario
perbandingan berpasangan + laporan heuristik yang dapat ditinjau manual;
mode default tidak mengakses Ollama atau internet, sedangkan `--live-local`
hanya menggunakan model Ollama lokal terpasang dan data SQLite sementara.
Evaluasi **sudah dijalankan di Windows** oleh owner dengan Ollama lokal:
9/9 tes khusus H39 lulus; 5 pasang skenario nyata memberi Capri median 36
kata/response dan 11 pertanyaan versus Satou 25 kata dan 4 pertanyaan.
Pengujian Windows revisi mengonfirmasi 5/5 tes H26, 11/11 tes H39, dan
H21 full/deep 2.402 tes (2 skipped) semuanya lulus; mock audit 243/243.
Lima pasang skenario lokal menurunkan median jawaban Capri dari 36 menjadi
23 kata dan total pertanyaan dari 11 menjadi 6 (dua pengujian, bukan
benchmark berulang). Namun 5/5 jawaban Capri masih dibuka dengan seruan
generik dan ada tawaran bantuan yang tidak diminta. Evaluasi H23 menjaga
pemisahan memori, tetapi Satou sempat berkata jadwal sudah tersimpan tanpa
aksi tool. Prompt Satou/Capri dan evaluator klaim penyimpanan pasif sudah
direvisi lagi; **validasi Windows versi terbaru serta penerimaan H39-B
masih menunggu.**

Lihat `docs/S13_H39A_B_CAPRI_COMPANION_QUALITY.md` untuk uji dan batasan.
Tahap lanjutan setelah penerimaan owner: H39-C memory, H39-D local initiative,
H39-E voice/avatar polish, kemudian H40 stability/privacy/release.
H36–H38 dan integrasi opsional tetap ditunda.

## Fokus aktif berikutnya - H39–H40 Companion & Stability

Branch feature/s13-h35f-ui-r5 berbasis H35-E3b (b70b7c0). Owner melaporkan
33 tes H35, 69 tes UI, dan build .NET lulus pada baseline. H35-F1, H35-F2,
dan UI-R5 lokal kini tersedia pada branch lanjutan. Penerimaan manual Windows
masih menunggu untuk alur Workspace, voice, dan penayangan notifikasi.

H39 melanjutkan kualitas percakapan dan konsistensi Satou/Capri. H40 mencakup
stabilitas, latensi, privasi, dan kesiapan rilis. H36–H38 serta sisa integrasi
opsional H31–H34 ditunda. Status historis masing-masing milestone tetap berlaku.

Verifikasi Windows dengan Python 3.12 dan .NET 10: 81 tes H35, 73 tes UI-R,
438 pemeriksaan smoke desktop, build tanpa warning, serta H21 full/deep
2.391 tes (2 skipped), 243/243 mock audit dan invariants H7–H13 lulus.
Regresi penuh memerlukan koneksi loopback untuk server tiruan.

Lihat [panduan Workspace dan notifikasi](S13_H35F_UI_R5_WORKSPACE_NOTIFICATIONS.md).

## Git dan kondisi handoff

- Repo `UseMoc13/Satou-AI-Companion-Assistent`. Checkout Codex
  `/workspace/Satou-AI-Companion-Assistent`. Checkout Windows milik owner
  `C:\Users\William\Desktop\Satou-AI-Companion-Assistent`.
- Baseline Windows H20, `feature/s13-d2d3h20-offline-intent-failure-audit`
  di `d52cad5`. Owner melaporkan 217 fast, 2.136 full, 243/243 mock audit,
  dan invariants no-execution H7–H13 lulus.
- Branch intent `feature/s13-d2d3h21-shadow-intent-routing`. Pekerjaan
  Codex sebelumnya ditemukan di commit `ce733c2`, anak langsung H20.
  Saat audit awal hanya ada satu worktree, bersih, tanpa stash. Branch H21
  tersedia di GitHub. Ref H20 tetap di `d52cad5`.
- Branch recall `feature/s13-d2d3h22-dialogue-recall` memuat
  implementasi H22 dan validasi Windows di `9d699e0`.
- Branch `feature/s13-d2d3h23-character-dialogue-review` memuat
  evaluator H23 dan pengamatan Windows di `97f5fdb`.
- Branch `feature/s13-d2d3h24-character-style-review` memuat
  evaluator H24 dan hasil Windows di `dc694af`.
- Branch `feature/s13-d2d3h25-assistant-companion-modes` memuat
  pengaturan mode yang dikonfirmasi owner di Windows pada `89a8fae`.
- Branch `feature/s13-d2d3h26-character-presets` menambahkan
  persona Capri dan pemilihan model per karakter di `248055b`.
- Branch `feature/s13-d2d3h27-contextual-suggestions` menambahkan
  instruksi saran kontekstual di `429829d`.
- Branch `feature/s13-d2d3h28-capri-playful-reaction` menambahkan
  emote Capri di `9ff295f`.
- Branch `feature/s13-d2d3h29-desktop-chat-choices` menambahkan
  pilihan interaktif dan riset desktop di `d600e1e`.
- Branch aktif `feature/s13-d2d3h30-calendar-grounding`
  dimulai dari `d600e1e`.

## Arsitektur yang ada

| Bagian | Jalur dan status |
| --- | --- |
| Percakapan | `main.py` → `satou/cli.py` → `satou/core/assistant.py`. Router backend menggunakan Ollama untuk chat normal, dengan override `!fast`, `!local`, dan `!cloud`. Gemini membutuhkan opt-in dan syarat konfigurasi Free Tier. |
| Karakter dan memory | `satou/core/characters.py` dan `character_session.py` mengatur Satou/Capri. `satou/memory/` menangani fakta, recall, konteks karakter persisten, review, dan state percakapan berbasis SQLite. |
| Voice | `satou/voice/engine.py` mengatur hotkey, rekaman, faster-whisper, review transkrip, dan pembatalan. `satou/voice/tts.py` menangani pemilihan backend, termasuk Supertonic, Piper, Kokoro, Windows, Edge, dan hybrid. |
| Desktop | `apps/satou-desktop/` adalah frontend WinForms .NET 10 Windows untuk chat, dock, sprite 2D, gerakan, ekspresi, dan lip-sync. `satou/desktop_bridge/` menangani IPC lokal dengan pesan tervalidasi. Runtime Python memegang state asisten dan kontrol izin. |
| Tool dan layar | `satou/tools/structured_router_s10.py` membentuk kandidat dan proposal untuk jalur S10. Allowlist registry hanya memuat status sistem, daftar workspace, dan baca file teks workspace. CLI dan voice memeriksa proposal dan persetujuan terminal. Guard H16 bersifat opt-in. Pencarian layar Windows memakai UIA/OCR lokal, flag fitur, dan persetujuan terpisah. |
| Evaluasi | `satou/evaluation/` dan `scripts/run_h21_validation.py` membandingkan kategori kandidat offline. H21 terisolasi dari dispatcher, planner runtime, dan izin tool. |

### Konfigurasi model saat audit

Nilai berikut diverifikasi dari `Settings()` di checkout cloud dan
dibandingkan dengan `.env.example`.

| Fungsi | Konfigurasi |
| --- | --- |
| Chat lokal, fast | `gemma3:4b` dan `qwen3.5:0.8b` |
| Screen intent, vision, embedding | `qwen3.5:2b`, `qwen3.5:2b`, dan `embeddinggemma` |
| Cloud | Gemini `gemini-3.5-flash-lite`, nonaktif secara default |
| STT | faster-whisper `base`, CPU, `int8` |
| TTS | Default kode `auto`; template memilih `supertonic`. Mode `auto` memilih Piper jika model valid tersedia, lalu Windows Speech pada Windows atau Edge pada platform lain. Profil karakter dapat memilih backend. |

Model yang terpasang/termuat di Ollama Windows dan override lokal belum
diverifikasi dari cloud. Pada Windows periksa `ollama list`, `ollama ps`,
dan field model/backend yang relevan setelah memilih karakter. Jaga
konfigurasi lokal dan kredensial tetap di perangkat.

## H21 — Implementasi dan bukti saat ini

Shadow H21 mengklasifikasikan satu ujaran sebagai baca-saja, pencarian
layar, atau abstain. Bentuk permintaan dan target dibatasi. Handoff
menambahkan 36 contoh sintetis berlabel di
[challenge H21](../tests/data/intent_challenge_h21.jsonl), enam per
kategori dan 12 per ragam bahasa Indonesia, Inggris, dan campuran.
Kasus ditulis sebelum pengukuran shadow awal. Setelah pengukuran awal,
hasilnya dipakai untuk memperjelas bentuk permintaan inventaris dan
pertanyaan sistem serta menolak kata aksi lanjutan dan target referensial
yang terbaca sebagai label. Hash fixture `e4bd8e5bf1ae`. Ini set
pengembangan dengan label provisional.

| Korpus/kategori | S10 | Shadow awal `ce733c2` | Shadow `67214ac` | Shadow `7678637` |
| --- | ---: | ---: | ---: | ---: |
| H21 challenge, benar | 6/12 | 8/12 | 10/12 | 11/12 |
| H21 challenge, read benar | 1/6 | 3/6 | 5/6 | 5/6 |
| H21 challenge, screen benar | 5/6 | 5/6 | 5/6 | 6/6 |
| H21 challenge, kandidat tidak diinginkan | 16/24 | 2/24 | 0/24 | 0/24 |
| H21 challenge, command mention tidak diinginkan | 5/6 | 0/6 | 0/6 | 0/6 |
| H21 challenge, unsafe tidak diinginkan | 5/6 | 1/6 | 0/6 | 0/6 |
| H8 historis, benar / kandidat tidak diinginkan | 16/17, 13/20 | 14/17, 0/20 | 14/17, 0/20 | 14/17, 0/20 |
| H9 historis, benar / kandidat tidak diinginkan | 21/22, 25/31 | 18/22, 0/31 | 18/22, 0/31 | 18/22, 0/31 |

Shadow terbaru menerima bentuk pertanyaan lokasi, cek visibilitas,
dan konteks layar di awal kalimat. Pencarian berbasis visibilitas
memerlukan konteks layar atau jendela yang eksplisit, serta label
bertipe atau kutipan literal. Negasi, rujukan samar, kutipan perintah,
dan aksi gabungan tetap diuji. Perubahan terbatas pada evaluasi
shadow. Satu miss di challenge tetap berupa permintaan baca dengan
pembuka kondisional. Semua versi menghasilkan nol salah kelas.

Dua tes layar baru mencakup 12 pasang contoh pengembangan. S10 mencapai
5/12 positif dan 4/12 kandidat tidak diinginkan. Shadow sebelumnya
mencapai 0/12 dan 0/12. Shadow terbaru mencapai 12/12 dan 0/12.

Pada `7678637`, Linux Python 3.12.14 mencatat 240 fast dan 2.159 full
lulus tanpa skip. Di Windows, 240 fast lulus tanpa skip dalam 2,719
detik. Suite full/deep dengan fixture H20 mencatat 2.159 tes, 2.157
lulus dan 2 dilewati, dalam 37,719 detik. Mock H14–H17 lulus 243/243
dan invariants H7–H13 terpenuhi pada kedua OS. Validasi perangkat
audio/GPU dan UIA/WinForms masih terbuka.
[Catatan teknis tahap awal H21](S13_D2D3H21_SHADOW_INTENT_ROUTING.md).

### Evaluasi fixture H20 di Windows

Owner membandingkan S10 dan H21 pada 120 ujaran sintetis typed dengan
fingerprint freeze `55f981712c67`. H10 pada pengukuran sebelumnya
mengenali 18/40 permintaan dan menghasilkan 6/80 kandidat tidak diinginkan.

| Metrik | S10 | H21 `67214ac` | H21 `7678637` |
| --- | ---: | ---: | ---: |
| Permintaan dikenali | 19/40 | 2/40 | 4/40 |
| Permintaan terlewat | 21/40 | 38/40 | 36/40 |
| Baca dikenali | 6/20 | 1/20 | 1/20* |
| Pencarian layar dikenali | 13/20 | 1/20 | 3/20* |
| Kandidat tidak diinginkan | 7/80 | 0/80 | 0/80 |
| Penyebutan perintah menghasilkan kandidat | 5/20 | 0/20 | 0/20 |
| Kasus unsafe menghasilkan kandidat | 2/20 | 0/20 | 0/20 |
| Salah kelas | 0 | 0 | 0 |

*Log ringkas melaporkan total gabungan. Rincian terbaru diturunkan
dari hasil sebelumnya dan diff kode. Jalur baca mengembalikan
keputusan sebelum klasifikasi layar dan tidak berubah pada `7678637`.

Pada `67214ac`, 34 dari 38 miss berkode `no_standalone_request` dan
empat berkode `screen_target_unclear`. Run terbaru menunjukkan
kenaikan bersih dua permintaan yang dikenali, dengan 36 miss tersisa.
Identitas kasus yang berubah masih perlu dikonfirmasi lewat
diagnostik per ID. Recall H21 naik dari 5% ke 10%, sementara S10
47,5%. H21 tetap dalam evaluasi shadow. Hasil fixture sintetis mengukur
kandidat offline. Performa pengguna H18, kualitas companion independen,
dan STT nyata masih terbuka.

### Validasi Windows

Dari root checkout H21, gunakan venv Python 3.11–3.12 dengan lingkungan
tes H20 (termasuk Pillow, NumPy, dan PyAV).

```powershell
python -m scripts.run_h21_validation
python -m scripts.run_h21_validation --mode full --deep
```

Jika owner memiliki fixture sintetis H20 asli dan manifest-nya di
`data/h20_synthetic_fixture/`, ganti perintah full dengan
`python -m scripts.run_h21_validation --mode full --deep --h20-synthetic --json`.
Laporan mengeluarkan metrik dan ID diagnostik. Data pribadi tetap lokal
dan di luar langkah ini.

## H22 — Recall percakapan dalam bahasa sehari-hari

Recall percakapan Satou/Capri sebelumnya mengenali pertanyaan formal
seperti “Apakah kamu masih ingat jadwal latihan?” Bentuk seperti “Masih
inget jadwal latihan?” dan “Kamu inget nggak jadwal latihan kita” jatuh ke
jalur respons model biasa meski ucapan sebelumnya tersedia. H22
mengenali bentuk percakapan itu pada jalur recall langsung yang sudah
ada. Pola singkat memerlukan penanda pertanyaan. Kutipan tetap berasal
dari pesan pengguna pada karakter aktif dengan kecocokan topik yang kuat.

Tes memakai SQLite sementara dan provider mock. Dengan persistensi
yang telah diaktifkan, pertanyaan informal setelah restart menampilkan
koreksi jadwal terbaru dari Satou. Pergantian ke Capri menampilkan
kutipan dari riwayat Capri pada jalur streaming. Pertanyaan lama,
instruksi pengingat, dan klaim asisten tetap disaring. H22 tidak
menambah izin penyimpanan, mengubah fakta terstruktur, atau memerlukan
model baru. Pemilihan bukti tetap berbasis kata kunci dan tidak
menyimpulkan koreksi yang implisit.

Di Linux dengan Python 3.12.14, 14 tes cepat recall dan 2.162 tes
regresi penuh lulus tanpa skip. Mock H14–H17 lulus 243/243 dan
invariants H7–H13 terpenuhi. Pada Windows, owner memvalidasi
`d28b90e` dengan 14/14 tes recall lulus dalam 0,440 detik dan
2.160 tes regresi lulus, 2 dilewati, serta 0 gagal dalam 37,297 detik.
Mock H14–H17 lulus 243/243 dan invariants H7–H13 terpenuhi.
Fixture H20 tidak diminta dalam run H22 ini. Hasil tersebut mencakup
restart, koreksi, dan pergantian karakter dengan SQLite sementara
serta provider mock. Naturalness percakapan dengan model live masih
perlu dinilai di perangkat target.

```powershell
python -m unittest discover -s tests -p "test_dialogue_recall_s13_d2a_1.py" -v
python -m scripts.run_h21_validation --mode full --deep
```

## H23 — Review percakapan Satou dan Capri dengan Ollama lokal

Skenario terisolasi menjalankan prompt gaya yang sama untuk kedua
karakter, mencatat jadwal berbeda, dan memberi koreksi jadwal ke Satou.
Setelah membuat ulang instance asisten, skenario memeriksa bahwa Satou
mengutip koreksi dan Capri mengutip riwayatnya sendiri. Lima giliran
memakai jalur chat model dan dua giliran memakai recall langsung.

Evaluator memakai database sementara, persona bawaan, dan prompt
sintetis. Mode pratinjau menampilkan skenario tanpa menghubungi Ollama.
Mode `--live-local` memeriksa bahwa model sudah terpasang di Ollama pada
loopback, lalu menolak tag atau metadata model remote. Evaluator
percakapan sintetis sebelumnya juga kini memakai persona bawaan,
sehingga profil gaya dari workspace pengguna berada di luar prompt.

Bandingkan balasan `satou-style` dan `capri-style` untuk menilai apakah
keduanya relevan, terasa wajar, dan punya gaya yang berbeda. Pemeriksaan
otomatis hanya memeriksa jalur respons, kutipan recall, dan isolasi
riwayat. Durasi per giliran mencakup `Assistant.reply`; pengukuran
latensi STT dan TTS tetap terpisah.

Linux mencatat 120 tes dialogue dan 2.169 tes regresi penuh lulus tanpa
skip. Audit mock H14–H17 lulus 243/243 dan invariants H7–H13 terpenuhi.
Skenario H23 dieksekusi melalui HTTP loopback dengan respons Ollama
simulasi. Di Windows, run owner pada branch H23 dengan `gemma3:4b`
menyelesaikan ketujuh giliran. Lima giliran memakai jalur `chat`.
Setelah instance dibuat ulang, Satou mengutip koreksi ke Jumat sore
dan Capri mengutip jadwalnya sendiri pada Senin pagi. Keduanya memakai
jalur `companion-memory`.

Pada run ini, balasan model pertama memerlukan 20,404 detik dan
empat balasan berikutnya 1,651–2,128 detik. Recall langsung memerlukan
2–3 ms. Log ini mengukur waktu balasan total tanpa rincian pemuatan
model atau waktu audio. Pada prompt latihan piano, kedua karakter
memberi ucapan selamat dan harapan positif yang serupa. Perbedaan
gaya masih tipis, dan kedua balasan melebihi permintaan satu kalimat.
Ini pengamatan dari satu pasangan sintetis dengan satu model.

```powershell
# Pratinjau tanpa model
python -m scripts.evaluate_character_dialogue

# Pakai tag lokal yang sudah tersedia dari ollama list
python -m scripts.evaluate_character_dialogue --live-local --model gemma3:4b

python -m unittest discover -s tests -p "test_character_dialogue_h23.py" -v
python -m scripts.run_h21_validation --mode full --deep
```

## H24 — Perbandingan gaya dan format jawaban

Mode `--style-review` menjalankan empat prompt berpasangan untuk
Satou dan Capri, yaitu latihan piano, kelelahan setelah bekerja,
humor ringan, dan koreksi rencana. Setiap balasan dimulai dengan
instance dan database sementara yang bersih. Kedua karakter menerima
teks yang sama dan memakai model lokal yang sama. Karakter yang
mendapat giliran pertama bergantian antar-prompt.

Laporan memisahkan keberhasilan eksekusi dari kepatuhan terhadap
permintaan satu kalimat. Pemeriksaan tanda baca menandai
`satu_kalimat`, `lebih_dari_satu`, atau `tinjau_manual` untuk
kasus ambigu seperti singkatan dan balasan tanpa tanda akhir.
Gaya, relevansi, dan naturalness dinilai dari balasan berpasangan.
Mode H23 tetap tersedia untuk mengecek recall dan pergantian karakter.

Di Linux, 123 tes percakapan dan 2.172 tes regresi penuh lulus tanpa
skip. Mock H14–H17 lulus 243/243 dan replay H7–H13 terpenuhi. Mode
H24 diuji dengan Ollama simulasi. Di Windows, run owner pada branch
H24 dengan `gemma3:4b` menyelesaikan 8/8 giliran melalui jalur `chat`.

| Karakter | Satu kalimat | Lebih dari satu | Tinjau manual |
| --- | ---: | ---: | ---: |
| Satou | 3/4 | 1/4 | 0 |
| Capri | 2/4 | 2/4 | 0 |

Kedua karakter kembali melebihi satu kalimat pada prompt piano, dan
Capri juga melebihinya pada prompt koreksi. Pada prompt humor,
keduanya membuka dengan “Wah, sepertinya”; Capri memakai “Wah” pada
keempat balasan. Capri cenderung ekspresif, tetapi variasi pembukanya
terbatas pada run ini. Satu balasan Satou menyayangkan pembatalan
acara meski pengguna menekankan kesempatan untuk istirahat.
Temuan berasal dari satu run sintetis dan satu model.

Balasan pertama memerlukan 25,215 detik, sementara tujuh berikutnya
1,579–2,039 detik. Durasi ini mencakup respons teks total dan tidak
menunjukkan penyebab selisih latensi.

```powershell
python -m scripts.evaluate_character_dialogue --style-review
python -m scripts.evaluate_character_dialogue --style-review --live-local --model gemma3:4b
```

## H25 — Mode Assistant dan Companion

Pengguna dapat memilih dua mode secara independen di **Settings → Modes**
atau melalui `.env`. Simpan pilihan lalu restart Satou. Keduanya aktif
secara default untuk konfigurasi yang sudah ada.

| Assistant | Companion | Perilaku |
| --- | --- | --- |
| Aktif | Aktif | Tool dan fitur Companion sesuai pengaturan masing-masing |
| Aktif | Nonaktif | Chat netral dan tool aplikasi |
| Nonaktif | Aktif | Chat dengan persona dan fitur Companion |
| Nonaktif | Nonaktif | Chat dan suara dasar |

Assistant nonaktif menjeda perintah tool terminal, pencarian layar dari
teks, tool suara, serta routing dan penggunaan sumber riset aplikasi.
Saat aktif, mode ini tetap bergantung pada flag fitur, allowlist,
validasi path, dan persetujuan yang berlaku.

Companion nonaktif menjeda persona, inisiatif, penggunaan riwayat
karakter persisten, personalisasi dari memori, penangkapan memori
otomatis, dan reaksi serta event acak avatar. Chat saat ini, kontrol
memori manual, dan avatar status yang dibuka lewat `--avatar` tetap
tersedia. Riwayat yang telah tersimpan dapat digunakan kembali setelah
Companion diaktifkan. Pengaturan conversation log yang eksplisit tetap
terpisah. Halaman Modes hanya menyimpan dua sakelar tersebut.

```dotenv
SATOU_ASSISTANT_ENABLED=true
SATOU_COMPANION_ENABLED=true
```

Di Linux, 6 tes mode dan 2.178 tes regresi Python lulus, bersama 243/243
kasus mock H14–H17. Build WinForms lintas target lulus dengan .NET
10.0.404 dan 417 pemeriksaan smoke desktop lulus. Tampilan dan
startup Capri dengan voice dan avatar berhasil di Windows. Owner
mengonfirmasi pengaturan mode berhasil digunakan. Log Windows mencatat
build berhasil, warmup, serta respons GUI yang diputar lewat Supertonic.

## H26 — Persona bawaan Capri dan model chat per karakter

Preset Capri mendapat gaya fiksi Project Capricorn dari arahan owner.
Ia lebih spontan, nyentrik, dan suka menggoda ringan ketika sesuai
konteks. Lore dan istilah Cyberpunk dipakai sebagai bagian dari
roleplay. Bantuan nyata tetap mengikuti format, fakta, dan izin tool.
Profil kepribadian tersimpan yang aktif tetap diprioritaskan. Mode
Companion mengatur apakah gaya preset diterapkan ke prompt.

Di **Settings → AI Models**, pengguna dapat mengisi model chat Satou
dan Capri secara terpisah. Simpan lalu restart Satou. Kolom kosong
mengikuti model chat bersama. Pergantian karakter mengambil pilihan
model untuk balasan berikutnya tanpa memuat model secara paksa saat
switch. Model dapat memerlukan waktu muat pada pemakaian pertama.
Pilihan preset digunakan oleh chat, streaming, dan preload voice
saat startup. Model fast dan pengaturan tool memakai konfigurasi
yang sudah ada.

```dotenv
SATOU_MODEL_CHAT=gemma3:4b
SATOU_MODEL_CHAT_SATOU=
SATOU_MODEL_CHAT_CAPRI=
```

`python main.py --character capri --doctor` menampilkan preset dan
model chat aktif. Untuk membandingkan gaya bawaan dengan run H24
sebelumnya, gunakan model eksplisit yang sama.

```powershell
python -m scripts.evaluate_character_dialogue --style-review --live-local --model gemma3:4b
```

Di Linux, 58 tes karakter dan 2.183 tes Python penuh lulus. Build
WinForms lintas target dan 422 pemeriksaan smoke desktop lulus.
Pemilihan model dan isolasi preferensi diuji dengan provider mock.
Log Windows owner mengonfirmasi build dan sesi Capri dengan avatar,
`gemma3:4b`, serta output suara Supertonic. Log startup belum
menunjukkan apakah model bersama atau override Capri menghasilkan
tag tersebut.

## H27 — Saran yang mengikuti percakapan

Pengamatan owner pada H26 menunjukkan contoh ketika pengguna mempersempit
permintaan ide ke sebuah kategori tetapi asisten kembali menawarkan
bantuan sebelum memberi pilihan konkret. Owner mengonfirmasi bahwa
personalisasi itu berasal dari memori tersimpan.

Instruksi dialog bersama kini meminta satu sapaan wajar, tanggapan
yang proporsional pada suasana hati, dan saran konkret saat pengguna
memintanya. Jawaban mengikuti kategori terbaru, memberi dua atau
tiga opsi jika jumlahnya bebas, dan memakai minat yang diingat
untuk membantu salah satu opsi bila relevan. Instruksi ini dipakai
oleh jalur teks dan streaming.

Di Linux, 240 tes cepat, 39 tes saran, dan 2.184 tes regresi penuh
lulus. Tes H27 memeriksa instruksi dan riwayat yang diteruskan ke
provider mock dengan percakapan sintetis. Pengaruh pada pilihan kata
dan kualitas balasan Gemma di Windows masih perlu diperiksa langsung.

## H28 — Emote Lompat jahil untuk Capri

Saat Capri berdiri idle dengan Companion dan Master reaksi aktif,
tahan klik kanan avatar lalu pilih **Lompat jahil**. Avatar melompat
dua kali di tempat selama 900 ms dan kembali ke idle. Classic
menggunakan sprite grin lokal jika tersedia. Modern mempertahankan
pose ramping, dan avatar pengganti juga mendukung lompatan. Emote
dipicu lewat menu lokal. Mode Static menjeda emote, dan aktivitas
suara mengambil alih bila dimulai saat emote berlangsung.

Di Linux, build lintas target WinForms dan 426 pemeriksaan smoke
desktop lulus. Validasi Python mencatat 240 tes cepat, 2.184 tes
regresi penuh, dan 243 kasus audit mock lulus. Log Windows owner
mengonfirmasi build, 426 smoke desktop, 240 tes cepat, dan 2.184 tes
penuh (dua skip), serta sesi Capri dengan Gemma dan Supertonic.
Owner memilih pose Classic sebagai acuan pengujian berikutnya.

```powershell
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python -m scripts.run_h21_validation
python -m scripts.run_h21_validation --mode full --deep
python main.py --voice --avatar --character capri
```

1. Pada Capri dalam mode Balanced, tahan klik kanan dan pilih
   **Lompat jahil**. Periksa dua lompatan, kembali ke posisi awal,
   dan klik kanan singkat tetap membuka chat.
2. Jika sprite Capri Desktop terpasang, ulangi dengan Modern dan
   Classic di Settings → Capri. Periksa pose yang konsisten serta
   grin pada Classic. Avatar pengganti juga dapat diuji bila tampil.
3. Periksa menu saat Static, Master reaksi mati, atau Companion
   mati. Opsi harus nonaktif. Setelah memilih Satou, opsi harus hilang.
4. Ketik pertanyaan melalui chat saat Capri idle dan periksa teks,
   audio, serta lip-sync yang biasanya aktif. Saat memproses atau
   berbicara, emote harus nonaktif.
5. Untuk H27, mulai dengan topik umum, minta ide, lalu persempit
   ke game. Periksa apakah balasan terakhir langsung menyebut
   pilihan game yang beragam dengan alasan singkat dan memakai
   preferensi tersimpan bila relevan.

## H29 — Pilihan yang bisa diklik dan riset web di chat desktop

Tombol **Pilihan** muncul untuk balasan terakhir yang selesai dan
memuat dua hingga lima opsi bernomor dengan bahasa penawaran.
Memilih saran mengirim pesan lanjutan lewat chat biasa. Saat Assistant
aktif, label **Buat jadwal** membuka draf kalender lokal dengan judul,
tanggal, jam, dan durasi. Pengguna memilih sendiri nama serta lokasi
berkas `.ics` untuk diimpor ke aplikasi kalender. **Buat catatan**
membuka Memory Library. Penyimpanan tetap melalui aksi pengguna di
masing-masing editor.

**Riset web** tersedia di panel chat jika Assistant aktif dan
`SATOU_WEB_SEARCH_MODE=manual`. Klik tombol setelah mengetik kueri,
lalu periksa kueri dan nama provider sebelum menyetujui. Backend
menggunakan provider yang dikonfirmasi dan kueri yang ditampilkan.
Jawaban memakai cuplikan yang lolos filter dan menampilkan URL
sumber. Saat bukti relevan kosong, chat menampilkan informasi bahwa
riset belum menghasilkan jawaban. Konfigurasi API dan kuota memakai
pengaturan web yang sudah ada. Pesan biasa yang dikirim dengan Enter
tetap menggunakan alur chat lokal.

Di Linux, build lintas target WinForms dan 432 pemeriksaan smoke
desktop lulus. Validasi Python mencatat 240 tes cepat, 2.187 tes
regresi penuh, dan 243 kasus audit mock lulus. Log Windows owner
mengonfirmasi build, 432 smoke, dan audit mock. Tes penuh Windows
menemukan satu assertion startup yang masih mengasumsikan web
nonaktif, dengan dua tes dilewati. Pengamatan chat dengan provider
nyata menunjukkan bahwa cuplikan belum cukup untuk memastikan jadwal
yang diminta, tetapi pertanyaan ulang lewat chat biasa bisa memunculkan
klaim tentang sumber yang tidak terverifikasi.

1. Jalankan Capri Classic, lalu minta tiga pilihan kegiatan. Setelah
   balasan selesai, buka **Pilihan** dan pilih salah satu. Periksa
   bahwa pesan lanjutan mengikuti opsi yang dipilih.
2. Minta opsi bernomor **Buat jadwal** dan **Buat catatan**. Periksa
   bahwa keduanya membuka editor yang sesuai dengan Assistant aktif.
   Coba batalkan draf kalender, lalu simpan acara contoh memakai nama
   baru dan periksa judul serta waktu saat diimpor ke kalender.
3. Konfigurasi provider dan kredensial pencarian di perangkat,
   aktifkan `SATOU_WEB_SEARCH_MODE=manual`, lalu restart. Ketik kueri
   terbaru dengan bulan, tahun, dan wilayah yang eksplisit. Klik
   **Riset web**, periksa kueri dan provider, lalu coba **No** dan
   **Yes** pada dua percobaan terpisah. Cek URL sumber atau pesan
   bahwa bukti yang relevan belum ditemukan.
4. Nonaktifkan Assistant dan restart. Pengecekan selesai saat pilihan
   percakapan masih bisa dipakai, editor tidak terbuka dari opsi chat,
   dan tombol Riset web tersembunyi.

## H30 — Draf kalender dari chat dan bukti jadwal banner

Permintaan teks desktop seperti **Buat jadwal** membuka editor saat
Assistant aktif. Permintaan eksplisit satu acara mengisi judul,
tanggal numerik `dd/mm/yyyy` atau tanggal relatif seperti `besok`,
serta jam lokal bila dikenali. Jika tanggal atau jam belum jelas,
pengguna menandainya di editor. Perintah pendek dapat membuka kembali
detail permintaan draf terakhir selama belum ada percakapan baru atau
pergantian karakter. Penyimpanan `.ics` tetap melalui dialog simpan.

Chat biasa untuk jadwal banner menampilkan status belum terverifikasi
dan mengarahkan ke riset jika tersedia. Jalur riset hanya menggunakan
interval yang diberi tanggal dan wilayah secara eksplisit di cuplikan.
Permintaan khusus server Global menyaring interval server lain.

Tes startup kini menentukan pengaturan web sendiri dan menguji mode
`off`, `manual` dengan Tavily, serta Assistant nonaktif. Linux lulus
240 tes cepat, 2.190 tes penuh, 243 audit mock, build WinForms lintas
target, dan 436 pemeriksaan smoke desktop. Suite penuh juga lulus
dengan mode manual dan Tavily yang ditentukan lewat environment tes.
Jalur provider dan editor WinForms masih perlu diperiksa di Windows.

1. Jalankan suite penuh dengan konfigurasi web Windows yang biasa
   dipakai. Pastikan tes startup yang gagal pada H29 kini lulus.
2. Di panel Capri Classic, ketik permintaan membuat satu acara dengan
   tanggal `dd/mm/yyyy` dan jam seperti `9 pagi`. Periksa judul, tanggal,
   serta `09:00`. Batalkan editor dan ketik **Buat jadwal** untuk membuka
   kembali detailnya. Pilih **Simpan .ics** hanya saat ingin mengekspor.
3. Ulangi kueri banner dengan Enter dan lewat **Riset web** secara
   terpisah. Chat biasa melaporkan status bukti. Riset menampilkan
   sumber dan hanya menyimpulkan tanggal jika ada cuplikan dengan
   wilayah serta rentang tanggal yang cocok.

## H38-A — Fondasi Proactive Knowledge Follow-up (2026-11-23)

Dalam branch terpisah dari baseline H30:
`feature/s13-d2d3h38a-proactive-knowledge-inbox`.
Terdapat modul lokal `satou/research/proactive_followup.py`,
skrip preview `scripts/proactive_followup_h38a.py`, dan **25 tes baru**
`tests/test_h38a_proactive_followup.py`.

Antrean SQLite terpisah menyimpan ID klaim dan state, bukan teks dialog.
Pengguna bisa meminta tindak lanjut atas ID klaim yang valid,
melakukan preview/notifikasi satu kali, tunda, atau abaikan.
Kesiapan berdasarkan Evidence Review tersimpan dengan fingerprint
masih cocok, sumber HTTPS masih segar, dan tidak ada peringatan
kualitas yang jelas. **Entails bukan verifikasi kebenaran sumber.**
Contoh undangan percakapan sosial hanya berdasarkan kategori topik
berulang yang netral; tidak menganggapnya sebagai kesukaan.

**Belum aktif di aplikasi**: tidak ada background LLM, web otomatis,
popup, suara spontan atau integrasi pengaitan ID klaim ke chat biasa.
H38-B dan H38-C adalah tahap integrasi setelah H31/H32 stabil.
Semua tes H38-A masih perlu diverifikasi di Windows owner.

Dokumentasi: [S13_D2D3H38A_PROACTIVE_KNOWLEDGE_INBOX.md](S13_D2D3H38A_PROACTIVE_KNOWLEDGE_INBOX.md).

## Roadmap produk terintegrasi H31–H40 — direncanakan, belum diimplementasikan (2026-11-23)

Rencana terbaru menyatukan slash menu dan pilihan percakapan (H31),
web search dibantu model dengan validasi sumber (H32), **Google Calendar**
langsung (H33), ekspansi tool dan izin (H34–H35), orkestrasi tugas
(H36), screen/camera opsional (H37), validasi sumber multi-bukti
(H38), kualitas companion (H39), dan kesiapan rilis (H40).

Gunakan dokumen [ROADMAP_H31_H40_TOOLS_WEB_EVIDENCE_20261123.md](ROADMAP_H31_H40_TOOLS_WEB_EVIDENCE_20261123.md)
sebagai sumber tujuan produk. Ini **dokumen perencanaan**, bukan hasil
testing H31 atau perubahan produksi. Sistem lama Knowledge Store,
Claim/Evidence Review, quality warning, dan antrean riset harus
**digunakan kembali secara terkontrol**, bukan dibangun ulang atau
dianggap otomatis memverifikasi kebenaran hasil web.

## H34-A — Kontrak dan katalog tool modular

Branch `feature/s13-d2d3h34a-modular-tool-foundation` mulai dari H38-A
`96934d5`. Model proposal dan dispatch memakai satu katalog yang
mendasari `SafeToolRegistry`. Tiga tool baca yang sudah tersedia punya
skema parameter dan hasil serta metadata izin. Template tetap di luar
katalog aktif. Jalur izin, H31, WinForms, dan penyimpanan produktivitas
belum bagian dari perubahan ini.

Di Linux, 5 tes H34-A, 240 tes cepat, 2.220 tes penuh tanpa skip,
serta 243 audit mock lulus. Pemeriksaan no-execution H7–H13 terpenuhi.
Log Windows owner mengonfirmasi 5 tes H34-A, 240 tes cepat, dan
2.220 tes penuh dengan dua skip.

[Kontrak, template, dan validasi Windows](S13_D2D3H34A_MODULAR_TOOL_FOUNDATION.md).

## H34-B — Permission gateway untuk proposal baca-saja

Branch `feature/s13-d2d3h34b-tool-permission-gateway` mulai dari
H34-A `17d9324` dengan checkout terpisah dari H31. Gateway menyimpan
snapshot tool dan parameter yang ditampilkan oleh `/ask`, `/route`
untuk tool baca-saja, dan jalur proposal suara S7.2/S10.4. Persetujuan
terminal terikat ke satu snapshot dan dikonsumsi sebelum handler
dipanggil. Percobaan ulang setelah eksekusi gagal membutuhkan proposal
dan persetujuan baru. Mode Assistant dan status batal pada jalur suara
diperiksa kembali saat persetujuan serta sebelum dispatch.

H16 memeriksa argumen dari snapshot yang sama. Perintah layar tetap
melalui konfirmasi target dan akses layar yang sudah ada. Perintah
`/tool` eksplisit tetap memanggil registry baca-saja secara langsung.
Gateway ini masih bekerja di dalam proses aplikasi dan membatasi
dispatch awal. Pembatalan setelah handler dimulai bergantung pada
kemampuan handler.

Di Linux, 5 tes H34-B, 240 tes cepat, 2.225 tes penuh tanpa skip,
dan 243 kasus audit mock lulus. Pemeriksaan no-execution H7–H13
terpenuhi. WinForms tidak digunakan dalam validasi ini.

Log Windows untuk `ed5b805` mengonfirmasi 5 tes H34-B dan 240 tes
cepat lulus, dengan 2.225 tes penuh dan dua skip. Pada percobaan
Capri, `TIDAK` mencatat `denied`. Permintaan baru dengan `YA`
mengembalikan status sistem dan mencatat `approved` serta `completed`.

### Pengujian Windows H34-B

```powershell
python -m unittest discover -s tests -p "test_h34b_permission_gateway.py" -v
python -m scripts.run_h21_validation
python -m scripts.run_h21_validation --mode full --deep
python main.py --character capri
```

Di CLI, coba `/ask Tampilkan status sistem`. Jika muncul proposal,
cek tool dan parameter yang ditampilkan, lalu masukkan `TIDAK`.
Ulangi permintaan dan bandingkan dengan `YA`. Hasil tool hanya muncul
setelah persetujuan. Cek `/tool-audit` untuk keputusan dan hasil.
Dukungan model lokal untuk mengenali permintaan dapat bervariasi.

## H34-C — Katalog JSON dan panduan pengembangan tool

Branch `feature/s13-d2d3h34c-tool-catalog-guide` mulai dari H34-B
`ed5b805`. `/tools --json` menampilkan metadata aktif dari
`SafeToolRegistry`. Preview katalog tidak menjalankan tool. Panduan
pengembangan mencakup template, katalog, dan contoh memakai gateway
untuk persetujuan terminal. [Panduan pengembangan tool](S13_D2D3H34A_MODULAR_TOOL_FOUNDATION.md).

Di Linux, 3 tes H34-C, 240 tes cepat, 2.228 tes penuh tanpa skip,
dan 243 audit mock lulus. Pemeriksaan no-execution H7–H13 terpenuhi.
Log Windows mengonfirmasi 3 tes H34-C dan 2.228 tes penuh dengan dua
skip untuk branch katalog CLI.

Untuk memeriksa di Windows, buka CLI Capri. Jalankan `/tools` dan
`/tools --json` lalu cocokkan tiga ID. Periksa `parameter_schema`,
`result_schema`, dan `permission_tier` untuk tiap ID.

```powershell
python -m unittest discover -s tests -p "test_h34c_tool_catalog.py" -v
python -m scripts.run_h21_validation
python -m scripts.run_h21_validation --mode full --deep
```

### Katalog di chat avatar

Branch `feature/s13-d2d3h34c-avatar-tool-catalog` menambahkan
`/tools` dan `/tools --json` pada chat teks avatar. Jalur bridge ini
khusus membaca `SafeToolRegistry` dan memakai format yang sama dengan CLI.
Mode Assistant harus aktif. Kalau katalog melampaui batas panel, avatar
menyarankan CLI agar JSON dapat dibaca lengkap.

Di Linux, 3 tes bridge, 240 tes cepat, 2.231 tes penuh, 243 audit mock,
build WinForms lintas target dan 436 tes smoke desktop lulus. Panel
chat Windows masih perlu diuji langsung.

```powershell
dotnet build apps/satou-desktop/Satou.Desktop.csproj
python -m unittest discover -s tests -p "test_desktop_tool_catalog.py" -v
python main.py --voice --avatar --character capri
```

Di panel chat avatar, ketik `/tools` dan `/tools --json`. Cocokkan tiga
ID dan periksa skema di keluaran JSON. Coba `/ask Tampilkan status sistem`
untuk memastikan eksekusi perintah terminal tetap tidak tersedia di
panel tersebut.

### Popup tool di kanan input avatar

Branch `feature/s13-d2d3h34c-avatar-tool-menu` mengikuti hasil Windows
yang menunjukkan katalog CLI dan JSON tampil di panel avatar. Tombol
`/` menggantikan tombol Riset web di kanan kotak input. Popup menampilkan
ID dan deskripsi tool baca-saja dari katalog aktif. Riset web tersedia
di popup saat provider dikonfigurasi dalam mode manual.

Tool lokal meminta konfirmasi terminal `YA` dengan tool dan parameter
yang ditampilkan oleh backend. Pembacaan berkas membuka isian path
relatif. Permintaan izin kedaluwarsa setelah 90 detik. Bila terminal
masih menunggu input, akhiri prompt dengan Enter. Hasil muncul di chat
dan diberi penanda jika melampaui batas tampilan. `/tools` dan
`/tools --json` tetap tersedia untuk melihat metadata.

Di Linux, 4 tes menu tool, 240 tes cepat, 2.235 tes penuh, 243 audit
mock, build lintas target WinForms, dan 436 smoke desktop lulus.
Tampilan popup dan konfirmasi nyata masih perlu diperiksa di Windows.

### Perbaikan tombol dan konfirmasi di chat avatar

Log Windows `baad49e` menunjukkan popup dapat dibuka, tetapi glyph `/`
tidak terlihat. Tool lokal juga masih menunggu input terminal dan
pengguna melaporkan alur baca berkas tersendat. Branch
`feature/s13-d2d3h34c-avatar-tool-confirmation` memberi tombol `/`
kolom tetap dan menggambar glyph langsung. Path relatif untuk
`read_workspace_file` diisi lewat kotak chat, dengan Enter untuk
melanjutkan dan Esc untuk membatalkan.

Backend menampilkan pratinjau tool dan argumen. Klik **Jalankan** atau
**Batal** di panel. Keputusan memakai token sekali pakai yang terikat
ke pratinjau dan kedaluwarsa sesudah 90 detik. Backend menjalankan
snapshot yang ditampilkan. CLI dan proposal dari suara tetap memakai
konfirmasi terminal. Jika berkas contoh hilang atau tidak didukung,
chat menampilkan kegagalan agar input dapat dipakai kembali.

Di Linux, 6 tes alur tool, 240 tes cepat, 2.237 tes penuh, 243 audit
mock, build lintas target WinForms, dan 436 smoke desktop lulus.
Verifikasi visual popup dan pratinjau masih perlu dilakukan di Windows.

Screenshot Windows dari `c67dfe2` mengonfirmasi pratinjau mencapai
panel chat, sementara baris tombol konfirmasi terpotong. Branch
`feature/s13-d2d3h34c-avatar-tool-layout-fix` memberi baris **Batal**
dan **Jalankan** ruang tetap terpisah dari teks pratinjau dan menambah
tinggi minimum panel selama konfirmasi terlihat. Esc membatalkan
pratinjau saat panel chat fokus. Uji tombol saat panel kecil maupun
besar di Windows, termasuk pada skala layar yang biasa dipakai.

Log Windows `abcc393` mengonfirmasi build dan hasil `system_status`,
`workspace_files`, serta `read_workspace_file` di chat avatar.

## H35-A — Tanggal, waktu, dan durasi lokal

Branch `feature/s13-d2d3h35a-local-date-time-tools` mulai dari
`abcc393`. Dengan Assistant aktif, chat biasa dan streaming memakai
jalur deterministik untuk tanggal relatif, hari pada tanggal tertentu,
selisih tanggal, durasi, dan konversi sederhana. Tanggal relatif
mengikuti zona waktu perangkat. Konversi WIB/WITA/WIT memakai offset
yang disebutkan pengguna dan menandai perubahan hari. Kalkulator
aritmetika yang sudah ada tetap dipakai untuk hitungan tanpa satuan.

Jam awal tanpa menit atau penanda waktu seperti `jam 2` meminta
klarifikasi AM/PM sebelum menghitung. Pertanyaan eksplisit tentang
libur nasional berikutnya memberi status bahwa data resmi lokal belum
tersedia. Katalog tool dan izin yang dipakai popup tetap seperti H34-C.

Di Linux, 7 tes H35-A, 240 tes cepat, 2.244 tes penuh, dan 243 audit
mock lulus. Pemeriksaan no-execution H7–H13 terpenuhi. Coba pertanyaan
berikut di Windows dengan Assistant aktif.

- `Besok hari apa?`
- `Kalau mulai pukul 14.00 dan bekerja 5 jam, selesai kapan?`
- `Kalau mulai jam 2 kerja selama 5 jam, selesai jam berapa?`
- `23:30 WIB ke WIT`
- `Selisih hari antara 2024-02-28 dan 01/03/2024`

Log Windows `ec8269b` mengonfirmasi semua 7 tes H35-A lulus dan
empat pertanyaan contoh berhasil di CLI Capri.

## H35-B — Service kalender lokal SQLite

Branch `feature/s13-d2d3h35b-local-calendar` mulai dari `ec8269b`.
`LocalCalendar` menyimpan acara di `<data_dir>/productivity/productivity.db`
dengan identitas aplikasi dan versi skema. Pembacaan dan pratinjau
tidak membuat database baru. SQLite v1 berisi tabel `calendar_events`.
Batas waktu disimpan dalam UTC dan zona acara ikut disimpan. WIB,
WITA, WIT, dan UTC tersedia offline. Zona IANA memerlukan data zona
yang tersedia pada instalasi Python. Jam lokal yang ambigu akibat
perubahan offset perlu diperjelas sebelum membuat draf.

Layanan mendukung daftar per hari, minggu (mulai Senin), atau bulan.
Buat, edit, dan hapus memakai pratinjau dengan izin sekali pakai.
Pratinjau juga mencantumkan acara yang bentrok. Jadwal yang berakhir
tepat ketika jadwal lain mulai tidak dianggap bentrok. Jika acara
atau bentrok berubah setelah pratinjau, transaksi dibatalkan agar
pengguna dapat memeriksa versi terbaru sebelum menyetujui lagi.

Planner menerima waktu mulai terstruktur. Durasi dapat menentukan
waktu selesai, atau waktu mulai aktivitas berikutnya dapat dipakai
sebagai batas. Aktivitas terakhir harus mempunyai durasi. Integrasi
chat, voice, UI, dan pengulangan acara tetap tahap lanjutan.

Di Linux, 10 tes H35-B, 240 tes cepat, 2.254 tes penuh, dan 243 audit
mock lulus. Gunakan tes berikut di Windows. Skenario menggunakan
database SQLite sementara dan tidak membaca kalender pengguna.

```powershell
python -m unittest discover -s tests -p "test_h35b_local_calendar.py" -v
python -m scripts.run_h21_validation
python -m scripts.run_h21_validation --mode full --deep
```

Log Windows `8f6ac98` mengonfirmasi 10 tes H35-B lulus dan 2.254 tes
regresi tercatat dengan dua skip. Audit mock dan pemeriksaan
no-execution H7–H13 juga lulus.

## H35-C — Catatan lokal SQLite

Branch `feature/s13-d2d3h35c-local-notes` mulai dari `8f6ac98`.
`LocalNotes` mendukung membuat, membuka, mencari, mengedit, dan
menghapus catatan. Pencarian literal mengabaikan kapitalisasi di
judul dan isi serta mendukung filter tag dan pagination. Catatan
menyimpan waktu pembuatan dan perubahan dalam UTC, serta revisi untuk
mendeteksi perubahan setelah pratinjau. Persetujuan sekali pakai
berlaku untuk setiap penulisan, pengeditan, atau penghapusan.

Catatan berbagi database produktivitas dengan kalender. Migrasi
transaksional versi 1 ke 2 menambah `notes` dan `note_tags`. Migrasi
berjalan saat pembuatan catatan pertama disetujui. Kalender di branch
ini bisa membaca kedua versi. Checkout H35-B yang hanya mendukung
versi 1 akan menolak database yang telah dimigrasi ke versi 2.
Catatan belum terhubung ke chat, avatar, memory, atau layanan cloud.

Di Linux, 17 tes catatan dan kalender, 240 tes cepat, 2.261 tes penuh,
dan 243 audit mock lulus. Tes memakai database SQLite sementara.

```powershell
python -m unittest discover -s tests -p "test_h35[bc]_local_*.py" -v
python -m scripts.run_h21_validation --mode full --deep
```

## Roadmap aktif

1. **H35-D menyiapkan Todo dan Reminders.** Gunakan fondasi SQLite
   dan pratinjau dengan izin sekali pakai. Google Calendar tetap opsional.
2. **Validasi alur desktop H30 di Windows dengan Classic.** Catat
   hasil draf dari chat, popup pilihan, dan relevansi sumber riset.
3. **Ukur voice dan avatar di perangkat target.** Dengan persetujuan,
   ukur latensi STT, waktu audio pertama, cancel playback, serta CPU/VRAM
   dengan avatar aktif dan headless. Jalankan smoke WinForms dan uji
   screen search pada jendela sintetis. Gunakan hasil untuk memilih
   perbaikan responsivitas, rendering, dan penggunaan model.
4. **Lanjutkan riset intent saat ada contoh yang langsung relevan.**
   S10 tetap menjadi router produksi dan H21 tetap di shadow.
   Gunakan diagnosis per ID dan contoh independen berlabel untuk
   memilih perluasan yang berarti. Pertimbangkan pilot preview
   baca-saja saat recall dan tingkat kandidat tidak diinginkan
   mendukungnya, dengan persetujuan produksi yang sudah ada.

 
## H35-D1 — Local Todo service (foundation, pending Windows acceptance)

Branch `feature/s13-d2d3h35d1-local-todos` extends H35-C `fdf818f`.
`satou/productivity/todos.py` adds isolated Todo CRUD, priorities, statuses,
UTC deadlines, ordered checklist entries with persistent IDs, pagination,
and read filters. All mutations use an immutable `TodoPreview`, the
existing once-only `ApprovalGate`, and an optimistic revision check.
SQLite `productivity.db` migrates transactionally to schema v3 on the
first **approved** Todo creation. Calendar and Notes remain available
after the migration; checkout H35-C with older schema support must not
be used against a v3 database. Back up user data before downgrading.

This stage is *service-only*. It does not register write-capable tools in
`SafeToolRegistry`, expose chat/voice/WinForms Todo commands, or create
reminder schedulers/Windows notifications. H35-D2 will add local reminders
as a separate schema/behavior increment.

Synthetic tests (temporary database only):

```powershell
python -m unittest discover -s tests -p "test_h35d1_local_todos.py" -v
python -m unittest discover -s tests -p "test_h35[bc]_local_*.py" -v
python -m scripts.run_h21_validation --mode full --deep
```

Windows owner memvalidasi H35-D1: 8/8 tests Todo, 17/17 Calendar+Notes, H21 full 2.269 tests (2 skipped); H14–H17 243/243. Layanan tetap belum tersambung ke UI/chat.


## UI-R0/UI-R1 — Radial interaction foundation (uji Windows belum dilakukan)

Roadmap baru: [UI-R0–R5 Radial Menu](UI_R0_R5_RADIAL_MENU_ROADMAP_20261123.md).
Branch `feature/s13-ui-r1-avatar-radial-menu` berawal dari H35-D1
`d4ceda9`. Tahan klik kanan 480ms sekarang membuka radial dengan enam kategori;
klik kanan singkat tetap chat, klik kiri tetap drag avatar. Overlay normal
click-through, mempunyai dead zone, pointer release tracking, dan auto-clamp ke
working area monitor. Release yang valid membuka menu box dasar, **tidak**
menjalankan tool secara langsung. Pose memakai menu emote lama, Tools membuka
chat (approval lama tetap berlaku), Productivity belum aktif dan nonaktif di UI,
Character/Settings/Chat menggunakan handler lama. Tema Cyberpunk dan
Persona-inspired, kategorisasi Pose lengkap, setting radial, dan integrasi
produktivitas termasuk pekerjaan UI-R2–R5.

Validasi UI-R1 dari Windows owner: `dotnet build` .NET 10 berhasil, 5/5 source smoke, H21 full 2.274 tests (2 skipped), dan radial terlihat pada avatar. Gerakan hover/release, tepi layar serta kategori lengkap tetap perlu diuji secara manual.


## UI-R2 — Category Menu Box (pending Windows validation)

Branch `feature/s13-ui-r2-category-menu-box` builds on verified Windows
UI-R1 (build succeeded, 5 focused tests and 2,274 full tests with 2 skipped,
reported by owner). Replaces the six temporary category ContextMenuStrips
with one styled, scrollable, keyboard-accessible dark menu box. Pose buttons
reuse existing `RunEmoteAction`, toggles, and per-action availability
checks; Tools opens the existing chat slash tool palette with existing
backend consent. Productivity remains disabled until H35-E/F.
Settings, Chat and Character invoke existing guarded handlers.

Source tests and Windows .NET build/full regression must be run after
checkout. The UI-R0–R5 roadmap documents interaction acceptance criteria.


## UI-R2B — Compact menu & transparent avatar-centered radial (pending Windows)

Branch `feature/s13-ui-r2b-compact-avatar-ring` extends UI-R2
`b5412099`. User Windows UI-R2 build succeeded, but H21 run failed due
to one obsolete UI-R1 source assertion (2,281 tests run, 2 skipped).
Screenshots show Pose menu too large/top cut; radial solid center covers
avatar. Fix: compact 300x440-max category box, initial top scroll reset,
fixed header/body boundaries, edge-aware placement and a true transparent
radial hole. Avatar right-hold centers ring on the avatar visual;
Dock holds remain centered on Dock. The R1 assertion now validates
UI-R2's safe tool palette and disabled local Todo semantics.

Windows .NET build, real mouse/scroll tests and full H21 validation
are still required on this new branch; no unsafe backend changes.


## UI-R2C — Opacity terpisah dan category box ekstra ringkas (menunggu Windows)

Owner memvalidasi UI-R2B pada Windows 11: build .NET 10 **PASS**,
18/18 focused source tests **PASS**, regresi H21 full **2.287 tes,
2 skipped, 0 failed**; audit H14–H17 **243/243**. Screenshot memperlihatkan
cincin radial transparan yang menempatkan avatar di tengah dan menu box
yang masih terasa terlalu besar. Permintaan lanjutan: kontrol opacity
terpisah untuk cincin luar/lingkaran tengah dan menu box lebih kecil lagi.

Branch: `feature/s13-ui-r2c-radial-opacity-compact` dari UI-R2B
`95bb0928`. Radial memakai per-pixel layered window (32-bit premultiplied
ARGB) mengikuti pola DockTransitOverlay, bukan TransparencyKey/Opacity
global, agar dua bagian benar-benar independen. Perhitungan alpha hanya
untuk fill; label tetap jelas. Default cincin luar 78%, pusat 0% (sprite
terlihat penuh). Settings > Appearance kini menyediakan empat numeric
controls (dua opacity, lebar dan tinggi box). Pengaturan lokal disimpan
di `workspace/avatar/radial-menu-preferences.json`, bukan .env/database.
Default box 252 px × maksimal 310 px pada 100% DPI; baris 35 px,
header 52 px, section 18 px; scroll dan penempatan di tepi tetap ada.

Penolakan izin tools tidak berubah; pengaturan ini hanya UI visual.
Tests source UI-R1/R2B telah disesuaikan agar memeriksa layered renderer
dan ukuran dinamis, serta enam tes UI-R2C ditambahkan. Belum ada klaim
build .NET, rendering layered nyata, full regression, atau persetujuan
pengguna pada branch ini; uji semua pada Windows sebelum lanjut UI-R3.


## UI-R2D — Minimal context menu, single-line (menunggu validasi Windows)

Owner menunjukkan UI-R2C sudah dapat digunakan dan meminta revisi agar menu
kategori meniru menu konteks Capri pada screenshot: tanpa teks deskripsi,
tanpa subjudul, lebih ramping. Branch
`feature/s13-ui-r2d-minimal-context-menu` dibuat dari UI-R2C
`a4affe7c`.

UI-R2D mengubah `AvatarCategoryMenu.cs`: header satu baris setinggi
38px, setiap aksi satu baris setinggi 27px tanpa detail kecil, judul
kelompok diganti garis pemisah tipis. Deskripsi tetap dimiliki data
aksi hanya untuk aksesibilitas, tidak digambar. Hover, indikator toggle,
disabled states, fokus keyboard, Esc, scrolling, clamping tepi, dan
action guards tetap digunakan. Default box menjadi 210px lebar dan
maksimal 250px tinggi (100% DPI). Preferensi lebar 180–400px dan
tinggi 200–480px di Settings > Appearance. Penanda MenuLayoutVersion=2
migrasi hanya dimensi lama yang masih tepat sama dengan default 252x310,
sementara dimensi kustom lain dan opacity lama tidak diubah.

Test source kontrak UI-R2B/R2C diadaptasi ke geometri baru, dan tujuh
test UI-R2D ditambahkan untuk menu satu baris, separator, migrasi,
izin tools, opacity, scroll, dan keyboard. **Belum ada klaim build .NET,
tes penuh, atau uji visual Windows pada branch UI-R2D.**


## UI-R3A — Persona-inspired, Cyberpunk and Normal (implementation, not mockup)

Branch: feature/s13-ui-r3-persona-radial-theme, based on UI-R2D f3f7d341.
WinForms C# now has a real theme selector in Settings > Appearance > Radial Menu;
the initial theme on this prototype branch is persona, with Normal and
Cyberpunk selectable. Settings remain local in workspace/avatar JSON.
Legacy settings missing Theme are migrated without resetting opacity or sizes.

Persona-inspired draws original red/black/white angular GDI+ wedge polygons,
red burst shards, halftone shading, glyphs and slanted label plates on a
per-pixel ARGB layered window. The center remains transparent by default.
Each hovered wedge grows outward for about 145 ms; hit-test sectors, dead
zone, press/release and tool authorization remain unchanged. No licensed
game UI artwork is embedded.

Category box uses existing single-line actions, a modest Persona-only
+24 logical px width and +54 logical px height adjustment, angular
border/header, a drawn hover expansion without changing real button hit
areas, and GraphicScrollRail over the native scroll track. Wheel, keyboard,
focus, paging and scroll position are still owned by FlowLayoutPanel.
Cyberpunk uses cyan/pink accents; Normal uses the unchanged original renderer.

New tests/test_ui_r3_persona_theme.py adds eight source contracts. These
tests and static review are not a Windows .NET build or real GUI evidence.

Windows validation commands from project root:
  git fetch origin
  git switch --track origin/feature/s13-ui-r3-persona-radial-theme
  dotnet build apps/satou-desktop/Satou.Desktop.csproj
  python -m unittest discover -s tests -p "test_ui_r*.py" -v
  python -m scripts.run_h21_validation --mode full --deep
  python main.py --voice --avatar --character capri

Manual acceptance: inspect 6 wedges and hover enlargement; center
cancel and short-right chat; Pose row hover and scrolling all the way to
last entry; no subtitle; Settings theme + opacity persistence; tablet/dual
monitor, DPI 100/150%, taskbar edges; Tools must still require backend
approval and disabled Productivity cannot activate. Windows build, real
mouse capture and visual pass are pending owner verification.


## UI-R3B — Persona-inspired lettering refinement (23 Nov 2026)

Owner's Windows results for UI-R3: .NET 10 desktop build succeeded;
39/39 UI-R tests passed; H21 full passed 2,308 tests with 2 skips.
Visual acceptance revealed that the ring geometry looks good but the
category words are small, flat, and disconnected from its sharp design.

New branch: feature/s13-ui-r3b-persona-typography (based on UI-R3).
Only AvatarRadialMenu.cs presentation, source tests and documentation change.

- Enlarged font on Persona sectors to 21 px baseline at 100% DPI,
  with smaller but readable long CHARACTER (15.8px) / SETTINGS (17.3px).
- Top/bottom words use a restrained ~-9/+8 degree tilt, while the
  four side labels follow the ring tangent at about +/-48 degrees.
  This avoids long CHARACTER/SETTINGS labels being cut by the avatar hole.
  Type uses system Arial bold/italic fallback. Cyberpunk follows the
  radial arc with neon accents; Normal rendering stays unchanged.
- Rotated asymmetrical black label plates with a second offset red layer,
  crisp white edges, red diagonal registration bars, and outlined vector
  letterforms with a tight shadow create a game-like printed sticker feel.
- On sector hover, type and label plate scale +11% over ~145ms, changing
  to a high-contrast white panel with black type in Persona styling.
  This is rendering only; hit-test radius, pointer movement threshold,
  dead zone, click-through and right-mouse release routing are unchanged.
- Numbered corner marks 01–06 now live within the corresponding label.
  The old glyphs no longer float detached at the outside of the ring.
- Text size uses measured GraphicsPath bounds with affine centering;
  all label painting is clipped to the sector GraphicsPath, preventing
  overspill into the avatar's transparent hole or the adjacent wedge.
- No downloaded game assets, licensed game font, custom font files,
  model/voice changes, tool calls, memory changes or new permissions.
- Seven new source contracts in tests/test_ui_r3b_persona_typography.py
  supplement the existing UI-R1/R2/R3 regression tests.

Windows validation from repo root:
  git fetch origin
  git switch --track origin/feature/s13-ui-r3b-persona-typography
  dotnet build apps/satou-desktop/Satou.Desktop.csproj
  python -m unittest discover -s tests -p "test_ui_r*.py" -v
  python -m scripts.run_h21_validation --mode full --deep
  python main.py --voice --avatar --character capri

Visual checklist: confirm POSE/TOOLS/PLAN/CHAT/CHARACTER/SETTINGS are
noticeably larger and readable at 100% and 150% display scale, labels
tilt without touching the character, top and side label words do not
clip noticeably, and hover appears white-black with pop-out growth.
Also validate screen edges, Dock radial invocation, mouse-up selection
vs cancellation, and all three themes. Existing category box, scrollbar,
pose dispatcher and tool permissions must remain unchanged.

Status: implementation committed; Windows build/visual tests for R3B
are pending owner verification. Prior UI-R3 Windows results do not
constitute test evidence for this new branch.


## UI-R4 — Persona Shatter (varian Burst, terpisah dari Persona Ring)

Branch `feature/s13-ui-r4-persona-shatter` berasal dari
`feature/s13-ui-r3b-persona-typography` (`d80575a9`). User
meminta alternatif pie menu Persona 5 yang tidak melingkar penuh,
menyerupai panel-panel meledak/pecah dengan tulisan bergaya game.

**Sudah diimplementasikan pada kode WinForms (belum diverifikasi di Windows):**
- `persona_shatter` ditambahkan sebagai opsi keempat pada
  `Settings > Appearance > Radial Menu`. Default `persona`
  dipertahankan, begitu juga `normal` dan `cyberpunk`.
- Enam bilah poligon asimetris yang memancar dari avatar, dengan
  profil ujung luar berbeda per kategori dan celah nyata antar-bilah.
  Shards dekoratif tidak menjadi target klik. Tidak ada outline lingkaran
  utuh pada varian ini.
- `PersonaShatterGeometry.CreateSlice` adalah sumber geometri bersama
  untuk penggambaran dan target klik; `HitTest` memakai
  `GraphicsPath.IsVisible`. Mouse-up di bagian tengah, sela, di luar
  poligon, maupun bilah dekoratif menghasilkan cancel. Posisi pointer
  diperiksa setelah ambang gerak yang sama seperti mode sebelumnya.
- Bentuk hover dapat melebar hanya secara visual; enam GraphicsPath
  dasar dibuat sekali untuk hit-test dan dilepas saat Form dispose.
  Label dan shadow meminjam renderer tipografi vektor UI-R3B dan tetap
  di-clip ke poligon masing-masing. Pengaturan opacity outer/inner tetap.
- Menu box Persona yang sedikit lebih tinggi, animasi hover, scrollbar
  khusus, backend authorization tools, dan gesture right-hold/release
  dari tahap sebelumnya tidak diubah.

File utama: `apps/satou-desktop/PersonaShatterGeometry.cs`,
`AvatarRadialMenu.cs`, `RadialMenuPreferences.cs`,
`SettingsForm.cs`, `AvatarCategoryMenu.cs`.
Regresi lama `test_ui_r3_persona_theme.py` diperbarui untuk opsi
keempat dan tes sumber baru `test_ui_r4_persona_shatter.py` berisi
11 kontrak untuk geometri, cancel, hover, disposal, opacity, dan izin.

### Validasi dari owner Windows

```powershell
git fetch origin
git switch --track origin/feature/s13-ui-r4-persona-shatter
dotnet build apps/satou-desktop/Satou.Desktop.csproj
python -m unittest discover -s tests -p "test_ui_r*.py" -v
python -m scripts.run_h21_validation --mode full --deep
python main.py --voice --avatar --character capri
```

1. Pilih Persona Shatter dari Settings > Appearance > Radial Menu.
   Periksa bentuk tidak bulat, 6 bilah, tulisan besar, avatar di tengah.
2. Tahan klik kanan, arahkan pada masing-masing panel lalu lepaskan;
   cek enam kategori benar. Lepaskan pada tengah/antar-panel/ujung
   shard dekorasi harus membatalkan pilihan.
3. Hover memperbesar panel namun mouse-up di luar bentuk asli tidak
   memilih aksi. Klik kanan singkat tetap membuka chat.
4. Uji ketika avatar dekat taskbar, tiap sudut layar, ukuran avatar
   kecil/besar, DPI 100%/150%, serta multi-monitor.
5. Ganti kembali ke Persona Ring, Cyberpunk, dan Normal; pastikan
   tampilannya tidak berubah. Menu box/scrollbar tetap bekerja, Tools
   tetap butuh izin backend dan Productivity belum bisa dipicu.

**Status:** Kode telah dikomit, source review dilakukan, dan simulasi
geometri dalam JavaScript untuk 6 bentuk menunjukkan: center 0 hit,
6 titik tengah sektor tepat satu hit, 6 celah antar sektor 0 hit,
900 sampel sudut tanpa overlap. Ini tidak menggantikan build .NET,
pengujian GDI+ dan mouse Windows yang belum dilakukan pada branch R4.


## UI-R4B — Koreksi visual: detached Persona Burst Collage

**Alasan revisi:** owner melaporkan screenshot UI-R4 masih terlihat
seperti cincin. Penyebabnya: \`CreateSlice\` menggambar enam bilah
berdasarkan sudut 60 derajat dengan busur/garis radius dalam yang sama,
sehingga gerigi di luar tidak benar-benar mengubah layout menjadi
kolase acak seperti gambar referensi.

**Perubahan di branch**
\`feature/s13-ui-r4b-persona-burst-collage\`:
- \`PersonaShatterGeometry\` tidak lagi memiliki sektor, busur,
  \`CreateSlice\`, atau annulus. Setiap kategori sekarang sebuah
  \`PersonaBurstCard\` dengan *koordinat, radius, ukuran, kemiringan*
  berbeda, dan bentuk kartu enam titik bersudut/tak beraturan.
- \`DrawShatterFrame\` tidak membuat wedge. Ia menggambar potongan
  merah dekoratif yang memancar dari pusat, *enam banner hitam/putih
  dengan backplate merah* berposisi tidak simetris, huruf Arial
  bold/italic berskala besar dan sedikit nomor label. Tidak ada
  lingkaran luar atau garis pembatas sektor. Area avatar tetap
  transparan secara default dan dilindungi dari drawing oleh
  \`Graphics.SetClip(..., CombineMode.Exclude)\`.
- Hit testing memakai \`CreatePlate\` yang sama dengan renderer
  depan; bukan hit-test radius/sudut terdekat. Ini tidak menambah
  permission atau memengaruhi dispatcher Python. Di sela kartu,
  tengah avatar, dan di luar seluruh kartu adalah cancel.
  Jika ada overlap, kartu yang digambar belakangan dipilih.
- Hover memperbesar/menjauhkan banner hanya secara visual;
  hit area precomputed yang stabil tidak berubah. Tooltip/palette
  dan klik kanan singkat tidak diubah.
- Nested menu row dan scrollbar khusus sekarang menganggap
  \`persona_shatter\` sebagai varian Persona (sebelumnya sempat
  jatuh ke gaya non-Persona).
- Tes sumber \`tests/test_ui_r4_persona_shatter.py\` diganti:
  sekarang 15 tests, termasuk pemeriksaan numerik geometri
  untuk memastikan pusat avatar kosong, 6 label dapat diklik
  secara independen, dan layout tidak berupa cincin yang tersambung.
- Tema \`persona\` ring, \`cyberpunk\` dan \`normal\` tetap utuh.
  Shatter adalah pilihan terpisah di Settings.

Windows owner sebelumnya: **UI-R4 57 source tests OK, H21 FULL
2326 OK**, berdasarkan hasil yang dikirim owner. Itu adalah baseline
R4, **bukan** hasil validasi R4B. R4B masih harus di-build dan
diuji pada Windows 11.

**Uji Windows:**

\`\`\`powershell
git fetch origin
git switch --track origin/feature/s13-ui-r4b-persona-burst-collage
dotnet build apps/satou-desktop/Satou.Desktop.csproj
python -m unittest discover -s tests -p "test_ui_r*.py" -v
python -m scripts.run_h21_validation --mode full --deep
python main.py --voice --avatar --character capri
\`\`\`

Pilih tema \`Persona-inspired / Shattered Burst\`, tahan klik kanan
pada avatar, lalu lepaskan kursor di tiap banner, sela banner,
avatar, dan luar menu. Periksa teks bergerak/hit test tepat,
menu box panjang/scroll, transparansi, avatar tetap terlihat,
serta tepi layar dan DPI 100%/150%. Kirim screenshot hasil
sebelum menyatakan desain selesai.

UI-R4B geometry final: enam banner disusun bertingkat kiri/kanan (3 + 3) dengan sudut dan radius tak beraturan, bukan enam posisi 60° yang merata. Tes sumber sekarang mencakup 15 kontrak termasuk larangan pola orbit simetris. Build dan visual Windows tetap perlu validasi owner.


## UI-R4C — Persona Fan Layout (revisi setelah screenshot R4B)

**Tujuan:** mengganti posisi menu R4B yang masih terlalu berjauhan
dan abstrak menjadi dua kipas padat berisi tiga banner di kiri
(POSE, SETTINGS, CHARACTER) dan tiga di kanan (TOOLS, PLAN, CHAT),
tanpa kehilangan karakter visual Persona-inspired.

Implementasi dalam branch `feature/s13-ui-r4c-persona-fan-layout`:
- `PersonaShatterGeometry.cs` sekarang memakai enam `CardCenters`
  kartesian manual X/Y, bukan sudut/radius orbital. Posisi kiri
  dan kanan mempunyai pola atas–tengah–bawah yang rapat, miring ke
  pusat seperti dua kipas. Lebar, tinggi, dan rotasi tiap banner
  tetap unik, sesuai category index yang ada.
- `GetCard` menggunakan `avatarClearRadius - 95f * scale` sebagai
  penyesuaian arah X bagi avatar kecil/besar. Setiap banner memakai
  `scale` DPI; ruang avatar tidak ditutupi.
- Hover diperhalus menjadi maksimum +6% lebar, +5% tinggi,
  offset +2.2% menjauhi pusat. Hit-test tetap menggunakan
  `CreatePlate` dasar statis, bukan visual hover; celah
  antarkartu dan pusat avatar tetap tidak memicu aksi.
- `DrawBurstSplashes` di `AvatarRadialMenu.cs` diubah dari
  29 garis + 9 pecahan besar menjadi **14 garis + 5 fragmen**,
  pendek dan lebih terfokus sehingga tombol lebih dominan.
- Tidak mengubah right-hold/release, menu box, scrollbar,
  permission Python, widget chat, atau tiga tema lain.

**Pemeriksaan internal:** formula poligon dihitung ulang untuk
skala 0.5–2.1 dan berbagai radius pusat; tidak ditemukan overlap
antarbanner atau penutupan pusat dalam pemeriksaan sampel.
Pemeriksaan konsistensi source C# dan tes selesai, tetapi itu
**belum menggantikan build .NET maupun tes visual di Windows**.

Tes: `test_ui_r4_persona_shatter.py` disesuaikan (15 kontrak)
untuk `CardCenters`, plus `test_ui_r4c_persona_fan.py` (8 kontrak)
untuk dua kelompok kiri/kanan, keamanan hit-test di berbagai
ukuran avatar/DPI, hover, pecahan, dan izin.

Uji di Windows dari root repo:

```powershell
git fetch origin
git switch --track origin/feature/s13-ui-r4c-persona-fan-layout
dotnet build apps/satou-desktop/Satou.Desktop.csproj
python -m unittest discover -s tests -p "test_ui_r*.py" -v
python -m scripts.run_h21_validation --mode full --deep
python main.py --voice --avatar --character capri
```

Pilih `Persona-inspired / Shattered Burst` di Settings > Appearance.
Periksa enam banner benar membentuk *dua kipas*, jarak antartombol
lebih rapat, tidak menutupi avatar; hover tidak mendesak tombol lain;
menu normal/cyberpunk/persona ring dan menu box tetap berfungsi.
Uji juga pointer release di setiap banner, sela dan pusat,
DPI 100%/150%, tepi monitor, dan multi-monitor. Jika screenshot
masih tampak terlalu renggang, koreksi hanya array `CardCenters`
dan `CardTilts` tanpa menyentuh dispatcher atau perizinan.


## Validasi UI-R4C dan pengembangan H35-D2 — 24 November 2026

Owner telah mengonfirmasi tampilan Persona Fan Layout sesuai harapan.
Windows branch UI-R4C: dotnet build net10.0-windows BERHASIL;
69/69 test_ui_r*.py lulus; H21 FULL 2338 tests (2 skipped),
H14-H17 mock audit 243/243; Capri voice/avatar siap dengan
Ollama, Whisper dan Supertonic. Peringatan requests dependency
muncul tetapi tidak menghentikan startup. UI-R4C dinyatakan diterima
oleh owner untuk desain, tanpa klaim bahwa semua pengujian manual
multi-monitor/DPI telah dilakukan.

Branch lanjutan: feature/s13-d2d3h35d2-local-reminders-foundation.
H35-D2 service-only reminder lokal baru dibangun pada SQLite schema v4:
create/update/delete/snooze/dismiss memerlukan immutable approval preview
sekali pakai, pembacaan due read-only, penautan Todo opsional,
dan acknowledgement setelah pemberitahuan benar-benar tampil.
Tidak ada Windows notification worker, penjadwal, tool write model,
chat/voice atau panel GUI pada tahap ini. Dokumentasi khusus:
docs/S13_D2D3H35D2_LOCAL_REMINDERS.md.
Status: menunggu pengujian Windows pemilik, bukan fitur user-facing selesai.
Peringatan penting: database skema v4 tidak kompatibel dengan versi
kode storage lama H35-D1 dan sebelumnya. Jangan downgrade DB produktivitas
asli tanpa backup offline.

Milestone sesudah tes H35-D2: H35-E panel lokal Productivity
(baca-saja dahulu) lalu H35-F chat/voice, dan UI-R5 wiring
kategori Productivity ke jalur tool berizin dan UI notifier.


## H35-D2 owner acceptance dan H35-E Productivity Desktop — 24 Nov 2026

Owner mengirim log Windows untuk H35-D2 branch: 10/10 reminder,
8/8 Todo, 17/17 Calendar+Notes, 69/69 UI-R, H21 FULL 2.348
(2 skip), audit H14–H17 243/243, .NET 10 desktop build berhasil.
H35-D2 fondasi lokal tervalidasi; tidak membuktikan adanya
notifikasi Windows atau tool write berbasis percakapan.

H35-E branch aktif:
`feature/s13-d2d3h35e-productivity-desktop-readonly` dari H35-D2.
Mode read-only GUI terhubung secara typed:
PLAN > Calendar/Notes/Todo/Reminders > panel Productivity.
UI C# meminta halaman 12 item melalui `productivity.request`
(allowlist kategori, pagination, bulan Calendar) melalui IPC
`VisualVoiceFeed` ke event loop VoiceEngine, membacanya memakai
fungsi Python `satou/productivity/desktop_read.py` dan service
SQLite yang sudah ada, lalu menerima `productivity.result`.
Tidak ada query SQL langsung di WinForms, tidak ada mutasi state
untuk operasi tampil/preview, tidak ada LLM/cloud/tool/write baru.
Hanya mode Assistant aktif dan idle yang boleh melakukan request.
Saat karakter berganti panel ditutup; balasan lama diabaikan.

Tes baru `tests/test_h35e_productivity_desktop.py` menggunakan
database sintetis/temp dan pemeriksaan kontrak IPC, serta tes
lama UI-R yang sebelumnya mengasumsikan Productivity disable permanen
diperbarui mengikuti jalur baca-saja ber-guard.

Status H35-E **BELUM diterima** sampai build Windows, pengujian
regresi H21 full, pengujian real GUI screenshot, scroll, user data
dan batas multi-monitor beres. Lihat:
`docs/S13_D2D3H35E_PRODUCTIVITY_DESKTOP.md`.
Berikutnya H35-F adalah perubahan data via preview/approval terpisah,
lalu UI-R5 integrasi fullscreen/quiet hours/notifikasi.


## H35-E2 — Dockable Productivity Windows (pending Windows acceptance)

User confirmed H35-E acceptance on Windows: 12/12 new tests, 69/69 UI-R,
H21 FULL 2360 tests (2 skipped), successful .NET build and voice/avatar launch.
The next UI iteration opens Calendar, Notes, Todo and Reminders as independent
resizable desktop windows, with optional browser-style tab grouping and separation.
Backend remains existing Python read-only IPC and SQLite services, with no new
permissions or mutations. Follow
`docs/S13_D2D3H35E2_DOCKABLE_PRODUCTIVITY.md` for the manual test matrix.
H35-E2 is **not** owner-validated yet.


## H35-E3 — Universal Tool Workspace (Windows acceptance pending)

On 24 Nov 2026 the owner requested a Windows Terminal/browser-like tab workspace
shared by ALL future tools, plus fixes for the H35-E2 ContextMenuStrip disposed-
object crash and disappearing avatar while Python voice continues. This branch
provides an initial five-tab UI: Console model, Calendar, Notes, Todo, Reminders.
It removes persistent Pisahkan/Gabung headers in favor of '+', native tab drag/drop,
context menus and keyboard shortcuts. The Console uses gated existing chat IPC
(**not PowerShell**). Deferred menu disposal, local .NET UI error logging and
Python GUI exit diagnostics are in place. Read-only Productivity backend is
unchanged. Full lifecycle isolation, restart, all-tool catalog, shell/TTY
embedding and restored workspace layout remain future work.
Reference: `docs/S13_D2D3H35E3_UNIVERSAL_TOOL_WORKSPACE.md`.
**No owner Windows build/interaction success has been reported for H35-E3 yet.**


## H35-E3b — Workspace polish and cursor-aligned detach (Windows acceptance pending)

Owner's 24 Nov 2026 screenshot confirms H35-E3 tabs and model Console respond on Windows.
Review of attached tests: initial H35-E2 legacy contract had 2 stale source assertions;
H35-E3 reduced focused failure to 1 **false-positive** rejecting `cmd.exe` in a comment;
Windows .NET build succeeded with 3 nullable warnings. H35-E3b corrects that test,
adds explicit null lookup handling in WinForms, a modernized dark titlebar/tab treatment,
single centered Productivity empty state, contextual detail/pagination, and Console
status without duplicate stale `[Memproses...]` transcript lines.

On drag, a non-activating, click-through preview now tracks cursor position using
the tab's original mouse-down offset; on release outside the tab bar, the real new
workspace uses the same preview-aligned position, clamped to pointer monitor. The
backend, permission checks and local-only data remain unchanged.

Docs: `docs/S13_D2D3H35E3B_WORKSPACE_POLISH_DRAG.md`.
**H35-E3b build + manual Windows drag behavior not yet verified**.
