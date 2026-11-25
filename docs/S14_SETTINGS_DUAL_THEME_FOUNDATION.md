# S14 — Settings Redesign: Dual Theme Foundation

Base branch: `feature/s13-avatar-v7-9-7-surface-native-teleport-fx`.

## Scope delivered in this branch

- Different live palettes based on visual model:
  - **Satou**: light minimal, navy text, muted blue accent, subtle separators.
  - **Capri** (Capri Desktop and CapriCore): Night City plum/magenta, luminous header accents and fine magenta control outlines.
- Compact 8.4pt sidebar/menu typography, 7pt group headings,
  smaller row/description typography and a dedicated section header.
- Sidebar is grouped and reordered per persona. Current settings are
  still wired to the previous validated callbacks/save logic.
- **Capri Desktop only**: Avatar, Pose & Surface, Motion, Random Events.
  Satou no longer constructs these pages at all. CapriCore receives
  the Capri theme but not Capri Desktop physics/pose editors.
- Model selection UI hides the OTHER persona's local model override
  (shared local overrides remain). The existing backend and cloud privacy
  policy are not changed by the theme.
- Voice, Dock, Memory/Personality, Chat, Runtime and keyboard reference
  are retained as shared pages where their existing code supports it.
- On character pack switch the settings window is disposed and rebuilt
  with the right theme and page registry on its next opening.
- No rewriting/migration of `.env`, memory files, behavior JSON or
  dock configuration. No new tool permissions, image assets, or online calls.
- API credentials are not added to the GUI. Capri/Groq cloud settings
  are not misrepresented as a local Ollama model selector.

## What this foundation does NOT yet do

- Replace each 4,000-line SettingsForm page with modular page classes;
  the original page builders remain to minimize regression risk.
- Remove or migrate stored historical settings: removing fields
  without checking readers would silently break legacy configurations.
- Introduce fake unsupported controls from the design concept images
  (air resistance, bounce, startup hooks, provider permissions, etc.).
- Replace the legacy page-level save buttons with an unimplemented
  transactional Apply/Cancel. Existing controls retain their real
  immediate-save/restart semantics.
- Include the reference background art in production. Night City styling
  is currently procedural WinForms colors/lines only.

## Next S14 milestones

1. S14-B: split page builders into `SettingsPages/Shared`,
   `SettingsPages/Satou`, and `SettingsPages/Capri`;
   preserve exact existing settings callbacks.
2. S14-C: move tested Capri pose/FX/motion controls into compact
   collapsible cards and keep exclusivity enforcement at builder level.
3. S14-D: audit every historical field (live, legacy read-only,
   deprecated unused) before hiding/removing it.
4. S14-E: expand pure theme components (navigation/search, shortcut
   grouping, update descriptions, layout) with accessibility/focus QA.

## Acceptance on the owner's Windows PC

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s14-settings-dual-theme-foundation
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

Test Capri settings: magenta Night City theme, compact menu, full
Capri Pose and Random Events controls; change Ribbons preset and
confirm effect still works; test hide and summon.

Switch to Satou and reopen settings: light modern minimal theme,
no Capri Desktop pose/physics/random-event sidebar items; ensure voice,
chat, models and memory still work. Switch back and verify stored
Capri preferences remain unchanged. Open from both dock and chat.

Build and live Windows visual acceptance remain unverified until
user runs the commands. Regression or theme polish feedback should
include a screenshot and smoke-test output.
