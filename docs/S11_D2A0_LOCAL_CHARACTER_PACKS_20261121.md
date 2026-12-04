# S11-D2A0 — Local character pack manager

Precedes the expression/event foundation; no AI, voice, protocol or permission changes.
Settings > Appearance selects one active model. The original model remains
protected and supports the legacy chibi/full folders. Imported model packs use
one common sprite set with both size presets, no automatic art scaling between
distinct chibi and full drawings. Switching is immediate; invalid selection keeps
the existing avatar. Missing saved packs fall back to default on startup.
Only the active pack is decoded into memory.

Add: select a source folder named with a lowercase slug (letters, digits,
hyphens, up to 40 characters) containing a v1 manifest and PNG strips. Import
copies only referenced assets and recognized license/notice files into ignored
workspace/avatar/packs; it rejects existing IDs and linked paths. Remove:
confirmed archive move into workspace/avatar/removed-packs, not permanent
deletion. To restore rename the archived folder to its former ID and import it.
Refresh discovers local installations. Original model cannot be removed.
No code, scripts or ZIP packages are loaded from character folders.

## Optional Capri personal-use visual pack
Read https://github.com/lachydotmcg/capri-desktop/blob/cc191246cf10981aa577ca75f460e428f21589ab/LICENSE.md .
The upstream project permits noncommercial personal testing; credit and
third-party rights remain relevant. No Capri art is committed to Satou.
Use only if you have the necessary rights and accept the upstream terms.
From the repository root:
```powershell
python -m pip install "Pillow>=10.4"
python scripts/install_capri_visual_pack.py --accept-noncommercial
```
The explicit installer downloads pinned PNG and LICENSE files, checks Git
blob hashes, converts palette PNG to RGBA and writes the local ignored pack.
It creates a standing idle and an approximate speaking clip using the jaw
overlay. Recording, processing and confirming fall back to idle, not distinct
expressions. No full Capri runtime, skin scripts, voice, computer controls or
audio-driven lip sync. Balanced/Eco/Static continue to constrain rendering.

## Windows validation
Build, run desktop smoke, test both model sizes, select original/Capri,
restart, archive active pack, import a custom valid pack, reject invalid
manifest and duplicate ID. Check F9, chat, speech, settings and static mode.
Verify git status and check-ignore; never force-add third-party artwork.
