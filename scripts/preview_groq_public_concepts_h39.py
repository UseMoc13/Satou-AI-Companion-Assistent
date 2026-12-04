"""H39-B3.28b: offline preview of source-controlled public concept routes.

No Groq/Ollama, keys, filesystem, camera, screen or user context used.
This previews only the explicit catalog and denied edge cases.
"""
from __future__ import annotations

from satou.core.groq_public_concept_h39 import (
    canonical_public_concept, build_public_concept_messages,
    is_exact_public_concept_payload,
    public_concept_count,
)


def main(*, emit=print) -> int:
    from satou.core.groq_chat_gateway_h39 import cloud_text_allowed
    public = (
        "Apa itu screenshot?",
        "Bagaimana cara kerja kamera?",
        "Apa perbedaan file dan folder?",
        "Apa fungsi kamera?",
    )
    unsafe = (
        "Apa itu screenshot di layar saya?",
        "Jelaskan screenshot ini.",
        "Tolong ambil screenshot sekarang.",
        "Apa itu screenshot? password=example",
    )
    matches = 0
    emit("[H39-B3.28b] OFFLINE public concept preview; no network or permissions.")
    for i, text in enumerate(public, 1):
        canonical = canonical_public_concept(text)
        valid = canonical is not None and all(
            is_exact_public_concept_payload(
                build_public_concept_messages(char, text)
            )
            for char in ("satou", "capri")
        )
        if valid:
            matches += 1
        emit("[H39-B3.28b] public=" + str(i) + " canonical_ok="
             + str(valid).lower() + " legacy_cloud_allowed="
             + str(cloud_text_allowed(text)).lower())
    rejected = 0
    for i, text in enumerate(unsafe, 1):
        blocked = canonical_public_concept(text) is None
        if blocked:
            rejected += 1
        emit("[H39-B3.28b] edge=" + str(i)
             + " rejected=" + str(blocked).lower())
    emit("[H39-B3.28b] approved=" + str(matches)
         + "/" + str(public_concept_count())
         + "; rejected_edges=" + str(rejected) + "/" + str(len(unsafe))
         + "; no cloud policy grant or tool action.")
    return 0 if matches == public_concept_count() and rejected == len(unsafe) else 1


if __name__ == "__main__":
    raise SystemExit(main())
