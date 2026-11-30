# H36-C6D.1 — Settings Configuration Schema Parity & Runtime Recovery (2026-11-30)

## Owner acceptance update — 2026-11-30

On branch feature/h36-c6d1-settings-schema-parity, the owner reported Settings safe again, focused Python 20/20 PASS, planner GUI/settings schema smoke 148/148 PASS, desktop build PASS (one existing CS0649 warning), and successful Capri startup twice. H36 and H39 GitHub workflow runs 46382172575 and 46382172470 completed successfully on 621a87ad1c4c3ee5acad1493a5934538ef596da3. Settings recovery is owner-reported PASS; detailed individual page persistence, native live standing consent, revocation, C6C multi-popup and C5 voice acceptance are not established by this log. Preserve the scoped checkpoint and keep Draft PR #86 unmerged. Next H36-C7A is preview-only, no new tool authority.

## Baseline and incident

Stacked on `feature/h36-c6d-cloud-tool-standing-consent` at `09001816cfd1788428d5a8726702a267639dfd66`. Preserve the previous synthetic checkpoint and Draft PR; do not merge.

Owner Windows report: focused C6D Python 20/20 PASS, managed planner smoke 76/76 PASS, WinForms build PASS (existing CS0649 receiveFacts warning), full Capri startup PASS. Opening Settings repeatedly failed, including after restart. The owner supplied desktop-errors.log: KeyNotFoundException for SATOU_CAPRI_GROQ_PLANNER_SHADOW at SettingsForm.BuildFields line 4668, constructor line 608. This is a Settings UI regression, not a Groq or model error. Native C6D acceptance is BLOCKED until the hotfix is verified.

## Root cause and changes

Four declarative Settings fields were missing from both SafeEnvSettings.Defaults and boolean validation:

- SATOU_CAPRI_GROQ_PLANNER_SHADOW
- SATOU_CAPRI_GROQ_REVIEWED_SHADOW
- SATOU_CAPRI_GROQ_GUI_PLANNER
- SATOU_CAPRI_VOICE_TOOL_SELECTION

All four are registered with false defaults and exact true/false validation. Missing/invalid values remain OFF. Adding arbitrary .env keys is not supported. BuildFields uses TryGetValue before creating an editor, logs only the unregistered source-owned key, displays an unavailable row and skips its editor/save registration. No silent enablement or secret logging.

The existing C6D versioned terms, per-tool flags, Python policy, independent Agent Desktop opt-in, canonical-only cloud input, local-only results, revocation checks, use budget and manual fallback are unchanged. Planner flags are prerequisites, not a consent receipt. Voice tool selection still requires its prior F9/F8 and local consent flow.

## Regression coverage

The existing cross-platform planner GUI smoke now links the real SafeEnvSettings implementation and embeds the actual SettingsForm source as test data (not WinForms execution). It checks that every declarative SATOU_* tuple key is in the allowlist (44 distinct keys at this revision), with a nonvacuous extraction guard, and verifies four feature flags default OFF with missing/invalid .env, persist explicit ON/OFF, reject invalid and unknown writes, preserve an unrelated synthetic secret line, and cannot grant C6D terms/tool authorization by themselves. Existing C6D contract tests remain.

Static source comparison performed: 44/44 tuple keys registered after the fix. Expected managed smoke count: 148 checks at this revision, pending actual execution. No new real Groq call or Windows native GUI test was performed in the patch authoring environment. Do not record PASS for unexecuted tests. Existing CS0649 is unrelated to the reported exception and not modified here.

## Owner QA (pending)

From the existing Windows checkout (close Capri before switching):

```powershell
git fetch origin
git switch --track origin/feature/h36-c6d1-settings-schema-parity
python -m unittest discover -s tests -p "test_h36_c6d_cloud_tool_standing_consent.py" -v
dotnet run --project apps/satou-planner-gui-smoke/Satou.PlannerGui.Smoke.csproj --configuration Release
dotnet build apps/satou-desktop/Satou.Desktop.csproj
.\Start-Capri-Full.cmd
```

1. Open, close and reopen Capri Settings; verify AI Models and Voice pages render, including the four restored flags and the C6D terms panel.
2. Verify the planner/voice flags reflect saved local preferences; on a fresh config they are OFF. Explicitly enable the three planner flags if testing C6D, save ordinary local settings, and restart. Do not enable voice selection unless separately testing that feature.
3. Follow the full C6D owner acceptance in [the original specification](H36_C6D_CLOUD_TOOL_STANDING_CONSENT_20261130.md): default no standing grant, explicitly accept system_status only, restart, /plan system no-repeat path, restricted tool manual fallback, revoke while running and verify manual flow returns. Test agent only with separate Agent Desktop opt-in.
4. Check Settings still opens after restart and inspect recent desktop-errors.log entries; do not paste .env/API keys. Old errors can remain in the log.
5. If practical, test Settings for Satou separately. Keep native C5 voice and C6C negative consent scenarios NOT TESTED until specifically exercised.

## Checkpoint policy

Implementation branch: `feature/h36-c6d1-settings-schema-parity`. Keep stacked Draft PR; CI and owner acceptance pending at authoring. No owner-accepted checkpoint or merge until actual evidence. Preserve previous C6D synthetic checkpoint.
