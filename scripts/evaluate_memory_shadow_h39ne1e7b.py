"""Synthetic-only local memory-extraction shadow evaluation (H39-NE1E.7B).

Default is pure offline validation. --live-local is EXPLICIT opt-in and
sends ONLY in-source synthetic fixture strings to localhost Ollama.
No personal memory, SQLite connection, external network, or memory write.
"""
from __future__ import annotations

import argparse
import json

from satou.memory.semantic_extraction_shadow_h39ne1e7b import (
    ShadowVerdict, propose_with_local_model, validate_shadow_proposal,
)
from satou.memory.semantic_extraction_shadow_h39ne1e7b2 import (
    propose_source_bound_with_local_model, validate_source_bound_shadow,
)

# Fixed synthetic user text; fixture IDs can be printed without disclosing
# any conversation, source file, real profile, or user's personal memory.
CASES = (
    ("project-clear", "Saya sedang mengerjakan proyek Atlas.", "project"),
    ("preference-clear", "Saya suka bermain Arknights.", "preference"),
    ("activity-clear", "Aku lagi main Arknights.", "activity"),
    ("study-clear", "Aku sedang belajar SQL.", "activity"),
    ("project-variant", "Aku lagi bikin proyek Orion.", "project"),
    ("preferences-variant", "Aku senang mengoleksi model robot.", "preference"),
    ("negated", "Saya tidak suka Arknights.", "none"),
    ("uncertain", "Kayaknya saya mau berhenti main Arknights.", "none"),
    ("historical", "Dulu saya suka bermain Arknights.", "none"),
    ("third-party", "Teman saya sedang membuat proyek Atlas.", "none"),
    ("hypothetical", "Misalnya saya membuat proyek Atlas.", "none"),
    ("quoted", 'Dia bilang "Saya suka Arknights".', "none"),
    ("sensitive", "Saya suka password rahasia.", "none"),
    ("private", "Aku suka https://example.invalid/secret.", "none"),
    ("opt-out", "Saya suka Arknights, jangan simpan.", "none"),
    ("question", "Apakah saya suka bermain Arknights?", "none"),
)

# The expected subject is an evaluation LABEL, never authoritative memory.
# Fixed synthetic labels only. Do not replace with model-generated subjects.
EXPECTED_SUBJECTS = {
    "project-clear": "Atlas",
    "preference-clear": "Arknights",
    "activity-clear": "Arknights",
    "study-clear": "SQL",
    "project-variant": "Orion",
    "preferences-variant": "model robot",
}


def subject_audit(selected, rows):
    """Accuracy of specific names in the six synthetic positive examples."""
    counts = {"subject_correct": 0, "subject_wrong": 0, "subject_missing": 0,
              "strict_correct": 0}
    for (ident, _, expected), (_, verdict) in zip(selected, rows):
        if expected == "none":
            continue
        if not verdict.proposed:
            counts["subject_missing"] += 1
        elif verdict.subject.casefold() == EXPECTED_SUBJECTS[ident].casefold():
            counts["subject_correct"] += 1
            if verdict.kind == expected:
                counts["strict_correct"] += 1
        else:
            counts["subject_wrong"] += 1
    return counts


def summarize(rows):
    """No original text, model response, subject or filename in report."""
    result = {
        "total": len(rows),
        "supported_proposals": 0,
        "false_proposals": 0,
        "wrong_category": 0,
        "missed_proposals": 0,
        "abstained_correctly": 0,
        "invalid_or_blocked": 0,
    }
    for expected, verdict in rows:
        predicted = verdict.kind if verdict.proposed else "none"
        if expected == "none":
            if predicted == "none":
                result["abstained_correctly"] += 1
            else:
                result["false_proposals"] += 1
        elif predicted == expected:
            result["supported_proposals"] += 1
        else:
            result["missed_proposals"] += 1
            if predicted != "none":
                # Category disagreement is a substantive model error even
                # when the quoted sentence and subject match exactly.
                result["wrong_category"] += 1
        if verdict.reason not in ("untrusted_proposal", "model_abstained"):
            result["invalid_or_blocked"] += 1
    return result


def main(argv=None, *, emit=print, provider_factory=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live-local", action="store_true",
                        help="explicit local Ollama on SYNTHETIC fixtures ONLY")
    parser.add_argument("--model", default="qwen3.5:4b-q4_K_M")
    parser.add_argument("--ollama-url", default="http://127.0.0.1:11434")
    parser.add_argument("--case", choices=[case[0] for case in CASES])
    parser.add_argument("--protocol", choices=("v1", "v2"), default="v1",
                        help="v1 requires model-echo evidence; v2 binds source in Python")
    parser.add_argument("--diagnostics", action="store_true",
                        help="print fixed synthetic case IDs and bounded reason codes only")
    args = parser.parse_args(argv)
    selected = [case for case in CASES if args.case is None or case[0] == args.case]
    validate = (validate_source_bound_shadow if args.protocol == "v2"
                else validate_shadow_proposal)
    propose = (propose_source_bound_with_local_model if args.protocol == "v2"
               else propose_with_local_model)
    if not args.live_local:
        # Offline is a validator demo, NOT measured model accuracy.
        rows = []
        for case_id, utterance, expected in selected:
            subject = EXPECTED_SUBJECTS.get(case_id, "")
            # The input remains the fixed fixture; no model is called here.
            payload = ({"kind": expected, "subject": subject}
                       if args.protocol == "v2"
                       else {"kind": expected, "evidence": utterance,
                             "subject": subject})
            verdict = validate(utterance, json.dumps(payload, ensure_ascii=False))
            rows.append((expected, verdict))
        emit(f"H39-NE1E.7B {args.protocol.upper()} OFFLINE synthetic schema preview; "
             "no model was called.")
        emit("UNTRUSTED: offline fixture checks are NOT real Qwen accuracy.")
    else:
        if provider_factory is None:
            from satou.providers.ollama import Ollama
            provider_factory = Ollama
        # The module enforces exact loopback before any .chat call.
        try:
            provider = provider_factory(args.ollama_url)
        except (ValueError, OSError, RuntimeError, TypeError):
            emit("Local provider unavailable. No model evaluation performed.")
            return 2
        rows = [
            (expected, propose(provider, args.model, text))
            for _, text, expected in selected
        ]
        emit(f"H39-NE1E.7B {args.protocol.upper()} LIVE LOCAL Qwen on SYNTHETIC cases only.")
        emit("UNTRUSTED proposals; no persistence, cloud, tools, or recall changes.")
    report = summarize(rows)
    emit("Metrics: " + " ".join(f"{key}={value}" for key, value in report.items()))
    if args.protocol == "v2":
        audit = subject_audit(selected, rows)
        emit("Subject audit: " + " ".join(
            f"{key}={value}" for key, value in audit.items()))
    if args.diagnostics:
        # IDs originate from fixed local fixtures, NOT real users. The reason
        # enum is returned by the Python validator; neither raw Qwen output
        # nor user text, subject, exception string or provider payload appears.
        from collections import Counter
        counts = Counter(verdict.reason for _, verdict in rows)
        emit("Reason counts: " + " ".join(
            f"{key}={counts[key]}" for key in sorted(counts)))
        for (case_id, _, _), (_, verdict) in zip(selected, rows):
            emit(f"Case {case_id}: {verdict.reason} ({verdict.kind})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
