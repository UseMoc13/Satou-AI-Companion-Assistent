# H39-NE1F13 — Owner Checkpoint / Accepted Milestone

Date: 2026-11-29 (Asia/Jakarta)
Branch: `feature/h39-ne1f13-rich-markdown-speech`
Last feature/test commit verified by CI: `3c77d2d2dc6b446480fee48d6168d57215071934`
Status: **ACCEPTED BY OWNER / ROADMAP MILESTONE CLOSED**.
Checkpoint is documentation-only; **not** a merge to main, Git tag, or release.

## Owner acceptance evidence

The owner launched `.\Start-Capri-Full.cmd` after checkout of the NE1F13 branch and asked:
`jelaskan Python secara rinci dalam bentuk tabel`.

A native Windows ChatPanel screenshot confirms:
- Capri/Groq chat shell in Night City palette.
- Three readable table columns **Kategori / Deskripsi / Contoh Singkat**, with header, borders and multiple wrapped rows (Dasar, Sintaks, Tipedata, Fungsi, Modul & Package).
- The response is displayed as native table cells, not raw `|---|` markdown.
- The full response passed through the same typed Capri route (`backend=groq`).

Supertonic completed the real desktop playback:
- First audio reported **5.83 s**.
- **8/8** live chunks; synthesis **21.02 s**; DSP **8.60 s**.
- Playback **46.30 s**, total elapsed **52.19 s**.
- `underruns_ge_1s=0`, `peak_wait_ms=0`, `total_wait_ms=1`.
- All metrics are from this one owner sample, NOT a cross-run benchmark; synthesis/DSP/playback stages overlap and must not be summed.

User explicitly concluded that the **roadmap progress is complete** and requested a documented checkpoint. Native screenshot confirms table rendering. The audio log confirms completed playback; it does **not** independently prove the exact subjective pronunciation of every Markdown symbol. Earlier CI covers synthetic speech conversion and Guided replay.

## Automated regression gate

- [H39 Rich Markdown & Natural Speech workflow](https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46244488539) — **3/3 PASS**, Windows/Ubuntu Python and Windows .NET 10 build + native RTF smoke.
- [H39 Social Dialogue QA](https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46244488585) — **2/2 PASS**.
- GitHub code/test checkpoint source: `3c77d2d2dc6b446480fee48d6168d57215071934`. Following commits are documentation only.

## Accepted scope

- ChatPanel renders supported Markdown pipe tables (2–4 columns) as safe native RichEdit cells with styled headers and borders.
- Headings, simple lists/formatting and supported HTML list tags are visual presentation only.
- TTS receives locally derived narration rather than raw Markdown/HTML; chat/Guided retains the source answer.
- User Guided `Lengkap` reuses the cached source without a second inference.
- Existing privacy routing, Mic review, explicit permission gates and character ownership are unchanged.

## Deferred / nonblocking limitations

1. In some table **Contoh Singkat** cells, model-generated inline fenced-code tokens such as `\x60python\nprint(...)` remain shown literally and wrap tightly. If desired, later visual polish can convert literal escaped newlines within a cell to readable code blocks while preventing any execution; do not treat escape strings as executable.
2. Full Markdown/HTML support, arbitrarily wide tables, native clipboard/copy formatting, DPI/scroll stress scenarios and every voice/pronunciation corner case were not exhaustively accepted by screenshot.
3. Model factual accuracy is NOT covered. Previous testing surfaced stale Python version labels, fabricated PostgreSQL parameters and incomplete examples. The renderer can make wrong data look credible; this should be the next priority.
4. Existing unrelated runtime warnings: `CS0649 SettingsForm.receiveFacts` and Python `RequestsDependencyWarning` (urllib3/chardet/charset_normalizer mismatch). They did not stop this owner's startup, but should be triaged in a separate maintenance task.
5. The startup text still reports `model=gemma3:4b` even when typed Capri replies route to Groq; investigate labeling only if it causes operator confusion. Do not infer a provider switch from the startup label.

## Recommended next milestone: H39-NE1F14 — Technical Answer Accuracy & Source Confidence

Priority: high, after NE1F13 owner checkpoint.

Outcome:
- Distinguish **general technical question** from **private technical context** before any optional lookup or cloud dispatch, preserving the existing Groq privacy guard.
- Maintain a constrained, local read-only reference catalog for supported technical topics (e.g. PostgreSQL EXPLAIN, VACUUM/ANALYZE, Python releases/syntax) with source/version timestamps; never silently present an old version as current.
- Apply deterministic checks to suspicious version claims, unrecognized SQL settings/commands, overly precise performance thresholds, and misleading `latest` wording; surface uncertainty rather than inventing corrections.
- Optional user-authorized verification of **public/general** technical references; no screen, personal data, files, or memory sent to a cloud model without permission.
- Keep Chat/Guided/TTS grounded to the same validated or explicitly uncertain answer; never mutate provider/tool consent.
- Add synthetic adversarial tests, privacy regression, and source-freshness boundary cases.

**Not started:** roadmap proposal only, no NE1F14 code or branch created by this checkpoint.

## Checkpoint policy

Do not merge/tag/release automatically. Owner may continue on this branch or start the next milestone on a new feature branch. Preserve all local untracked files.
