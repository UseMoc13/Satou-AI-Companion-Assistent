# S14 — Settings Dark Theme, Themed Scrollbars & Live Feature Audit

Base: `feature/s14-settings-dual-theme-foundation`.

## Delivered

- Satou now uses a dark charcoal/navy minimal palette, blue-grey
  highlights and Windows dark-title/native-control mode.
- Capri retains the plum/magenta Night City style.
- Both sidebar and scrolling settings pages use a compact owner-painted
  scrollbar overlay. It tracks the WinForms AutoScroll position, handles
  mouse drag, track click, wheel and keyboard arrows/page/home/end.
  The underlying native scrollbar still handles scrolling/clipping.
- Sidebar groups now collapse instead of displaying every page at once.
  Navigating programmatically to a Memory page expands its group.
- Removed duplicate Capri teleport controls from the Avatar and Pose
  pages. The single **Teleport FX** page contains Capri Ribbons, Hybrid
  Recall and FX tuning for Capri Desktop, and generic effects for Satou.
- Appearance now focuses on model, display, walking and avatar size.
- A retired editable "Legacy Facts" subsection is no longer displayed in
  Memory Library. Old records remain intact; no migration or deletion.
- Other pack FX selector no longer offers Capri-specific glitch/ribbons
  modes. No persisted selection is deleted.
- SafeEnvSettings default display values updated:
  `SATOU_MODEL_CHAT=qwen3.5:4b-q4_K_M`,
  `SATOU_STT_MODEL=small`, `SATOU_TTS_BACKEND=supertonic`.
  Existing `.env` values remain authoritative and unchanged.
- Local Capri fallback model is labelled accurately: the current
  Companion cloud provider is Groq and is *not* changed here.
- Kept supported runtime fallbacks such as Piper and approved Voice
  options; they must not be removed without confirming their usage.

## Live vs retired

| Feature | UI decision | Reason |
|---|---|---|
| Capri Ribbons, teleport FX, Hybrid Recall | Active, unified Teleport FX page | In use since V7.9.x |
| Pose/surface calibration, random events | Active, Capri Desktop only | Used by scene/physics |
| Shared Voice, runtime, dock and chat | Active | Backed by validated settings |
| Memory Library and review/initiative | Active | Preserve user data/feedback flows |
| Editable Legacy Facts subsection | Hidden from primary Settings | Superseded by structured Memory Library; data preserved |
| Gemma3 as default chat model | Replaced in UI defaults | Current Satou local path uses Qwen3.5 |
| Whisper base and generic TTS auto defaults | Replaced in UI defaults | Current project uses Whisper small / Supertonic |
| Older Piper fallback | Retained | Still explicitly supported by runtime config |
| Experimental/unsupported fancy toggles | Not introduced | No phantom controls or implied permissions |

## WinForms notes

- `SettingsThemeScrollBar` is owner-painted and placed **over** the
  native white scrollbar, not in place of ScrollableControl's layout.
  This retains wheel/keyboard/scroll-range behavior while giving it a
  theme-consistent thumb and track. Confirm hit testing and resize at
  different display scaling.
- The sidebar group index remains unchanged internally so existing
  callbacks such as `ShowMemoryLibrary()` keep working.
- The editor still uses immediate persistence for avatar settings and
  explicit save/restart for .env. No misleading unsaved Apply button
  was added.
- There is no screenshot scraping, cloud access or new tool permission.

## Windows validation

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s14-settings-dark-scrollbar-cleanup
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

Verify:
1. Capri night city UI: neon scrollbar on sidebar + Appearance, sidebar
   group collapse, native scrollbar is not exposed as white strip.
2. Teleport FX: Ribbons preset, intensity, custom duration, Hybrid
   Recall, preview; settings persist after restart.
3. Appearance page no longer duplicates teleport settings. Pose & Surface
   keeps calibration. Random Events retains monitor/taskbar/floating.
4. Switch to Satou: dark navy UI, generic FX only, no Capri Pose/Motion/
   Random Events. Existing model and Voice settings still save.
5. Memory Library has no retired Legacy Facts editor, but notes and
   review remain. Do not delete historical memory data.
6. Test sidebar programmatic navigation to Memory Library, wheel,
   draggable thumb, Home/End, focus/Tab, DPI 100%-150%, small windows.
7. Switch back Capri, restart and confirm behavior preferences intact.

**Not run on the user's Windows environment yet.** Validate build,
smoke and visual checks before merging into the main development branch.
