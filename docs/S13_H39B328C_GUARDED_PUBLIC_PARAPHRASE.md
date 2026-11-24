# H39-B3.28c — Guarded public-concept paraphrases, local provenance + explicit opt-in

## Owner-verified baseline

H39-B3.28b1 was validated on Windows on 24 November 2026:

- Focused CLI fix: **6/6** tests passed.
- B3.28b family: **23/23** tests passed.
- All H39: **316/316** tests passed.
- H21 full: **2707 tests, 2 skipped — OK**.
- Live `/groq-concept on`, `status`, `off` and `/groq-mode off` worked with no false `Command tidak dikenal` output.

Those results validate B3.28b1, **not** this new B3.28c branch. The latter requires its own Windows tests.

## Goal and hard security boundaries

The exact catalog of 4 public questions remains the only external content the new path is permitted to send. This stage adds a small deterministic **full-string language grammar** for Indonesian paraphrases, not a broad ML intent classifier, arbitrary free-text upload, translation of device information, memory access or user-specific context.

Examples recognized locally and converted before HTTP:

| Typed terminal input | Groq receives |
| --- | --- |
| `Bisa jelaskan apa itu screenshot?` | `Apa itu screenshot?` |
| `Screenshot itu apa sih?` | `Apa itu screenshot?` |
| `Gimana cara kerja kamera?` | `Bagaimana cara kerja kamera?` |
| `File dan folder itu bedanya apa?` | `Apa perbedaan file dan folder?` |
| `Apa kegunaan kamera?` | `Apa fungsi kamera?` |

Examples that **must not** be approved include `Jelaskan screenshot ini.`, `Apa itu screenshot di layar saya?`, `Gimana cara kerja kamera saya?`, messages with appended secrets/paths/URLs, quotes, newlines, unrelated text and commands for actual screen/camera/file access. Unknown, unusual or ambiguous forms default to the existing local Qwen privacy route.

Only the source-controlled canonical public question and source-controlled public system instruction reach the Groq HTTPS provider. The final transport still calls `is_exact_public_concept_payload()` with precisely two approved messages; no custom history, raw typed string, OCR, screenshots, files, tool results or local memory. No additional network calls, tool privileges or stored user text are introduced.

## Explicit consent and trusted text origin

Three separate gates are required before a **non-exact paraphrase** can reach Groq:

1. `SATOU_GROQ_CHAT_ENABLED=true` and manual `/groq-mode on`;
2. `SATOU_GROQ_PUBLIC_CONCEPT_ENABLED=true` and manual `/groq-concept on` (exact canonical questions);
3. NEW `SATOU_GROQ_CONCEPT_PARAPHRASE_ENABLED=true` and manual `/groq-concept flex on`.

All environment flags default to OFF. The `flex` command works only while both `/groq-mode` and `/groq-concept` are already active. Its status is separately visible with `/groq-concept flex status` and `/groq-concept status`. `/groq-concept flex off`, `/groq-concept off`, `/groq-mode off/reset/on`, and manual `/groq-style A/B/C` switches revoke this extra permission. API rate-limit cooldown is **not** reset by switching style.

The CLI wraps **only** its active terminal-typed Groq turn with the exception-safe `trusted_groq_terminal_turn` context; model text, direct internal callers, voice, GUI and tools are not automatically marked trusted. This does not magically prove all input origins: it is an explicit trust-boundary mechanism internal to the current CLI implementation. The general cloud text filter remains unchanged.

An additional no-text counter `paraphrase_successes` counts successful canonical Groq calls originating from recognized paraphrases, without retaining which phrase was entered. Normal exact template calls remain unchanged. No change is made to personality A/B/C, Qwen fallback prompts, last-turn QA, Knowledge Store, avatar or audio.

## PowerShell validation

~~~powershell
git fetch origin
git switch feature/s13-h39b328c-guarded-public-paraphrase
git pull --ff-only origin feature/s13-h39b328c-guarded-public-paraphrase

python -m scripts.preview_public_paraphrases_h39
python -m unittest discover -s tests -p "test_h39b328c*.py" -v
python -m unittest discover -s tests -p "test_h39b328b*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m scripts.run_h21_validation --mode full --deep
~~~

## Optional live Satou test (public topics only)

Make sure a valid key is available in the current PowerShell session. Do not print, commit or paste `GROQ_API_KEY` into logs or messages.

~~~powershell
$env:SATOU_GROQ_CHAT_ENABLED="true"
$env:SATOU_GROQ_PUBLIC_CONCEPT_ENABLED="true"
$env:SATOU_GROQ_CONCEPT_PARAPHRASE_ENABLED="true"
python main.py --character satou
~~~

~~~text
/groq-mode on
/groq-concept on
/groq-concept flex on
/groq-concept status
Bisa jelaskan apa itu screenshot?
Gimana cara kerja kamera?
Apa beda file dan folder?
Apa kegunaan kamera?
Apa itu screenshot di layar saya?
/groq-concept status
/groq-concept flex off
Bisa jelaskan apa itu screenshot?
/groq-concept off
/groq-mode off
/exit
~~~

Expected with live Groq access: four recognized paraphrases return `[groq-public-concept]`. Both `public_concept_successes` and `paraphrase_successes` become 4. User-specific screen references stay `[qwen-local-privacy]`. Once `flex off` is issued, the same paraphrase again stays local. If an earlier local screen tool intercepts an input, this new Groq route is not invoked. This is not evidence of device reading.

### Limitations

- This is an intentionally **finite grammar** around four approved public concepts; it does NOT support all synonyms, code-switching, personal follow-up context or broader open-domain education. Don't add blanket regexes that authorize device data.
- A non-zero success count reports use of the canonical route, not the factual correctness of a model answer.
- The ordinary opt-in Groq chat still uses an imperfect text privacy heuristic. This change does not resolve broader PII detection or local Qwen's unsupported claims about current screen contents.
- No live results or Windows regression claims are made for this branch until owner verification. After successful QA, a later stage can evaluate explicit one-time approvals for wider public educational queries with provenance, redaction and auditable user consent. Keep the safe canonical-only boundary until then.
