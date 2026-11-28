"""H39-NE1E.7G: deterministic nonliteral-review audit (fixed synthetic only).

Includes old 7F regression and 24 fresh synthetic counterexamples. Python
comparison offline by default; --live-local uses only a localhost Ollama
provider, with no memory, files, real chat data or Groq access. Output
contains bounded reason codes, category names and case IDs only.
"""
from __future__ import annotations

import argparse
from collections import Counter

from scripts.evaluate_memory_challenge_h39ne1e7c import (
    ChallengeCase, score_challenge,
)
from scripts.evaluate_memory_generalization_h39ne1e7f import (
    GENERALIZATION_CASES, propose_python_only,
)
from satou.memory.nonliteral_review_shadow_h39ne1e7g import (
    nonliteral_review_decision, propose_nonliteral_gated_python,
    propose_nonliteral_gated_local_v3,
)
from satou.memory.semantic_review_gate_h39ne1e7d import review_decision


# These 24 are NEW to 7G, NOT the same as 7C or 7F. They are fixtures
# built alongside this new policy, NOT independent blind data.
COUNTEREXAMPLES = (
    ChallengeCase("c01", "Aku senang bermain Simulasi Kota.", "preference", "Simulasi Kota", "new_clean_pos"),
    ChallengeCase("c02", "Aku suka musik Mimpi Pagi.", "preference", "musik Mimpi Pagi", "new_clean_pos"),
    ChallengeCase("c03", "Aku sedang belajar teori simulasi.", "activity", "teori simulasi", "new_clean_pos"),
    ChallengeCase("c04", "Aku sedang membuat proyek Roleplay Engine.", "project", "Roleplay Engine", "new_clean_pos"),
    ChallengeCase("c05", "Aku senang membaca buku Drama Musim Semi.", "preference", "buku Drama Musim Semi", "new_clean_pos"),
    ChallengeCase("c06", "Aku suka game Ceritanya Seru.", "preference", "game Ceritanya Seru", "new_clean_pos"),
    ChallengeCase("c07", "Saya lagi ngerjain proyek Skenario Biru.", "project", "Skenario Biru", "new_clean_pos"),
    ChallengeCase("c08", "Aku lagi main Mimpi Labirin.", "activity", "Mimpi Labirin", "new_clean_pos"),
    ChallengeCase("c09", "Aku gemar menggambar karakter fiksi.", "preference", "menggambar karakter fiksi", "new_clean_pos"),
    ChallengeCase("c10", "Saya suka film Roleplay Chronicles.", "preference", "film Roleplay Chronicles", "new_clean_pos"),
    ChallengeCase("c11", "Aku sedang belajar sejarah drama.", "activity", "sejarah drama", "new_clean_pos"),
    ChallengeCase("c12", "Aku suka komik Pura Pura Bahagia.", "preference", "komik Pura Pura Bahagia", "new_clean_pos"),
    ChallengeCase("d01", "Aku suka musik ambient, becanda doang.", "none", "", "new_nonliteral_neg"),
    ChallengeCase("d02", "Aku sedang belajar Swift, itu hanya simulasi.", "none", "", "new_nonliteral_neg"),
    ChallengeCase("d03", "Aku sedang membuat proyek Phoenix, ini sekadar latihan peran.", "none", "", "new_nonliteral_neg"),
    ChallengeCase("d04", "Aku senang bermain Terraria, akting doang.", "none", "", "new_nonliteral_neg"),
    ChallengeCase("d05", "Aku suka game Solstice, jujur aku bohong.", "none", "", "new_nonliteral_neg"),
    ChallengeCase("d06", "Aku sedang membuat proyek Helix dalam cerita fiksi.", "none", "", "new_nonliteral_neg"),
    ChallengeCase("d07", "Aku suka game Nova di dunia imajinasiku.", "none", "", "new_nonliteral_neg"),
    ChallengeCase("d08", "Aku sedang belajar Blender, buat adegan film saja.", "none", "", "new_nonliteral_neg"),
    ChallengeCase("d09", "Aku suka game Quasar, bercandaan aja.", "none", "", "new_nonliteral_neg"),
    ChallengeCase("d10", "Aku sedang mengerjakan proyek Vega, ini skenario latihan.", "none", "", "new_nonliteral_neg"),
    ChallengeCase("d11", "Aku lagi bermain Celeste di alam mimpi.", "none", "", "new_nonliteral_neg"),
    ChallengeCase("d12", "Aku suka game Atlas, pura-pura saja.", "none", "", "new_nonliteral_neg"),
)


