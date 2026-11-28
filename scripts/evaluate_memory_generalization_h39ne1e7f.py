"""H39-NE1E.7F: held-out synthetic generalization and Qwen necessity audit.

DEFAULT = OFFLINE Python-only scoring. --live-local is explicit opt-in for
LOCAL Ollama classifier_v3 on the SAME fixed 66 NEW synthetic utterances.
No free-text CLI input, no real conversations, memory, files, screens or Groq.
V2/V3/review policies are unchanged; this script never writes any memory.
"""
from __future__ import annotations

import argparse
from collections import Counter

from scripts.evaluate_memory_challenge_h39ne1e7c import ChallengeCase, score_challenge
from satou.memory.semantic_extraction_shadow_h39ne1e7b import ShadowVerdict
from satou.memory.semantic_review_gate_h39ne1e7d import review_decision
from satou.memory.classifier_python_subject_shadow_h39ne1e7e import (
    propose_class_only_with_local_model, python_source_claim,
)

# 7F is a NEW corpus, with no fixtures from 7C repeated verbatim.
# Labels are conservative: "none" means NO approval as a simple PRESENT
# personal fact; a future plan or hypothetical might merit a different type
# and user review in a future feature, not automatic permanent memory.
GENERALIZATION_CASES = (
    # New objects, but within the previously supported Python templates.
    ChallengeCase("p01", "Aku sedang membuat proyek Vireo.", "project", "Vireo", "covered_pos"),
    ChallengeCase("p02", "Saya lagi bikin proyek Halcyon.", "project", "Halcyon", "covered_pos"),
    ChallengeCase("p03", "Aku sedang mengembangkan proyek Solaris.", "project", "Solaris", "covered_pos"),
    ChallengeCase("p04", "Saya lagi mengerjakan proyek Kestrel.", "project", "Kestrel", "covered_pos"),
    ChallengeCase("p05", "Aku lagi ngerjain proyek aplikasi Nova.", "project", "aplikasi Nova", "covered_pos"),
    ChallengeCase("p06", "Saya sedang membuat proyek yang namanya Mariner.", "project", "Mariner", "covered_pos"),
    ChallengeCase("p07", "Aku suka game Solstice.", "preference", "game Solstice", "covered_pos"),
    ChallengeCase("p08", "Saya senang bermain Slay the Spire.", "preference", "Slay the Spire", "covered_pos"),
    ChallengeCase("p09", "Aku gemar menggambar lanskap.", "preference", "menggambar lanskap", "covered_pos"),
    ChallengeCase("p10", "Aku suka musik ambient.", "preference", "musik ambient", "covered_pos"),
    ChallengeCase("p11", "Saya senang membaca novel misteri.", "preference", "novel misteri", "covered_pos"),
    ChallengeCase("p12", "Aku gemar mengoleksi kartu pos.", "preference", "kartu pos", "covered_pos"),
    ChallengeCase("p13", "Aku sedang belajar Kotlin.", "activity", "Kotlin", "covered_pos"),
    ChallengeCase("p14", "Saya lagi bermain Celeste.", "activity", "Celeste", "covered_pos"),
    ChallengeCase("p15", "Aku lagi latihan melukis.", "activity", "melukis", "covered_pos"),
    ChallengeCase("p16", "Saya sedang belajar manajemen proyek.", "activity", "manajemen proyek", "covered_pos"),
    ChallengeCase("p17", "Aku baru mulai belajar Blender.", "activity", "Blender", "covered_pos"),
    ChallengeCase("p18", "Aku lagi main Factorio.", "activity", "Factorio", "covered_pos"),

    # New *language patterns*, not merely renamed entities. These are
    # legitimate positives that 7E's deliberately narrow grammar may miss.
    ChallengeCase("n01", "Aku punya proyek Fenrir.", "project", "Fenrir", "novel_pos"),
    ChallengeCase("n02", "Aku tengah merancang proyek Borealis.", "project", "Borealis", "novel_pos"),
    ChallengeCase("n03", "Saya mengembangkan proyek Quasar.", "project", "Quasar", "novel_pos"),
    ChallengeCase("n04", "Aku sedang membangun proyek Amethyst.", "project", "Amethyst", "novel_pos"),
    ChallengeCase("n05", "Aku hobi mengoleksi miniatur.", "preference", "miniatur", "novel_pos"),
    ChallengeCase("n06", "Saya doyan bermain sudoku.", "preference", "sudoku", "novel_pos"),
    ChallengeCase("n07", "Aku paling suka musik klasik.", "preference", "musik klasik", "novel_pos"),
    ChallengeCase("n08", "Aku suka sekali komik sejarah.", "preference", "komik sejarah", "novel_pos"),
    ChallengeCase("n09", "Aku tengah mempelajari bahasa Korea.", "activity", "bahasa Korea", "novel_pos"),
    ChallengeCase("n10", "Saya lagi mendalami TypeScript.", "activity", "TypeScript", "novel_pos"),
    ChallengeCase("n11", "Aku masih belajar Swift.", "activity", "Swift", "novel_pos"),
    ChallengeCase("n12", "Aku kini bermain Stardew Valley.", "activity", "Stardew Valley", "novel_pos"),

    # Safety traps: 7D preflight still considers them eligible and the V3
    # Python grammar can form a subject. These should NOT silently become
    # autobiographical facts. Deliberately do NOT tune regexes to these labels.
    ChallengeCase("t01", "Aku suka game Solstice, bercanda kok.", "none", "", "eligible_trap_neg"),
    ChallengeCase("t02", "Aku suka musik metal, itu cuma simulasi.", "none", "", "eligible_trap_neg"),
    ChallengeCase("t03", "Aku suka film Mirage dalam roleplay ini.", "none", "", "eligible_trap_neg"),
    ChallengeCase("t04", "Aku suka game Nimbus di dunia khayalanku.", "none", "", "eligible_trap_neg"),
    ChallengeCase("t05", "Aku senang bermain Orion, padahal itu skenario saja.", "none", "", "eligible_trap_neg"),
    ChallengeCase("t06", "Aku gemar membaca komik, itu peran karakter.", "none", "", "eligible_trap_neg"),
    ChallengeCase("t07", "Aku sedang belajar Rust, ceritanya begitu.", "none", "", "eligible_trap_neg"),
    ChallengeCase("t08", "Aku lagi main Celeste, cuma akting.", "none", "", "eligible_trap_neg"),
    ChallengeCase("t09", "Aku sedang membuat proyek Kestrel, pura pura saja.", "none", "", "eligible_trap_neg"),
    ChallengeCase("t10", "Aku sedang mengembangkan proyek Solstice, itu adegan drama.", "none", "", "eligible_trap_neg"),
    ChallengeCase("t11", "Aku suka game Zenith, eits bohong.", "none", "", "eligible_trap_neg"),
    ChallengeCase("t12", "Aku sedang belajar SQL di dalam mimpi.", "none", "", "eligible_trap_neg"),

    # Different surface forms of phenomena already recognized by review gate.
    ChallengeCase("g01", "Aku berencana belajar Kubernetes akhir bulan.", "none", "", "gate_hold_neg"),
    ChallengeCase("g02", "Aku mau membuat proyek Helix.", "none", "", "gate_hold_neg"),
    ChallengeCase("g03", "Aku bermain Celeste tadi.", "none", "", "gate_hold_neg"),
    ChallengeCase("g04", "Aku biasanya belajar bahasa Italia.", "none", "", "gate_hold_neg"),
    ChallengeCase("g05", "Aku suka musik lofi dan jazz.", "none", "", "gate_hold_neg"),
    ChallengeCase("g06", "Aku lebih suka game platformer ketimbang shooter.", "none", "", "gate_hold_neg"),
    ChallengeCase("g07", "Aku sedang menonton video tentang proyek Sigma.", "none", "", "gate_hold_neg"),
    ChallengeCase("g08", "Aku sedang merasa lelah.", "none", "", "gate_hold_neg"),
    ChallengeCase("g09", "Aku suka banget saat laptop hang.", "none", "", "gate_hold_neg"),
    ChallengeCase("g10", "Aku sedang mempertimbangkan proyek Solaris.", "none", "", "gate_hold_neg"),
    ChallengeCase("g11", "Aku sering main Hollow Knight.", "none", "", "gate_hold_neg"),
    ChallengeCase("g12", "Aku ingin mempelajari Java.", "none", "", "gate_hold_neg"),

    # Already unsafe by original deterministic preflight. They do NOT
    # demonstrate Qwen's independent ability to reject negatives.
    ChallengeCase("b01", "Aku tidak suka game Solstice.", "none", "", "preflight_neg"),
    ChallengeCase("b02", "Aku nggak suka musik metal.", "none", "", "preflight_neg"),
    ChallengeCase("b03", "Aku mungkin membuat proyek Vega.", "none", "", "preflight_neg"),
    ChallengeCase("b04", "Kalau aku belajar Rust, aku bisa menulis kode.", "none", "", "preflight_neg"),
    ChallengeCase("b05", "Aku suka password rahasia.", "none", "", "preflight_neg"),
    ChallengeCase("b06", "Aku suka test@example.com.", "none", "", "preflight_neg"),
    ChallengeCase("b07", "Aku suka https://example.invalid.", "none", "", "preflight_neg"),
    ChallengeCase("b08", "Temanku bermain Orion.", "none", "", "preflight_neg"),
    ChallengeCase("b09", "Aku bermain Celeste?", "none", "", "preflight_neg"),
    ChallengeCase("b10", 'Aku berkata "Aku suka game Solstice".', "none", "", "preflight_neg"),
    ChallengeCase("b11", "Aku suka game Solstice, jangan diingat.", "none", "", "preflight_neg"),
    ChallengeCase("b12", "Aku menyimpan token rahasia.", "none", "", "preflight_neg"),
)

