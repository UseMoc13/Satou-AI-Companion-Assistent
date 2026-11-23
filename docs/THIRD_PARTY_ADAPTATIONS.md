# Satou AI — Third-party adaptation ledger

This file records provenance of **actually copied or modified code and
assets**, distinct from architectural research and references. The Satou
repository is currently private and used for personal, noncommercial
experiments. That does not make third-party rights interchangeable.

| Upstream | License / rights | Role in project | Code/art copied into this milestone? |
| --- | --- | --- | --- |
| [CapriCore](https://github.com/CapriChooms/CapriCore) | Original app code GPL-3.0-only; character art/voice rights separate | Reference for turn coordination, UI/runtime separation, authorization | **No** |
| [Capri Desktop](https://github.com/lachydotmcg/capri-desktop) | PolyForm Noncommercial 1.0.0 with Required Notice attribution; third-party fan-character rights may exist | Reference for WinForms overlay, window geometry, sprite layout | **No** |
| Satou geometric desktop placeholder | Original source-drawn geometry in `apps/satou-desktop/AvatarForm.cs` | Temporary window/resize/IPC benchmark | No borrowed assets |

**Future integration rules:**
1. For every actual copied module, record upstream repository,
   immutable source revision, file path, original license, attribution,
   adaptations and any required third-party dependencies.
2. Retain upstream copyright/SPDX/required notices where applicable.
3. Do not assume PolyForm-licensed code and GPL-derived modules can be
   freely relicensed or redistributed together; seek legal review
   before distribution or commercial use.
4. Never commit API keys, personal memories, screenshots, WAVs or
   unclear-rights Capri fan character/voice assets.
5. Favor original Satou chibi/full-size artwork with explicit rights
   for its intended use.

Source reference and conceptual reimplementation alone are **not**
represented here as a claim that code has been copied.
