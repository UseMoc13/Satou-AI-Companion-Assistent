"""H39-B3.28d: offline preview of fixed Qwen evidence grounding.

Synthetic public examples only. No model, memory, file, screenshot, camera,
credential, HTTP or permission access.
"""
from __future__ import annotations

from satou.core.qwen_device_grounding_h39 import (
    fixed_device_grounding_hint, review_qwen_device_claims,
    safe_device_grounding_status,
)


def main(*, emit=print) -> int:
    scenarios = (
        ("personal_screen", "Apa itu screenshot di layar saya?", True),
        ("personal_camera", "Bagaimana kamera saya?", True),
        ("general_concept", "Apa itu screenshot?", False),
        ("smalltalk", "Halo Satou.", False),
    )
    correct = 0
    emit("[H39-B3.28d] OFFLINE Qwen grounding preview: no LLM/network/tools.")
    for label, text, expected in scenarios:
        matched = bool(fixed_device_grounding_hint(text)) == expected
        correct += int(matched)
        emit("[H39-B3.28d] fixture=" + label
             + "; hint_selected_correctly=" + str(matched).lower())
    prompt = "Apa itu screenshot di layar saya?"
    fake_bad = (
        "Aku tidak bisa lihat layar HP kamu. "
        "Kemungkinan besar karena fitur keamanan aktif."
    )
    review = safe_device_grounding_status(
        review_qwen_device_claims(prompt, fake_bad)
    )
    detected = (
        "assumed_mobile_device" in review
        and "speculative_security_diagnosis" in review
    )
    emit("[H39-B3.28d] review_labels=" + review)
    emit("[H39-B3.28d] fixture_matches=" + str(correct)
         + "/" + str(len(scenarios))
         + "; observed_claims_detected=" + str(detected).lower()
         + "; no remote data or routing changes.")
    return 0 if correct == len(scenarios) and detected else 1


if __name__ == "__main__":
    raise SystemExit(main())
