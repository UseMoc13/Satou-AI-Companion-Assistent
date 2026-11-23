# S11-D2B4 — Capri Desktop playback-chunk mouth timing and Classic transition easing

## Result / intent

S11-D2B3 passed 171 desktop smoke checks, 54 dock render combinations and
independent Capri Desktop/CapriCore render checks on the user's Windows PC.
This stage adds an **optional display-only mouth timer** and short reaction
crossfade while preserving the confirmed Modern/Classic pose-family separation.

### Playback signal already available

`satou/voice/supertonic_live.py` and `satou/voice/live_stream.py` call
`on_chunk(piece)` from the audio playback-start callback. VoiceEngine
publishes a cumulative text packet `voice.partial` to the GUI at that point.

`AvatarForm` now passes only the packet's **cumulative character length**,
not its contents, into `CapriLipSync.NotePlaybackPartial()`. The GUI's
existing private phase feed and subtitle rendering remain unchanged.

The "Chunk-aware" setting estimates a bounded per-chunk animation window
from newly delivered characters (approximately 60ms/character plus a small
lead, restricted to 0.5–14 seconds). Lip movement stops in estimated quiet
gaps and at the next idle phase. The first partial can arrive while the
GUI still sees "processing"; it is retained for the upcoming speaking
transition. Stale partials received after the turn ends are ignored.

**Important limitation:** text length is a timing heuristic, not WAV
amplitude detection, forced alignment, visemes or phoneme-level lip sync.
TTS chunks may speak at different rates, so real visual articulation is
approximate. For a future exact timing system, the Python playback loop
would need to send validated audio-duration or amplitude-envelope metadata
through the one-way visual feed.

### Settings

Appearance → Capri Desktop now exposes "Gerakan mulut Capri" with:
- `chunk` (**default**): bounded playback-chunk-aware mouth animation
- `continuous`: animate mouth for the full speaking phase
- `off`: no mouth overlay

For TTS backends that do not emit voice.partial, `chunk` gracefully
falls back to continuous during the speaking phase. If `OnSpeaking`
visual effects are disabled or the avatar is in Static Mode, the mouth
stays closed without changing sound output.

The mode is a string allowlist stored in the existing gitignored local
`workspace/avatar/behavior-preferences.json`. Existing preferences
(with no CapriMouthMode) migrate to the `chunk` default. Unknown
or duplicate preference fields are rejected as before.

### Animation transition

The Classic standing click/summon artwork now fades into the matching
`idle_legacy.png` during the final ~180ms. This uses the same 240×384
body anchor and does not affect voice priority, click cooldown, or TTS.
Modern continues using its small consistent idle bob; neither family
may silently borrow a different family's body sprites.

`CapriPoseFamily.Select()` supports an optional mouth-frame override.
`-1` closes the mouth; 0–4 renders an existing same-family mouth overlay.
The torso frame continues on its previous timeline while voice phase
changes and while lip playback timing is updated.

### Performance and safety

- No new imported images, fonts, binary assets, Python dependencies or API calls.
- No raw audio, words, transcripts, predictions or private text retained by
  CapriLipSync (only bounded integer lengths and local monotonic ticks).
- No change to voice recording, TTS synthesis, speaking phase authority,
  tool permissions, model routing or memory.
- Balanced uses the existing native sprite cadence, Eco preserves the capped
  FPS, Static still stops animation; the LRU remains limited to 3 textures.
- Only Capri Desktop uses the enhanced mouth timer. CapriCore, legacy Satou,
  and user-supplied custom character packs remain unchanged.

### Windows tests

Stop Satou first, then:

    git pull origin feature/s8-3-supertonic-local-backend
    dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
    dotnet build apps/satou-desktop/Satou.Desktop.csproj
    dotnet run --project apps/satou-dock-render-smoke/Satou.Dock.Render.Smoke.csproj
    python -m unittest tests.test_gui_text_chat_s11c -v
    python main.py --voice --avatar

Desktop smoke: expect **191** checks (20 new checks).
Render smoke: 54 dock checks + 2 Capri families + extra
Modern/Classic mouth overlays and Classic reaction transition cases,
using previously imported local artwork.

Manual checklist:
- Appearance → Capri Desktop → try Chunk-aware, Continuous and Off.
- F9 (recording, processing) mouth remains closed.
- Speaking animates mouth using matching 116px or 240px overlay; body
  angle and horizontal position stay stable.
- On a long streamed reply, check whether the mouth visibly pauses
  between chunks and closes at the end or after ESC.
- Classic click and recall fade into the legacy standing sprite without
  abrupt flashing; Modern never shows grin.png or arrive.png.
- Switch CapriCore / original Satou, then back; verify no visual cross-talk.
- Eco / Static / model switching / voice-off mode remain normal.
- Restart: mouth mode persists.

The authoring environment cannot run .NET Windows Forms. Successful
Windows build/runtime validation must be supplied by the user; no new
third-party artwork is redistributed in this commit.