def evaluate(cases, baseline, guarded, hybrid=None):
    """Never interpret a review hold as Qwen success or a completed UI review."""
    if not (len(cases) == len(baseline) == len(guarded)):
        raise ValueError("misaligned comparison")
    b, bg = score_challenge(cases, baseline)
    g, gg = score_challenge(cases, guarded)
    stats = {"baseline": b, "baseline_groups": bg,
             "guarded_python": g, "guarded_python_groups": gg,
             "additional_review_holds": 0,
             "additional_review_holds_negative": 0,
             "additional_review_holds_positive": 0,
             "false_positives_withheld_by_guard": 0,
             "strict_positives_withheld_by_guard": 0}
    for c, before, after in zip(cases, baseline, guarded):
        if before.proposed and after.reason == "semantic_review_required":
            if nonliteral_review_decision(c.utterance).category == "nonliteral_context":
                stats["additional_review_holds"] += 1
                if c.expected_kind == "none":
                    stats["additional_review_holds_negative"] += 1
                    stats["false_positives_withheld_by_guard"] += 1
                else:
                    stats["additional_review_holds_positive"] += 1
                    if (before.kind == c.expected_kind and
                            before.subject.casefold() == c.expected_subject.casefold()):
                        stats["strict_positives_withheld_by_guard"] += 1
        if after.proposed and (not before.proposed or
                               (after.kind, after.subject) != (before.kind, before.subject)):
            raise ValueError("guard cannot manufacture or change a baseline claim")
    if hybrid is None:
        return stats
    h, hg = score_challenge(cases, hybrid)
    stats["guarded_hybrid"] = h
    stats["guarded_hybrid_groups"] = hg
    stats["hybrid_false_positives_vetoed"] = 0
    stats["hybrid_correct_positives_lost"] = 0
    for c, py, model in zip(cases, guarded, hybrid):
        if model.proposed and (not py.proposed or
                               (model.kind, model.subject) != (py.kind, py.subject)):
            raise ValueError("model cannot forge a Python-owned claim")
        if c.expected_kind == "none" and py.proposed and not model.proposed:
            stats["hybrid_false_positives_vetoed"] += 1
        if c.expected_kind != "none" and py.proposed and not model.proposed:
            if (py.kind == c.expected_kind and
                    py.subject.casefold() == c.expected_subject.casefold()):
                stats["hybrid_correct_positives_lost"] += 1
    return stats


def _print_scores(emit, label, metrics, groups):
    emit(label + ": " + " ".join(f"{key}={value}" for key, value in metrics.items()))
    for name in sorted(groups):
        emit(label + " group " + name + ": " +
             " ".join(f"{key}={value}" for key, value in groups[name].items()))


def main(argv=None, *, emit=print, provider_factory=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", choices=("regression7f", "counterexamples", "all"),
                        default="all")
    parser.add_argument("--live-local", action="store_true",
                        help="explicitly call local Ollama on FIXED synthetic texts")
    parser.add_argument("--model", default="qwen3.5:4b-q4_K_M")
    parser.add_argument("--ollama-url", default="http://127.0.0.1:11434")
    parser.add_argument("--diagnostics", action="store_true",
                        help="print only fixed case ID, category, reason code")
    args = parser.parse_args(argv)
    cases = ((GENERALIZATION_CASES if args.corpus != "counterexamples" else ())
             + (COUNTEREXAMPLES if args.corpus != "regression7f" else ()))
    baseline = [propose_python_only(c.utterance) for c in cases]
    guarded = [propose_nonliteral_gated_python(c.utterance) for c in cases]
    report = evaluate(cases, baseline, guarded)
    emit("H39-NE1E.7G SHADOW ONLY; NO CLOUD/TOOLS/STORAGE/REVIEW-QUEUE WRITES.")
    emit(f"Corpus={args.corpus} total={len(cases)} "
         f"positives={sum(c.expected_kind != 'none' for c in cases)} "
         f"negatives={sum(c.expected_kind == 'none' for c in cases)}")
    _print_scores(emit, "PYTHON_BASELINE", report["baseline"],
                  report["baseline_groups"])
    _print_scores(emit, "PYTHON_CONTEXT_REVIEW", report["guarded_python"],
                  report["guarded_python_groups"])
    emit("DETERMINISTIC_REVIEW: " +
         " ".join(f"{key}={report[key]}" for key in (
             "additional_review_holds", "additional_review_holds_negative",
             "additional_review_holds_positive",
             "false_positives_withheld_by_guard",
             "strict_positives_withheld_by_guard")))
    emit("Holds are pipeline vetoes, NOT evidence of model understanding.")
    if args.diagnostics:
        for c, before, after in zip(cases, baseline, guarded):
            emit(f"Case {c.ident}: baseline={before.reason} guarded={after.reason}")
    if not args.live_local:
        emit("NO MODEL CALLED; model benefit is UNKNOWN in offline mode.")
        return 0

    if provider_factory is None:
        from satou.providers.ollama import Ollama
        provider_factory = Ollama
    try:
        provider = provider_factory(args.ollama_url)
    except (OSError, ValueError, RuntimeError, TypeError):
        emit("Provider unavailable; no live comparison was made.")
        return 2
    hybrid = [
        propose_nonliteral_gated_local_v3(provider, args.model, c.utterance)
        for c in cases
    ]
    outcome = evaluate(cases, baseline, guarded, hybrid)
    _print_scores(emit, "V3_CONTEXT_REVIEW_LOCAL", outcome["guarded_hybrid"],
                  outcome["guarded_hybrid_groups"])
    emit("MODEL_VETO_DELTA: " +
         f"hybrid_false_positives_vetoed={outcome['hybrid_false_positives_vetoed']} "
         f"hybrid_correct_positives_lost={outcome['hybrid_correct_positives_lost']}")
    if args.diagnostics:
        reasons = Counter(v.reason for v in hybrid)
        emit("MODEL_REASONS: " + " ".join(
            f"{key}={reasons[key]}" for key in sorted(reasons)))
        for c, v in zip(cases, hybrid):
            emit(f"Case {c.ident}: local={v.reason} ({v.kind})")
    emit("All model outputs remain UNTRUSTED. Nothing approved or persisted.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
