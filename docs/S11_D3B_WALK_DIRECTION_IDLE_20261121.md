# S11-D3B — Directional Walk, Idle Transition and Edge Feedback

## Entry gate

Owner confirmed S11-D3A manual walk success (distance and speed adjustable). Windows smoke run: 266 checks passed; .NET 10 Windows build and `python main.py --voice --avatar` startup passed. This change branches from `feature/s11-d3a-manual-walking` and does **not** merge or alter the validated teleport/voice core.

## Changes

- Capri Desktop **Classic only** uses 240×384 `walk.png` directional sprite mirroring. User can set its native facing in Settings (right/left). Mirroring applies only to the walk image; subtitles, chat, dock, Modern and CapriCore are never flipped.
- The GUI movement controller exports the active direction and a bounded `EdgeLimited` flag. Pressing a Walk button near a monitor edge returns a short informative message rather than silently failing or crossing monitor bounds.
- After an uninterrupted Classic walk, the last walk frame fades over the normal Classic standing pose for **260 ms**, with no extra timer, extra file, or body art from another pose family. Manual Stop, drag, voice activity, recall, hide or settings changes cancel the fade immediately.
- All new preferences are local visual-only JSON and validated. Older saved preferences get a safe default native facing (`right`) and retain existing walking enable, distance and speed values.
- Manual walking stays disabled by default. There is no autonomous movement, privilege, tool permission, image capture, microphone command to walk, or LLM-driven motion.

## Validation (Windows PowerShell in repository root)

```powershell
git fetch origin
git switch --track origin/feature/s11-d3b-walk-direction-settle
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
python main.py --voice --avatar
```

## Manual visual acceptance

1. Appearance: Capri Desktop Classic + Enable Manual Walking. Walk left then right. If the sprite looks backward, change **Arah asli sprite walk.png** and retry; avatar should face travel direction without flipping dock or chat.
2. Walk a full step without interruption; check that it blends into its matching idle pose without a blank frame or transparency flash. Test 80 and 480 px/s.
3. Move the avatar near either monitor edge and click toward the edge. If clamped, a status line should say the distance is shortened. At the edge, it should say no more movement in that direction. No monitor crossing.
4. During walking or settling, press Stop, drag the avatar, change pack, hide/recall, change pose/size or start voice F9. No stray motion or delayed sprite should remain.
5. Switch to Capri Desktop Modern, CapriCore or another model: movement still works; **no Classic `walk.png` frames** should be overlaid.
6. Verify Balanced, Eco and Static; Static refuses walking, Eco remains capped. Restart and verify native facing is persisted; previous speed/distance settings should remain.
7. Recheck Capri Glitch and Electric recall, right-click chat toggle, left-click Settings toggle and typed chat; confirm they behave as in the previous accepted milestone.

Desktop visual tests cannot run in the available non-Windows environment; report their actual result separately from source checks and portable smoke test additions.

## Next gate

After Windows acceptance, S11-D3C may introduce optional edge/perch and movement intents, still opt-in. No autonomous roaming until performance, interruption and user-consent gates are explicitly passed.
