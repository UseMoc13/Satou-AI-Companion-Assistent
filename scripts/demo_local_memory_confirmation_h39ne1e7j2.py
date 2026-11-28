"""H39-NE1E.7J.2 — OFFLINE hands-on confirmation UX on TWO synthetic cases.

No Groq HTTP calls. No keys. No local memory reads/writes. No tools.
The keyboard prompt is a demonstration of a trusted local confirmation
surface, NOT production desktop IPC authentication.

Run with explicit --interactive --case n01 (or a01). Case text is fixed.
"""
from __future__ import annotations

import argparse
import json

from satou.memory.groq_memory_shadow_h39ne1e7i import (
    validate_synthetic_reply,
)
from satou.memory.local_consent_prototype_h39ne1e7j2 import (
    LocalSyntheticConsentController,
)

_DEMO_PROPOSALS = {
    "n01": ("project", "proyek Rainfall"),
    "a01": ("preference", "game Candela"),
}


def main(argv=None, *, input_fn=input, emit=print) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=tuple(_DEMO_PROPOSALS), required=True)
    parser.add_argument("--interactive", action="store_true")
    args = parser.parse_args(argv)
    if not args.interactive:
        emit("LOCAL_SYNTHETIC_DEMO_ONLY; no user input, no cloud, no writes")
        return 0

    kind, subject = _DEMO_PROPOSALS[args.case]
    candidate = validate_synthetic_reply(
        args.case, json.dumps({"kind": kind, "subject": subject}),
    )
    controller = LocalSyntheticConsentController()
    card = controller.open_review(args.case, candidate)
    emit("H39-NE1E.7J.2 | DIRECT LOCAL KEYBOARD | FIXED SYNTHETIC ONLY")
    emit("BUKAN memori nyata. Tidak disimpan ke database atau dikirim ke Groq.")
    emit("SENTENCE_SYNTHETIC: " + card.source)
    emit("PREVIEW_KIND: " + card.kind)
    emit("PREVIEW_SUBJECT_SYNTHETIC: " + card.subject)

    action = input_fn("Ketik SIMPAN, UBAH, atau TOLAK (selain itu batal): ")
    if action == "UBAH":
        subject = input_fn("Pilih subjek dari kalimat sintetis di atas: ")
        try:
            card = controller.amend(
                card.token, card.preview_digest, subject, confirmation="UBAH"
            )
        except (ValueError, PermissionError):
            emit("EDIT_REJECTED: perubahan tidak sesuai sumber; tidak disimpan")
            return 2
        emit("NEW_PREVIEW_SUBJECT_SYNTHETIC: " + card.subject)
        action = input_fn("Setuju dengan subjek baru? Ketik SIMPAN atau TOLAK: ")

    if action == "TOLAK":
        controller.reject(card.token, card.preview_digest, confirmation="TOLAK")
        emit("SIMULATED_REJECTED. memory_writes=0 cloud_requests=0")
        return 0
    if action != "SIMPAN":
        emit("CANCELLED. memory_writes=0 cloud_requests=0")
        return 2
    record = controller.save_local(
        card.token, card.preview_digest, confirmation="SIMPAN"
    )
    emit("SIMULATED_LOCAL_CONFIRMATION: hanya disimpan sementara di RAM.")
    action = input_fn(
        "Izin cloud TERPISAH (hanya flag RAM, tidak mengirim data). "
        "Ketik BAGIKAN KE GROQ atau Enter untuk tetap privat: "
    )
    if action == "BAGIKAN KE GROQ":
        record = controller.grant_cloud(
            record.record_id, confirmation="BAGIKAN KE GROQ",
            expected_source_fingerprint=record.source_fingerprint,
        )
        emit("SIMULATED_GROQ_PERMISSION=true; cloud_requests=0")
    else:
        emit("SIMULATED_GROQ_PERMISSION=false; cloud_requests=0")

    action = input_fn(
        "Opsional: ketik CABUT IZIN / HAPUS / Enter untuk selesai: "
    )
    if action == "CABUT IZIN":
        record = controller.revoke_cloud(
            record.record_id, confirmation="CABUT IZIN"
        )
        emit("SIMULATED_GROQ_PERMISSION=false")
    elif action == "HAPUS":
        controller.delete_local(record.record_id, confirmation="HAPUS")
        emit("SIMULATED_LOCAL_DELETED")
    emit("FINAL_COUNTS " + " ".join(
        f"{key}={value}" for key, value in controller.counts().items()
    ))
    emit("Semua status ini hilang saat proses Python berakhir.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
