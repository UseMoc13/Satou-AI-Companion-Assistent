# C16-G22.1 PRE-UPDATE BASELINE BACKUP — 2026-11-27 WIB

**IMMUTABLE PRE-IMPLEMENTATION SNAPSHOT.** New feature branch `feature/c16-g22-1-bounded-foreground-navigation` was created from the owner-verified G21.5 checkpoint `feature/c16-g21-5-rate-hint-index-tip-cursor-consistency`, *before changing any application code*.

Latest owner Windows log `Pasted text(20261127-112725).txt`:
- Focused G21.5 **18/18 PASS**, curated G9 offline **915/915 PASS** (camera OFF, cursor_moves=0, cloud OFF).
- Desktop .NET build **SUCCESS**, one existing `CS0649 SettingsForm.receiveFacts` warning.
- Desktop smoke **824/0 PASS**.
- `.\Start-Capri-Full.cmd` Capri Voice/Chat/Avatar started and F9 ready; owner states "sepertinya sudah aman".
- No detailed independent native hold UP/F12/STOP matrix or G22 action run was provided. Owner approved starting next milestone.

Permanent G21.5 owner checkpoint: [C16_G215_OWNER_WINDOWS_ACCEPTANCE_CHECKPOINT_20261127.md](C16_G215_OWNER_WINDOWS_ACCEPTANCE_CHECKPOINT_20261127.md) (parent commit `096fff5a6e8d8a8bcac8dfafa0d3f84a18537e83`, later docs-only status updates).

**New G22.1 requested scope**: Forward/Backward navigation by gesture, default OFF, selectable only as Trigger once per deliberate 150ms Open Palm rearm and configured Trigger/Cooldown (20ms minimum). No keyboard keys (Alt+Left/Right disallowed), scripts, URLs, microphone, cloud, arbitrary app window control or navigation if foreground destination cannot be recognized.

Safety design: foreground browser/explorer must be known and under physical mouse cursor. Unknown process/window/desktop/other active window fails closed. Use only bounded synthetic mouse XBUTTON1 (back) / XBUTTON2 (forward), paired DOWN+UP with UP-only recovery. Reuse G19.3 exclusive input lease, F12/STOP, pointer takeover guard, G20.2 user consent, 12 actions/30s rolling quota and neutral rearm; no autorepeat, no Hold, no MoveCursor on navigation pose. No launch on profile Save. No changes to Mic/Voice.

Potential risk: `SendInput` mouse XBUTTON targets the hovered window. A foreground app must be corroborated with window under cursor (including top-level parent) and a narrow process+window-class allowlist; if not known, fail closed without input. Native browser window behavior needs owner testing, not assumed. Foreground changes may race input dispatch; check context immediately before injection as tightly as feasible.

**No source changes existed at time this file was first committed.** G22.1 QA and implementation documents follow separately. Never reset/clean local user untracked backups or mapping JSON.
