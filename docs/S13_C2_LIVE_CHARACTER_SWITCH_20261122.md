# S13-C2 — Live character switching and context

Owner verified C1 hotfix: 6 focused tests PASS, full 1236 discovered OK
(2 skipped), both managed startup paths working. First earlier Ctrl+C
traceback fixed in C1; startup cancellation tests passed, actual aborted
preload not shown in latest log. 386 C1 desktop smoke checks passed previously.

## Scope

Managed startup only (--character or --choose-character / SATOU_CHARACTER).
Settings > Appearance > Gunakan Satou / Gunakan Capri, or right-click avatar
> Ganti karakter. The GUI sends a strict versioned character.switch message
with correlation ID, origin and target. Only the managed feed can enqueue
the request; neither LLM nor transcript can execute it. Python rejects stale
origin and non-idle phase, active reply/confirmation worker, or pending
transcript/editor. No tool approval, mic operation, shell, model or env
change in that handler. Identity, Supertonic preset, memory scope and
history commit in the authoritative main event loop after queue acceptance
of character.result. A bounded FIFO protects character acknowledgements
from eviction by ordinary status/subtitle traffic. If preparation or
ack enqueue fails, keep previous identity. Chat composer blocks until
the matching acknowledgement; timeout keeps it locked (late acknowledgement
can recover). A pipe disconnect closes GUI as before. Missing visual assets
use existing placeholder policy. No new art/downloads.

One Assistant and Ollama provider; Whisper model stays resident. Supertonic
may reload its voice worker on the first utterance after a speaker change;
this is separate from LLM preload. Name, personality and preset follow the
active character. The existing preset file and current display preferences
are retained. Avatar animates using the selected pack; old art disposed and
scene/walking/transit reset on swap. Managed visual dropdown stays locked
and the old legacy pack preference is not overwritten.

Two bounded in-memory LLM histories (24 messages each), and two bounded
chatbox logs (50 turns each), restored on return to a character. These are
session-local, not persisted on restart. Shared user facts and separate
structured assistant facts from C1 remain in one SQLite database. Manual
notes, persistent legacy conversation logs and tool audit remain shared;
no retroactive migration or complete long-term memory isolation. C3/D will
handle integrated Voice Studio and expanded memory/personality controls.
No new model benchmark, dependency, or live voice FX work.

## Windows validation

Close current app before switching branch/build.

```powershell
git fetch origin
git switch --track origin/feature/s13-c2-live-character-switch
python -m unittest discover -s tests -p "test_live_character_s13_c2.py" -v
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke
python main.py --voice --avatar --choose-character
```

Start Satou. Use chat to ask "Siapa namamu?", then tell Satou a temporary
test word (e.g. 'apel') in ordinary conversation. Wait for playback and
idle. Right-click avatar and select Ganti karakter > Capri; verify avatar,
dock name, GUI chat name, independent chat log, preset and identity. Ask
Capri its name, tell it a different temporary word ('jeruk'), then use
Settings > Appearance > Gunakan Satou. Verify Satou's original chat log
and context resume. Return to Capri; verify its separate history. Do not
rely on small-model exact recall as the sole check; offline history tests
check actual context isolation. Test during speech and recording; switch
is rejected/disabled. Press ESC, wait for idle and retry. Test repeated
switches and F9/F8/F7, chat, screen search approval. No Ollama/Whisper
startup sequence should repeat during a normal switch. Check preset speaker
changes may take a first-utterance load. Close once.

```powershell
python -m unittest discover -s tests -q
```

16 new focused tests; expected full discovery 1252 (including two existing
skips). Windows build, GUI acceptance, focused and full tests pending.
Next C3: integrated Character Settings & Voice Studio without duplicate
audio worker/overlapping playback.
