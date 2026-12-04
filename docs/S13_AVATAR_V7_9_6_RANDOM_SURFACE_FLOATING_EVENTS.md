# Avatar V7.9.6 — Random Surface + Floating Events

Base: feature/s13-avatar-v7-9-5-hybrid-recall-stable

## What changes

Capri Desktop's ambient scene scheduler is enabled *only when the user
explicitly checks Master random events*. The previous startup override
`SceneRandomEvents = false` and experimental `avatarPoseEventsEnabled`
gate prevented settings from working. Defaults remain opt-out.

Teleport destinations now include:
- Random eligible application titlebar: land in native perch.png or
  laydown.png with window anchor/facing and existing window follow.
- Taskbar: land in corresponding native perch/laydown with taskbar anchor.
- Free coordinate on any selected active monitor: end in idle or locked
  Floating (Capri Modern), retaining the existing floating bob and glitch.
- If no eligible rest surface exists, a requested perch/laydown falls
  back to a safe free-floating destination (not an invalid seated pose).

The window/taskbar order is randomized per attempt; window and taskbar
can be disabled separately. The monitor selector can target any active
monitor or remain restricted to Capri's current monitor.

Ambient teleport can transition from a *previous ambient* perched/lying
pose. It does not interrupt a manually selected perch or a user-requested
dock recall. It runs only when idle: no active voice, drag, walk, transit,
chat or settings panel. No input synthesis, screen image read, AI tools,
new files or external networking.

The current Capri Ribbons V7.9.3 FX remains the visible animation.
Each scene teleport uses the existing FX scope settings (Recall).

## Controls

Settings > Random Events:

- Master random events (OFF by default)
- Teleport acak (OFF by default)
- Jendela aplikasi acak (OFF by default, geometry-only)
- Taskbar (ON by default, subject to master toggle)
- Semua monitor (ON by default, subject to master toggle)
- Interval emote (30-360 seconds)
- Bobot event Teleport
- Bobot event setelah teleport: Idle, Floating (new, default 25),
  Perch, Laydown, Sleep, Dance, Glitch
- Durasi pose after sitting/lying

All weights are relative rather than literal probabilities. Setting all
landing weights except Floating to zero forces Floating for random
teleports. With master OFF, no scheduled random teleport occurs.

## Windows checks

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s13-avatar-v7-9-6-random-surface-floating-events
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

- Enable Master and Teleport, set Interval emote 30s and Teleport
  weight high, other event weights zero.
- To test Floating only: Floating landing weight 100, other landing
  weights zero. It must stay aloft after the teleport rather than fall.
- Enable Jendela + Taskbar and set Perch/Laydown weights; check random
  landings on both surfaces, facing, movement following, and fallback.
- With two monitors, switch Semua monitor ON/OFF and observe destination.
- Toggle master OFF and confirm no further ambient teleport is scheduled.
- Confirm no ambient action occurs during voice, drag, settings/chat, or
  while manually seated on dock.
- Restart: all new settings must persist and the default remains OFF.
- Verify V7.9.5 Hybrid Recall, hide from dock, dangle gravity, and
  Capri Ribbons still function.

Build and interactive Windows rendering not verified in author environment.
No `form.png`, `disapires.png`, Capri Rift, or external sprite assets.
