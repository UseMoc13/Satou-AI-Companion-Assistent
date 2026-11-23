# S11-D2A1 — Expression & Event Foundation (initial)

This is a deliberately bounded, local-only visual foundation. The source
repo's existing JSONL voice feed is unchanged; no new permissions, tools,
camera/screen sensing, proactive voice messages or extra LLM inference.

## Architecture and events

`CompanionBehavior` is a deterministic, pure state reducer. It provides a
snapshot containing voice phase, expression, pose, gesture, source, priority
and an idle blink flag. Supported phase transitions are the five existing
states: idle / recording / processing / confirming / speaking.

Voice takes priority (100) and cancels any transient reaction, so stale
summon/click visuals can never replay after a new voice turn. Voice mappings:
recording=attentive, processing=thinking, confirming=confused,
speaking=attentive, idle=neutral. These are UI state labels, *not*
inferences about the user's feelings or the model's consciousness.

Local bounded reactions, only in idle:
- avatar.summoned -> happy / wave (priority 60, 1400ms, 1750ms cooldown)
- model.switched -> happy (priority 55, 1200ms, 1600ms cooldown)
- avatar.clicked -> surprised (priority 50, 900ms, 1500ms cooldown)
- chat.opened -> attentive (priority 30, 800ms, 1200ms cooldown)

Unknown events are rejected. Lower-priority events cannot displace active
reactions. A reaction expires to neutral; it never generates a chat, tool
action or audio. Gesture and pose are data-only slots for future animation
assets. Blink is a lightweight periodic preview of the geometric fallback
only; no timer is added. Static mode disables blink and suppresses transient
UI reactions, preventing one-shot faces from becoming stuck on screen. Voice remains active
even if all optional visual reactions are disabled.

`AvatarForm` routes existing voice.phase messages and local UI events to
the reducer. The local geometric fallback varies eyes/mouth for happy or
surprised, preserves speaking mouth and voice-phase eye colors, and blinks
when idle. The dock's status tooltip includes the current expression; no
new label is drawn below the character. The active PNG sprite pack (including
Capri) remains fully compatible, but it cannot show new emotion-specific
frames until an opt-in expression animation catalog is added in S11-D2B.
No third-party artwork is added.

## Preferences

New Settings > Behavior: visual reactions, direct click reactions and
micro-blink toggles. The data are three booleans stored in the ignored
`workspace/avatar/behavior-preferences.json`. The parser rejects unknown,
duplicate or non-boolean fields and safely uses defaults for missing/corrupt
files. There is no modification to .env, AI routing, memory or permissions.

## Windows validation

```powershell
git pull origin feature/s8-3-supertonic-local-backend
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet run --project apps/satou-dock-render-smoke/Satou.Dock.Render.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
python -m unittest tests.test_gui_text_chat_s11c tests.test_voice_avatar_feed_s11 -v
python main.py --voice --avatar
```

Expect 133 desktop smoke checks (21 new); the existing dock renderer smoke
remains 54 combinations. Test Capri and default model, summon-click during
idle, click during recording/processing, switch packs, disable reactions,
disable blink, Static mode, F9, typed chat, chat close/reopen, hide/reveal
avatar, restart preferences and exit. Python processes are not changed.

The authoring environment has no dotnet runtime or Windows display: builds,
WinForms painting and microphone tests require user-side execution.
