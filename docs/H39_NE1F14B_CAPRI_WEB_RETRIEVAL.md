# H39-NE1F14-B — Desktop Chat retrieval

Based on milestone A commit `bebd1d91`. Owner exercised Automatic and Ask First in A and deferred the remaining manual acceptance until the roadmap is ready.

- Automatic sends one fixed public query for eligible Python or PostgreSQL questions. An explicit instruction to search uses the approval path.
- Ask First displays the exact public query and provider. Type `Ya, cari` or `Tidak dulu`. The offer expires after three minutes and is consumed by the next typed turn. Escape clears it. With voice confirmation enabled, F9 can record the choice and F8 confirms the transcript. The voice route can resolve an existing offer only.
- Manual requires an explicit search request and typed approval. Off disables the new Capri path. The existing Satou search setting is independent.
- Configure Tavily or SerpApi using the existing provider and API key settings. One provider is used per request, with basic Tavily search and a limit of ten attempts per Capri engine session. Missing key, provider failure, and empty official results are surfaced in Chat.
- The result shows indexed excerpts and official-domain URLs. Snippets do not enter the model or memory. Capri does not infer a latest version from an old excerpt. The search does not browse weather or accept raw user prompts, file paths, or device context as provider queries.
- Native web buttons and web result narration remain follow-up work, followed by roadmap C–E. An in-flight HTTP request may finish after Escape. Capri discards the result if cancelled.

## Verification

Windows Python 3.12: 95 focused tests passed, including typed and confirmed voice VoiceEngine turns with simulated Tavily/SerpApi. WinForms .NET 10 built with the existing CS0649 warning. Native Markdown renderer smoke passed all nine checks.

The full regression during development reported 5,952 tests, 16 failures and six skips on B. The isolated A baseline (`bebd1d91`) reported 5,945 tests, 17 failures and six skips. All 16 B failure names also appeared on A. The final PostgreSQL/SerpApi case was included in the focused tests. Live search and owner Windows UI acceptance remain pending.

For a later UI run, configure a provider key, restart with `Start-Capri-Full.cmd`, and use `Versi Python terbaru sekarang apa?`. In Automatic, look for a provider dispatch and official results. In Ask First, verify no dispatch before typing `Ya, cari`. Repeat and decline with `Tidak dulu`. The terminal markers begin with `[H39-NE1F14B]` and omit chat text and API keys.
