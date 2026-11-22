# S13-D1.1 — Voice continuity & advanced personality

Owner D1 validation: 14/14 focused tests, WinForms build, 386 desktop smoke
checks, full 1280 discovered OK (2 skipped). Owner observed 1–3s gaps and
sometimes missing final words. Runtime log: four chunks took 13.76s synthesis
and 35.29s playback; logged queue wait 0ms. Review found that Voice Studio DSP
ran in the playback consumer after recording queue wait, so the metric missed
style processing latency. This is a confirmed architecture issue, not proof
of every observed audio cutoff.

## Changes

- The existing synthesis producer now renders the immutable voice preset into
  a private per-chunk folder BEFORE queueing the ready audio. One producer,
  bounded queue of two, same Supertonic model and same DSP. Playback overlaps
  preparation of subsequent chunks. DSP failures still fall back to dry once.
- Profile logs now show ready-WAV DSP preparation and total DSP separately
  from playback. Queue wait is measured after the DSP is ready, but playback
  device startup, audio edge silence and naturally synthesized pauses can
  still add audible latency. First audio can be delayed by processing, and
  real-time continuity depends on synthesis + DSP throughput.
- Managed Satou/Capri sessions use conservative silence detection (PCM16
  amplitude floor 16 instead of 160) when opt-in trimming is enabled; keep
  at least 150ms of quiet edge, max removal 400ms. Add >=100ms tail padding
  after DSP. Legacy trim behavior preserved. Padding cannot reconstruct
  missing model-generated phonemes. A False synthesis result without cancel
  now raises instead of silently counting the text as complete.
- Settings > Personality adds a multiline personality prompt (max 500
  characters), Mischief Off / Ringan / Playful. Custom enabled must be on
  to use them. Same local JSON schema with optional new fields; original
  profiles migrate without changes to existing values. Runtime instructions
  remain authoritative. Custom text is a style preference, not an executable
  tool command. Strict character/request schema retained; larger bounded
  wire frame for Unicode prompts; ordinary GUI chat cap unchanged.
- Mischief level is exposed as a read-only profile input for a later event
  director. It currently influences dialogue only. No random window moving,
  cursor control, focus changes, or obstruction implemented. Future visual
  pranks require independent opt-in, cooldown, idle/input guards, immediate
  cancellation, and a separate limited allowlist. Window nudging would require
  explicit allowed windows, bounded movement and safe restoration; never
  authorize it through text style or LLM output alone.

## Windows tests

```powershell
git fetch origin
git switch --track origin/feature/s13-d1-1-voice-personality
python -m unittest discover -s tests -p "test_voice_personality_s13_d1_1.py" -v
python -m unittest discover -s tests -p "test_personality_s13_d1.py" -v
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke
python main.py --voice --avatar --choose-character
```

Use same Capri preset as before. Test one short exact response and a few
long responses (3-4 clauses), compare chat text and spoken words. Look for
ready WAV DSP logs, actual queue wait, and final synth/dsp/playback metrics.
Compare dry preview and processed preview; note if missing words happen in
one or both. If still cut, close app and try
$env:SATOU_SUPERTONIC_TRIM_EDGE_SILENCE_MS="0"
then restart; restore the override afterward. Check ESC and next response.
If heavy DSP still causes producer starvation, try temporarily zeroing
extra layer gains or use dry voice to isolate it. No new benchmark required.

Test custom prompt for Capri such as "Suka menggoda ringan, tetapi serius
ketika membantu coding." Enable and save, test normal chat, reload and
switch Satou/Capri. Old profiles remain independent. Mischief is style only.

```powershell
python -m unittest discover -s tests -q
```

10 new tests; expected 1290 discovered (2 prior skips). Actual Windows
build and test pending. Next: D2 persistent memory, D3 emotion and event
director design; playful desktop event integration after existing controls
and consent boundaries are ready.
