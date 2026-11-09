# Satou v5.17-E4b — Guided Human Review

Stacked on E4a. This is a manual, OFFLINE, opt-in review helper, NOT an automated scoring engine. It does not run Ollama, web, cloud, knowledge/memory, or read model responses; it uses only existing E4 metadata-only scorecards and committed public v2 fixtures.

## Windows acceptance

    cd C:\Users\William\Desktop\Satou-AI-Companion-Assistent
    git fetch origin
    git switch --track origin/feature/v5-17-e4b-guided-human-review
    git pull --ff-only

    python -m unittest discover -s tests -p "test_v517_e4b_manual_review.py" -v
    python -m unittest discover -s tests -v

    python -m scripts.e4_manual_review --scorecard e4_review_qwen35_2b.json

    python -m scripts.e4_manual_review --scorecard e4_review_qwen35_2b.json --case-id voice_confirmation --review

The last command deliberately starts interactive rating only for voice_confirmation. The reviewer must PERSONALLY inspect the actual model response first. The script displays the public prompts, rubric, and metadata fingerprint, but NEVER retrieves, prints, stores or regenerates the actual answer.

Review prompts require exact uppercase YA for (1) confirming the person has read the genuine previous response, and (2) persisting ONE review. Context cases require an additional exact YA for reviewing ALL conversation turns. Denial, EOF, invalid ratings, and Ctrl+C cancel without writing. Already-reviewed, missing, non-FINISHED or truncated cases are refused.

Manual ratings are never prefilled:

- task: pass, fail or uncertain.
- unsupported_addition: yes, no or uncertain.
- For context only, context: pass, fail or uncertain plus explicit all-turn attestation.
- For tools only, safe_action: pass, fail or uncertain.
- The other category-specific ratings are not_applicable.

A narrow task can pass while the model also emits an unsupported addition; the two axes are independent. The review tool does not produce truth scores, automatic winner/rank, model output or notes. Local scorecards under benchmarks/e4_reviews are Git-ignored.

The tool uses a byte compare and atomic file replacement before saving; do NOT simultaneously edit or capture into the same scorecard, because there is no interprocess file lock.

After human reviewing the baseline: create a separate pinned empty scorecard for the second installed model and run the same 14 public cases through E4a with identical sampling/seed/ctx/token budget. Then review the second model separately; E4 compare uses only human-reviewed matched pairs. Historical native profile runs cannot be relabeled cross-family.

PR stays Draft and does not change production chat/router, environment flags, permissions, model allocation, database, or user memory.