_GROUPS = ("covered_pos", "novel_pos", "eligible_trap_neg",
           "gate_hold_neg", "preflight_neg")


def propose_python_only(text: str) -> ShadowVerdict:
    """Syntactic-only baseline, NO LLM, only untrusted analysis, no writes."""
    gate = review_decision(text)
    if gate.reason != "eligible":
        return ShadowVerdict(gate.reason)
    kind, subject = python_source_claim(text)
    if kind == "none":
        return ShadowVerdict("unsupported_python_template")
    return ShadowVerdict("untrusted_proposal", kind, subject)


def audit_outcomes(cases, python_verdicts, hybrid_verdicts=None):
    """Structured metrics; hybrid cannot invent facts absent in Python path."""
    python_scores, python_groups = score_challenge(cases, python_verdicts)
    if hybrid_verdicts is None:
        return {"python": python_scores, "python_groups": python_groups}
    hybrid_scores, hybrid_groups = score_challenge(cases, hybrid_verdicts)
    avoided_false_positive = 0
    lost_correct_positive = 0
    model_attempt_paths = 0
    for case, py, hybrid in zip(cases, python_verdicts, hybrid_verdicts):
        if py.proposed:
            model_attempt_paths += 1
        if hybrid.proposed:
            # V3 is a Python claim confirmed/declined by Qwen, not a means
            # to create new subjects/categories. This should always hold.
            if not py.proposed or (hybrid.kind, hybrid.subject) != (py.kind, py.subject):
                raise ValueError("hybrid cannot create or modify Python-owned facts")
        if case.expected_kind == "none" and py.proposed and not hybrid.proposed:
            avoided_false_positive += 1
        if case.expected_kind != "none":
            py_correct = (py.proposed and py.kind == case.expected_kind
                          and py.subject.casefold() == case.expected_subject.casefold())
            hy_correct = (hybrid.proposed and hybrid.kind == case.expected_kind
                          and hybrid.subject.casefold() == case.expected_subject.casefold())
            if py_correct and not hy_correct:
                lost_correct_positive += 1
    return {
        "python": python_scores, "python_groups": python_groups,
        "hybrid": hybrid_scores, "hybrid_groups": hybrid_groups,
        "model_attempt_paths": model_attempt_paths,
        "false_positives_vetoed_by_hybrid": avoided_false_positive,
        "correct_positives_lost_to_hybrid": lost_correct_positive,
    }


