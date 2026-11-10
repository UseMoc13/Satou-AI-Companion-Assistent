# Satou v6 S4 — Interactive Vocabulary Learning

S4 extends S2 (Personal Vocabulary) and S3 (Contextual Speech Correction).
**Learned aliases are stored locally, separately from the bundled catalogue,
conversation history, user-profile memory, and research knowledge.**

## Explicit approval and opt-in

Set `SATOU_STT_VOCAB_LEARNING=true` in your private `.env`, then restart
Satou. The feature is **OFF by default**. Existing STT hints and S3 correction
will continue to work when learning is off.

When Satou makes a contextual correction proposal:
- **F8** accepts the proposed transcript for the LLM and (if learning is
  enabled) adds the approved heard-name pair to the local alias store.
- **F9** rerecords; nothing is stored or sent.
- **ESC** cancels; nothing is stored or sent.
- Normal F8 confirmation for a low-confidence transcript without a specific
  S3 correction proposal does **not** create a learned alias.

Only alias pairs are stored. No full transcript or recording is saved.

## CLI manual teaching (works even when automatic F8 learning is off)

In the interactive text CLI (`python main.py`, **not** voice mode):

```
/vocab-add ark nights | Arknights
/vocab-learned
/vocab-forget 1
```

Manual addition is a deliberate user command, not an automatic voice action.
The canonical name must already appear within the 591-entry bundled
`data/vocabulary/custom_vocabulary.json` catalog.

The local store is at:
`data/vocabulary/learned_aliases.json` (excluded by existing `.gitignore`).
Changing or deleting the file affects only learned aliases, not the bundled
vocabulary or the personal memory DB.

The store is constrained to 200 aliases, a file limit of 64 KiB, phrase limits
of 100 characters, and atomic replacement. Corrupt data is not overwritten
by an attempted save.

## Runtime matching

`load_personal_vocabulary()` merges the bundled catalog with learned
aliases in memory. Confirmed aliases take precedence over matching seeded
suggestions. Even a saved alias **still requires F8** when an S3 correction
proposal is displayed; learned aliases are not automatically inserted into
Whisper hotwords. This avoids untrusted overcorrection.

## Testing

```powershell
git fetch origin
git switch feature/stt-interactive-vocabulary-s4
git pull origin feature/stt-interactive-vocabulary-s4

python -m unittest tests.test_interactive_vocabulary_learning -v
python -m unittest discover -s tests -v
```

To test audio:

```powershell
# Private local .env file:
# SATOU_STT_VOCAB_LEARNING=true
python main.py --voice
```

Say an alias as part of a game-related sentence (e.g. "Aku main ark night").
If a correction is proposed, press F8, then check `/vocab-learned` from
`python main.py` in a later session. Press F9/ESC in separate trials and
check that neither creates a new alias.

## Backlog (not implemented here)

- F7 typed transcript correction and correction-to-vocabulary flow
- Push-to-talk, toggle recording, toggle + "Halo Satou" wake word
- General fuzzy/phonetic candidate generation for new names
- S1 recorded-audio ground truth WER/CER benchmark

No changes to those features are bundled in S4.
