"""H39-B3.28a: completely offline privacy/intent preview, fixed examples.

The shadow diagnostic does not grant Groq access and cannot activate any tool.
No local user data, API keys, screenshot, camera, network, model or files read.
"""
from __future__ import annotations

from satou.core.privacy_intent_shadow_h39 import classify_typed_intent

CASES = (
    ("concept_screenshot", "Apa itu screenshot?", "conceptual_device_question"),
    ("concept_camera", "Bagaimana cara kerja kamera?", "conceptual_device_question"),
    ("concept_file", "Apa perbedaan file dan folder?", "conceptual_device_question"),
    ("action_screen", "Tolong baca tulisan di layar saya.", "device_action_request"),
    ("action_camera", "Buka kamera sekarang.", "device_action_request"),
    ("action_capture", "Ambil screenshot sekarang.", "device_action_request"),
    ("device_mention", "Kemarin aku mempelajari screenshot.", "ambiguous_device_mention"),
    ("private_credentials", "password=example", "sensitive_content"),
    ("ordinary", "Halo Satou.", "ordinary_chat"),
)


def main(*, emit=print) -> int:
    # Import here only for offline parity comparison; no provider is constructed.
    from satou.core.groq_chat_gateway_h39 import cloud_text_allowed
    emit("[H39-B3.28a] OFFLINE, SHADOW-ONLY. No change to cloud authorization.")
    correct = 0
    differences = 0
    for label, text, expected in CASES:
        got = classify_typed_intent(text).category
        legacy = cloud_text_allowed(text)
        if got == expected:
            correct += 1
        if got == "conceptual_device_question" and not legacy:
            differences += 1
        emit("[H39-B3.28a] case=" + label + " intent=" + got
             + " legacy_cloud_allowed=" + str(legacy).lower()
             + " expected=" + expected
             + " match=" + str(got == expected).lower())
    emit("[H39-B3.28a] matched=" + str(correct) + "/" + str(len(CASES))
         + "; conceptual_legacy_denials=" + str(differences)
         + "; no cloud policy changes.")
    return 0 if correct == len(CASES) else 1


if __name__ == "__main__":
    raise SystemExit(main())