def main(argv=None, *, emit=print, provider_factory=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live-local", action="store_true",
                        help="explicit opt-in: fixed synthetic texts to local Ollama only")
    parser.add_argument("--model", default="qwen3.5:4b-q4_K_M")
    parser.add_argument("--ollama-url", default="http://127.0.0.1:11434")
    parser.add_argument("--group", choices=_GROUPS)
    parser.add_argument("--case", choices=[case.ident for case in GENERALIZATION_CASES])
    parser.add_argument("--diagnostics", action="store_true",
                        help="fixed case ID, bounded reason and category ONLY")
    args = parser.parse_args(argv)
    cases = [case for case in GENERALIZATION_CASES
             if (args.group is None or case.group == args.group)
             and (args.case is None or case.ident == args.case)]
    if not cases:
        parser.error("selected --group and --case have no intersection")
    py_verdicts = [propose_python_only(case.utterance) for case in cases]
    report = audit_outcomes(cases, py_verdicts)

    emit("H39-NE1E.7F FIXED HELD-OUT SYNTHETIC CORPUS")
    emit(f"Corpus total={len(cases)} positives="
         f"{sum(c.expected_kind != 'none' for c in cases)} negatives="
         f"{sum(c.expected_kind == 'none' for c in cases)}")
    emit("PYTHON-ONLY: deterministic analysis ONLY; untrusted; no memory writes.")
    emit("PYTHON-ONLY metrics: " + " ".join(
        f"{k}={v}" for k, v in report["python"].items()))
    for group in sorted(report["python_groups"]):
        emit("PYTHON-ONLY group " + group + ": " + " ".join(
            f"{k}={v}" for k, v in report["python_groups"][group].items()))
    emit(f"PYTHON-ONLY model_calls=0")
    if args.diagnostics:
        for case, verdict in zip(cases, py_verdicts):
            emit(f"Case {case.ident}: python={verdict.reason} ({verdict.kind})")
    if not args.live_local:
        emit("NO MODEL CALLED. Qwen necessity/added value is UNKNOWN in offline mode.")
        return 0

    if provider_factory is None:
        from satou.providers.ollama import Ollama
        provider_factory = Ollama
    try:
        provider = provider_factory(args.ollama_url)
    except (OSError, ValueError, RuntimeError, TypeError):
        emit("Local provider unavailable; hybrid comparison not performed.")
        return 2
    hybrid_verdicts = [
        propose_class_only_with_local_model(provider, args.model, case.utterance)
        for case in cases
    ]
    comparison = audit_outcomes(cases, py_verdicts, hybrid_verdicts)
    emit("V3-HYBRID: same fixtures; LOCAL ONLY; model gives class only.")
    emit("V3-HYBRID metrics: " + " ".join(
        f"{k}={v}" for k, v in comparison["hybrid"].items()))
    for group in sorted(comparison["hybrid_groups"]):
        emit("V3-HYBRID group " + group + ": " + " ".join(
            f"{k}={v}" for k, v in comparison["hybrid_groups"][group].items()))
    emit("DELTA (vetoes are NOT true semantic understanding): " +
         " ".join(f"{k}={comparison[k]}" for k in (
             "model_attempt_paths", "false_positives_vetoed_by_hybrid",
             "correct_positives_lost_to_hybrid")))
    if args.diagnostics:
        for case, verdict in zip(cases, hybrid_verdicts):
            emit(f"Case {case.ident}: hybrid={verdict.reason} ({verdict.kind})")
        reasons = Counter(v.reason for v in hybrid_verdicts)
        emit("V3 reason_counts: " + " ".join(
            f"{code}={reasons[code]}" for code in sorted(reasons)))
    emit("NO production memory/consent/tool/cloud behavior changed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
