# CTR-02E — Settings-based registered app launch grant

## User experience

The registered-app launch command (`agent_desktop_launch`) uses the existing
per-command Settings grant as its explicit, persistent approval. Once the user
enables and saves this individual command grant, Capri does not show a modal
approval dialog for every launch.

## Required authorization checks

Every launch still requires all of the following at dispatch time:

1. Capri is the active character and Assistant is enabled.
2. Local Tool Mode is active and its existing live consent/terms are valid.
3. The existing legacy app-launch category consent is enabled.
4. The exact `agent_desktop_launch` per-command grant is enabled and its policy
   version matches.
5. The request is an explicit Capri-prefixed text command.
6. The deterministic parser resolves exactly one built-in target: Notepad,
   Calculator, or Paint.
7. The owner-side adapter binds the validated scope to the exact canonical
   intent target (`app:<name>)); caller-supplied or model-generated targets
   cannot widen the scope.
8. The existing local executor performs its target checks and returns the
   dispatch result.

The live settings and consent are re-read for every request. Revoking the
command grant, legacy consent, or Local Tool Mode blocks the next dispatch.
No broad category grant is created by enabling the individual command.

## Out of scope

This change does not convert other sensitive commands (capture, clipboard,
UI interaction, browser navigation, notifications, physical interaction, or
workflows) into standing grants. Their existing approval policies remain
unchanged. The C3 one-time approval ledger and trusted UI bridge remain
available for those commands.

## Validation required

Run the focused Python tests, C7B routing regression, and WinForms build on
Windows. Then manually verify:
- grant disabled: Capri refuses and no app opens;
- grant enabled and saved: repeated explicit launches do not show an approval
  dialog and only the named allowlisted app opens;
- grant revoked while Capri is running: the next launch is refused;
- compound, ambiguous, non-Capri, or non-allowlisted requests are refused.
