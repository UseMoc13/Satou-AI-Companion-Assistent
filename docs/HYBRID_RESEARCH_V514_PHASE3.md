# Satou v5.14 — Phase 3: Research Audit Export & Evidence Snapshot

**State:** draft feature branch, NOT merged. Previous user-confirmed
baseline: v5.14 Phase 2, **672/672 unit tests passed**.

## Goal

Export the already existing Phase 1/2 **read-only local diagnostics**
as a durable, reproducible, *unverified* snapshot for manual review.
Exporting NEVER means independent corroboration or fact verification.

## CLI

```text
/research-export CLAIM_ID json [1-30]
/research-export CLAIM_ID md [1-30]
```

Examples:
```text
/research-export 13 json 15
/research-export 13 md 15
```

Flag (add to local .env and restart Satou):
```dotenv
SATOU_RESEARCH_EXPORT_ENABLED=true
```

**Default is false.** Reading `/research-assessment`,
`/research-timeline`, `/research-next-steps`, and `/research-report`
still works without enabling export.

Every export first prints a **preview** containing sanitized
Claim ID, chosen format, estimated UTF-8 size, timeline event limit,
and a truncated comparison digest. Only input **exactly** `YA`
creates a file. `tidak`, `TIDAK`, `ya`, `YA `, Enter, EOF and
Ctrl+C cancel. The export flag does not imply consent.

## Output location

Files are saved **only** under the configured data directory,
inside a fixed child folder:

```text
SATOU_DATA_DIR/research_reports/
  claim-000013-YYYYMMDDTHHMMSSZ-<sha12>.json
  claim-000013-YYYYMMDDTHHMMSSZ-<sha12>.md
```

No user-provided file paths, filenames or extensions are accepted.
If the same name exists, Satou tries numbered suffixes `-01` to `-99`
using **exclusive create**; existing files are never overwritten.
The directory is created **only after approval**. Existing symbolic
links at the report directory are refused to avoid writing outside
the fixed destination. On supported systems, new files use
restrictive user-only permissions (0600, best effort on Windows).

A write error results in an error, never a success message.
Incomplete files from a failed write are removed. The exporter
never deletes earlier successful snapshots.

## Export content

**Both formats contain only allowlisted diagnostic fields:**
- schema `satou.research.audit.v1`, Claim ID, `unverified`,
  UTC time the snapshot was created;
- SHA-256 of the canonical **sanitized content**;
- Phase 1 flags and counts of evidence, URL scope, provenance,
  direct candidate edges, stale review versions;
- evidence ID, local labels `entails`/`contradicts`/`insufficient`,
  scope-warning codes, and per-evidence numeric counts;
- direct source-pair IDs and *heuristic* signals; manual decisions
  with explicit version and stale status;
- bounded Phase 2 timeline events (at most 30), local UTC recording
  dates, historical current/stale/superseded codes;
- fixed recommendation **codes**, not auto-executed commands;
- fixed limitations explicitly stating no fact or independence
  verification.

**Excluded by construction:** full claim text, web snippets and
quotes, raw source titles, URLs and query parameters, original_url,
publisher/author names, personal memory, API keys, tokens, raw notes,
reviewer model identifiers, model output, and any other arbitrary
stored DB strings. The Markdown version is generated entirely from
the same fixed, structured, allowlisted fields as JSON.

The SHA-256 digest **excludes the export timestamp and format**, so
the same assessed content produces the same digest in JSON and MD.
It is only a comparison aid. It is not a digital signature and does
not prove authenticity, publisher independence, or factual correctness.

## Integrity and race behavior

The preview calls the same `make_dossier` pipeline as
`/research-report`, enforcing the candidate-claim privacy gate,
five evidence record limit, 40 related URL limit, and 20-URL source
cluster window.

After exact `YA`, Satou reruns the local audit before writing.
It recomputes the sanitized digest **and re-renders the full document**
with the preview timestamp. If the snapshot changed during consent
or the preview was altered, export fails closed. The two audits
are observational SQLite reads rather than a global transaction
spanning all modules; if a concurrent external writer changes data
again after revalidation, snapshots remain *point-in-time observations*
and not an authenticated database backup.

The only writes are to the explicitly approved JSON/Markdown file:
- **no SQLite changes, migrations or new tables**;
- **no Tavily/SerpApi/Brave/Google searches**, queue runs,
  Ollama/Gemini requests, personal-memory changes or background jobs;
- **no changes to claim.status**, evidence reviews, source provenance,
  dependency review decisions or verification state.

## Windows validation

From the local Satou repository in PowerShell:

```powershell
git fetch origin
git switch --track origin/feature/v5-14-research-audit-export
python -m unittest discover -s tests -p "test_audit_export.py" -v
python -m unittest discover -s tests -v
python main.py
```

**Expected target:** **32 tests (31 initial + 1 Markdown warning regression)**, **704 total after warning fix** (672 + 31).
These numbers are **targets, not confirmed Windows test results**.

At the Satou prompt, first confirm that writing is blocked with
the default flag:

```text
/research-export 13 json 15
```

Expected: `Ekspor audit nonaktif`, no confirmation prompt.

For a denial-only test, enable
`SATOU_RESEARCH_EXPORT_ENABLED=true` in local `.env`,
restart, run `/research-export 13 json 15` and type `tidak`.
No file should be created.

For an actual export **only if you want persistent files**, type
`YA` in two separate commands:

```text
/research-export 13 json 15
/research-export 13 md 15
```

Then inspect `data/research_reports/` if you use the default
`SATOU_DATA_DIR=./data`. Both file outputs should show
`unverified` and the **same content hash** if the underlying
audit did not change between runs.

Finally, compare:
```text
/research-report 13 15
/knowledge-stats
/knowledge-claim-stats
/knowledge-review-stats
/provenance-stats
/dependency-review-stats
/search-usage
```

On the last user-verified baseline: 14 knowledge items, 14 source
URLs, 14 embeddings, 15 candidate claims, 15 evidence reviews,
10 potential source edges, 0 manual provenance/dependency reviews;
Tavily 13 and SerpApi 2 requests. These should **not** change
due to export.

## Future development

A later *read-only snapshot comparison* command may compare two
user-selected exports without exposing sensitive fields, changing
SQLite or treating changed review codes as verified facts. Not
included in Phase 3.
