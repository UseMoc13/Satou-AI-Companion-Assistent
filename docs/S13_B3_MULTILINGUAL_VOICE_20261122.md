# S13-B3 — Multilingual Capri voice and digital effects

Owner verified S13-B2: 14 focused tests passed, live layering works,
Supertonic streaming works, Kokoro warmup 1.61 seconds, subsequent
responses/ESC worked. Full regression not supplied. Owner chose
Supertonic for Indonesian Capri, original Kokoro for English.

Explicit hybrid TTS backend routes clauses after the full reply:
- Indonesian / ambiguous clauses: Supertonic ID.
- Confident English clauses: Kokoro EN.
- Manual SATOU_HYBRID_LANGUAGE=id or en overrides the rule-based detector.
- Mixed-language sentences are not perfectly separable; no word-level
  code switching, external language detector or new model required.
- Only on Kokoro synthesis failure, use Supertonic EN for the unspoken
  part and remaining English clauses of this reply with a visible warning.
- Keep Supertonic warm; lazily load Kokoro on first English phrase.
  Both can remain resident on CPU. Close both on shutdown.
- Same saved Capri speaker and DSP settings across both engines when
  Studio enabled. Voice timbres remain different; not voice cloning.
- Preserve existing explicit Supertonic streaming, Kokoro, Piper and
  other defaults. Hybrid is post-response chunked, not token streaming.

Voice Studio now previews ID/EN/auto, selects Supertonic F1-F5 (inherit
uses .env) and Kokoro ID -1 (inherit), 53, 2, 6, 21. Existing schema 1
preset files load with new fields defaulted. Robot and Glitch 0..100,
default 0; original CPU ring modulation and short stutter/bitcrush
effects after layering, not sample-identical to Capri's implementation.
Dry preview ignores DSP but keeps selected speaker. Save character
persists per-character settings. Preview language is not saved;
live hybrid language is controlled by the environment. The shared
Studio is still standalone; primary WinForms Settings integration
and actual persona/avatar switching scheduled together in S13-C.
No new dependencies, models, cloud services or RVC.

## Windows acceptance

Close Satou before Studio. From repo root:
```powershell
python -m unittest discover -s tests -p "test_multilingual_voice_s13_b3.py" -v
python -m unittest discover -s tests -p "test_live_voice_s13_b2.py" -v
python -m scripts.voice_studio
```
Select Capri, language id, choose F1-F5 and preview; select en, Kokoro 53,
preview. Try robot/glitch separately, reset to zero if unwanted. Save Capri
profile and verify Satou remains independent. Close Studio.

```powershell
$env:SATOU_TTS_BACKEND="hybrid"
$env:SATOU_HYBRID_LANGUAGE="auto"
$env:SATOU_VOICE_STUDIO_ENABLED="true"
python main.py --voice --avatar
```
Ask via chat to reply exactly "Halo, apa kabar? How are you today? Selamat pagi."
Check backend logs id Supertonic, en Kokoro, id Supertonic. Test Indonesian,
English, ESC, next turn, shutdown. If ambiguous, test id/en manual overrides
by restarting. For microphone EN recognition, the existing STT language
configuration is independent. No new persona or avatar switch yet.

```powershell
python -m unittest discover -s tests -q
Remove-Item Env:SATOU_TTS_BACKEND,Env:SATOU_HYBRID_LANGUAGE,Env:SATOU_VOICE_STUDIO_ENABLED,Env:SATOU_VOICE_STUDIO_CHARACTER -ErrorAction SilentlyContinue
```
16 new focused tests. Expected 1208 discovered (1192 prior estimate +
16; full Windows run pending). Tests mock synthesis and playback; listening
is separate. Next S13-C character manager, shared context and desktop
Settings integration. RVC, HD voice and further benchmarks deferred.

Reference: Capri Desktop Voice.cs at dff1a78fc22be9fb12e630d1aad1a3120f0609a8.
Independent DSP, no upstream code or binaries copied. Existing provenance
ledger and voice-pack license restrictions remain applicable.
