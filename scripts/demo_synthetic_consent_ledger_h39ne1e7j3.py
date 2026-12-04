"""H39-NE1E.7J.3 — OFFLINE synthetic-only SQLite consent demo.

The database is created ONLY in a TemporaryDirectory and automatically
deleted after this run. No personal memory, existing DB, API or tools used.
Run with --case n01 --interactive to try keyboard confirmation.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.demo_local_memory_confirmation_h39ne1e7j2 import _DEMO_PROPOSALS
from satou.memory.groq_memory_shadow_h39ne1e7i import validate_synthetic_reply
from satou.memory.local_consent_prototype_h39ne1e7j2 import (
    LocalSyntheticConsentController,
)
from satou.memory.synthetic_consent_ledger_h39ne1e7j3 import (
    DB_NAME, SyntheticConsentLedger,
)


def main(argv=None, *, input_fn=input, emit=print) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=tuple(_DEMO_PROPOSALS), required=True)
    parser.add_argument("--interactive", action="store_true")
    args = parser.parse_args(argv)
    if not args.interactive:
        emit("J3_OFFLINE_SYNTHETIC_ONLY; no keyboard, database, or cloud")
        return 0

    kind, subject = _DEMO_PROPOSALS[args.case]
    verdict = validate_synthetic_reply(
        args.case, json.dumps({"kind": kind, "subject": subject}),
    )
    controller = LocalSyntheticConsentController()
    card = controller.open_review(args.case, verdict)
    emit("J3 SYNTHETIC CONSENT LEDGER | OFFLINE | NO PRODUCTION DB")
    emit("KALIMAT SINTETIS: " + card.source)
    emit("KATEGORI: " + card.kind + " | SUBJEK: " + card.subject)

    action = input_fn("Ketik SIMPAN, UBAH, atau TOLAK: ")
    if action == "UBAH":
        new_subject = input_fn("Subjek baru dari kalimat di atas: ")
        try:
            card = controller.amend(
                card.token, card.preview_digest,
                new_subject, confirmation="UBAH",
            )
        except (ValueError, PermissionError):
            emit("EDIT_REJECTED; no write")
            return 2
        emit("SUBJEK BARU: " + card.subject)
        action = input_fn("Ketik SIMPAN / TOLAK: ")
    if action == "TOLAK":
        controller.reject(card.token, card.preview_digest, confirmation="TOLAK")
        emit("REJECTED: no DB, no cloud request")
        return 0
    if action != "SIMPAN":
        emit("CANCELLED: no DB, no cloud request")
        return 2
    record = controller.save_local(
        card.token, card.preview_digest, confirmation="SIMPAN",
    )
    emit("J2 SIMPAN ke RAM berhasil; izin Groq tetap OFF.")
    confirmation = input_fn(
        "Simpan ke SQLite SEMENTARA untuk uji restart? "
        "Ketik PERSISTIR SIMULASI: "
    )
    if confirmation != "PERSISTIR SIMULASI":
        emit("PERSISTENCE_CANCELLED; no DB write")
        return 2

    with TemporaryDirectory(prefix="satou-j3-") as temp_dir:
        path = Path(temp_dir) / DB_NAME
        ledger = SyntheticConsentLedger(path, explicit_synthetic_test=True)
        current = ledger.persist_from_local_review(
            controller, record.record_id,
            confirmation=confirmation,
            expected_source_fingerprint=record.source_fingerprint,
        )
        # A fresh object/connection demonstrates local durable persistence;
        # it does not restart or invoke the full Capri application.
        reopened = SyntheticConsentLedger(path, explicit_synthetic_test=True)
        current = reopened.get(current.record_id)
        emit("REOPEN_OK: SQLite sementara; share_with_groq=" +
             str(current.share_with_groq).lower() +
             "; revision=" + str(current.revision))
        action = input_fn(
            "Izin TERPISAH: BAGIKAN KE GROQ (hanya flag SQLite; "
            "tidak mengirim apa pun), atau Enter untuk privat: "
        )
        if action == "BAGIKAN KE GROQ":
            current = reopened.grant_cloud(
                current.record_id, confirmation="BAGIKAN KE GROQ",
                expected_revision=current.revision,
                expected_preview_digest=current.preview_digest,
            )
            emit("SHARE_FLAG_ONLY=true; cloud_requests=0")
        else:
            emit("SHARE_FLAG_ONLY=false; cloud_requests=0")
        action = input_fn("Opsional CABUT IZIN / HAPUS / Enter: ")
        if action == "CABUT IZIN":
            current = reopened.revoke_cloud(
                current.record_id, confirmation="CABUT IZIN",
                expected_revision=current.revision,
                expected_preview_digest=current.preview_digest,
            )
            emit("SHARE_FLAG_ONLY=false; cloud_requests=0")
        elif action == "HAPUS":
            reopened.delete_local(
                current.record_id, confirmation="HAPUS",
                expected_revision=current.revision,
                expected_preview_digest=current.preview_digest,
            )
            emit("LOCAL_SYNTHETIC_RECORD_DELETED")
        emit("FINAL " + " ".join(
            key + "=" + str(value)
            for key, value in reopened.counts().items()
        ))
    emit("TEMP_SQLITE_REMOVED: simulasi selesai; tidak ada data produksi.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
