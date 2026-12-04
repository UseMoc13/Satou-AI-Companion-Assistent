# CTR-02G — Mass Restore Recovery and concise feedback

Owner accepted CTR-02F (87df4d09) conversationally; detailed automated rerun not supplied. Checkpoint: checkpoint/capri-ctr02f-owner-accepted-20261204.

## Evidence

User transcript: minimize all: 2 verified + 4 already satisfied; restore all: Firefox restored/maximized, next possession not verified, 5 remaining. Firefox still possessed afterwards. The transcript establishes partial restore, not the exact native failure reason. Individual maximize repeated the same status twice. Conversational output contained repetitive local activity ideas, incoherent fiction, missed sarcasm, and fabricated book details.

## Change

- Preserve existing single-owner sequential transfer, immutable exclusion, permissions, no-modal mass dispatch and native action verification.
- Batch records the exact possession cancellation reason and writes bounded lifecycle diagnostics. Suppress intermediate possession receipt hints and visual echoes; final batch result remains the only result feedback.
- Allow a matched, focused target with pending visual settling to wait within the existing deadline instead of treating an incomplete render as immediate failure.
- For restore only: if the exact original target is verified as normal/maximized and remains focused, allow continuation after NO_SAFE_BOUNDS or ACTIVATION_TIMEOUT. Do not retry or force focus; count OS restore success and report visual skip separately. Refuse recovery on changed identity, user focus change, permission, stop or failed restore. This is an explicit visual fallback, not silent Direct mode.
- Release settled possession on possession failure when safe; preserve existing cancellation guards. Individual already-state reply keeps cached voice sentence and replaces redundant detail with compact target/state.
- Tests added: 3 Python structural cases and 10 managed policy checks. Not yet executed on Windows. Expected totals 79 Python avatar, 3122 managed, 1088 desktop smoke, 6 dialogue.

## Owner QA

M01: Open 5–6 disposable ordinary app windows (including differently sized windows). Sequential minimize all, then restore all. No extra confirmation. Verify all eligible targets are restored, no mid-batch Face fallback for successful transfers, final Face.
M02: Restore a small window without safe possession anchor; if Windows restore verified and focus held, expect visual skip reported; otherwise truthful partial. Copy exact lifecycle reason if it fails.
M03: User focus change/stop/permission revocation, excluded active window, direct mode, saved/unsaved close protections remain intact.
M04: "Capri, perbesar" on already maximized possession; no repeated sentence. Final audio matches cached acknowledgement and batch result.
M05: Automated tests/build and normal chat regression.

Do not claim complete runtime fix from source changes alone. Next CTR-03 audit, then CIE according to approved roadmap.


## Owner acceptance — 2026-12-04 (commit 2f5b4af7)

Owner reports M01 Mass Restore Recovery PASS, M02 Possession Visual Recovery PASS, M03 Safety & Exclusion PASS, M04 Tool Response & Audio PASS, M05 General Regression PASS. Local verification: Python avatar command suite 79/79, Dialogue Bank 6/6, AIE/ACE managed policy 3122/3122, Desktop Smoke 1088/1088, .NET 10 Windows desktop build succeeded with zero errors and one CS0649 warning (SettingsForm.receiveFacts). Owner confirms branch fast-forwarded to 2f5b4af7 and launched Start-Capri-Full.cmd. CTR-02G is accepted; checkpoint checkpoint/capri-ctr02g-owner-accepted-20261204.

Runtime notes: requests emitted RequestsDependencyWarning because installed urllib3/chardet/charset_normalizer versions do not match its supported combination. The log shows two cached bulk-partial playbacks after startup. This alone does not prove duplicate playback of one request; correlate batch request IDs and completion outcomes during CTR-03. Do not silently upgrade packages or alter the user's environment as part of the app fix. The startup line model=gemma3:4b describes one startup/profile log and is not sufficient evidence that typed Capri turns used that model: later lines explicitly report typed Capri route: groq_active and typed Capri reply backend=groq. Verify per-turn routing in CIE-01.

## Next

CTR-03 full tool and command audit, followed by CIE-01 diagnostics. Do not claim CIE conversation quality changes until routed-model evidence and owner QA.
