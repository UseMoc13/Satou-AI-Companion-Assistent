"""Offline H39-B3.27e Groq persona A/B/C plan inspection.

Never reads Groq keys, user files, memory, transcript or network. This is a
structural check only, not a human-rated quality benchmark.
"""
from __future__ import annotations

import argparse
from satou.core.groq_personality_ab_h39 import (
    VARIANTS, compose_cloud_messages, history_message_cap,
)

# Only fixed, synthetic public samples; never profile-backed conversation.
_SYNTHETIC_HISTORY = [
    {"role": "user", "content": "Halo"},
    {"role": "assistant", "content": "Hai, senang bertemu."},
    {"role": "user", "content": "Aku baru selesai tugas kuliah."},
    {"role": "assistant", "content": "Tugas selesai, semoga bisa santai."},
    {"role": "user", "content": "Aku sedang bosan."},
    {"role": "assistant", "content": "Bosan kadang bikin hari terasa panjang."},
]
_NEXT = "Temani aku ngobrol sebentar."


def main(argv=None, *, emit=print) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--character", choices=("both", "satou", "capri"),
                        default="both")
    args = parser.parse_args(argv)
    chars = ("satou", "capri") if args.character == "both" else (args.character,)
    emit("[H39-B3.27e] OFFLINE A/B/C preview: no Groq/Ollama/keys/memory/tools.")
    for character in chars:
        for variant in VARIANTS:
            messages = compose_cloud_messages(
                variant, character, _NEXT, _SYNTHETIC_HISTORY,
            )
            roles = ",".join(msg["role"] for msg in messages)
            emit("[H39-B3.27e] char=" + character
                 + " variant=" + variant
                 + " history_pairs=" + str((len(messages)-2)//2)
                 + " max_history_messages=" + str(history_message_cap(variant))
                 + " system_chars=" + str(len(messages[0]["content"]))
                 + " roles=" + roles)
    emit("[H39-B3.27e] Offline structure only. Human-reviewed live QA is needed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
