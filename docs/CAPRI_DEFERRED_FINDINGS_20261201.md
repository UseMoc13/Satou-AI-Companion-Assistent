# Capri deferred findings — 2026-12-01

Source: owner log Pasted text(20261201-144155).txt, AIE-01B2A commit 998a0dd628a1cd21e83df13f01018c2e85cbe4d4. Do not expand AIE to fix these now.

| ID | Observation | Future milestone / acceptance |
|---|---|---|
| DEF-01 | Confirmed mic input HALO! answered with unrelated Python/PostgreSQL commentary (lines 1343–1373); 12-turn restored dialogue context, memory shadow candidates=0. Root cause unknown. | Personality & Memory: audit actual backend/prompt/history/intent routing; greeting direct and relevant with fresh/restored history, no unrelated facts or unnecessary questions. |
| DEF-02 | Ollama first token 23.91s, first audio 28.06s, total response 36.47s (lines 1348–1373). Startup printed gemma3:4b and lazy local Qwen preload text; actual backend identity needs verification, not inferred. | Startup & model routing: benchmark cold/warm, actual selected provider/model, route persistence, no unrequested preloads. |
| DEF-03 | RequestsDependencyWarning for urllib3/chardet/charset_normalizer at startup (line 1315). | Dependency maintenance: inspect environment and lock compatible versions; no blind package upgrades. |
| DEF-04 | Whisper detected es score 0.18; confirmed transcript HALO! correct (lines 1328–1343). | Voice/STT: check Indonesian short utterance behavior, avoid treating language score as correctness. |
| DEF-05 | Existing CS0649 SettingsForm.receiveFacts warning (line 36). | Settings maintenance: investigate unused receiver separately. |

Supertonic steps=6 preserved; stream 3/3, no >=1s underruns, max queue wait 54ms (lines 1337–1369). Not evidence that all audio problems are resolved. CIAE native/model acceptance still pending, frozen 89/200 and four unsafe proposals, zero execution/network in evaluation. No permission or model changes in AIE-02A.
