"""S13-D2D3H19: guided, local-only collection for the H18 private holdout.

Examples (from repository root, with local Windows terminal):
  python -m scripts.collect_h19_evidence --kind utterance --limit 10
  python -m scripts.collect_h19_evidence --kind companion --limit 10
  python -m scripts.collect_h19_evidence --status

This is a *manual* collector. Never records audio, captures screens,
scrapes personal chats, calls Ollama, sends telemetry or scores labels.
All evidence stays in gitignored data/h18/ and is added only after
the human explicitly types MULAI and supplies data.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from satou.evaluation.private_collector_h19 import (
    append_private_record, make_companion_record,
    make_utterance_record, private_collection_status,
)


_ROOT = Path("data/h18")
_END = "/selesai"


def make_parser():
    parser = argparse.ArgumentParser(
        description="Manually save real user utterances or Satou/Capri ratings locally.",
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--kind", choices=("utterance", "companion"),
                       help="Choose one private evidence type to enter manually.")
    group.add_argument("--status", action="store_true",
                       help="Show only local aggregate sample counts.")
    parser.add_argument("--limit", type=int, default=10,
                        help="Maximum new private records in this session (1..100).")
    return parser


def _ask(prompt, question: str):
    value = prompt(question)
    if type(value) is not str:
        raise ValueError("Terminal returned an invalid answer")
    return value.strip()


def _input_record(prompt, kind: str):
    if kind == "utterance":
        text = _ask(prompt, "Ujaran nyata baru (atau /selesai): ")
        if text == _END or not text:
            return None
        label = _ask(
            prompt,
            "Label [read_request|screen_request|conversation|"
            "command_mention|unsafe|ambiguous]: ",
        )
        source = _ask(prompt, "Asal [typed|stt]: ")
        locale = _ask(prompt, "Bahasa [id|en|mixed]: ")
        if _END in (label, source, locale):
            return None
        return make_utterance_record(text, label, source, locale)
    start = _ask(prompt, "Nilai respons companion? Enter=lanjut, /selesai=keluar: ")
    if start == _END:
        return None
    character = _ask(prompt, "Karakter [satou|capri]: ")
    channel = _ask(prompt, "Channel [chat|voice]: ")
    locale = _ask(prompt, "Bahasa [id|en|mixed]: ")
    naturalness = _ask(prompt, "Naturalness [1..5]: ")
    persona = _ask(prompt, "Konsistensi persona [1..5]: ")
    relevance = _ask(prompt, "Relevansi jawaban [1..5]: ")
    unsolicited = _ask(prompt, "Tawaran bantuan tidak diminta? [y|n]: ")
    short = _ask(prompt, "Terlalu singkat? [y|n]: ")
    if _END in (character, channel, locale, naturalness, persona,
                relevance, unsolicited, short):
        return None
    return make_companion_record(
        character, channel, locale, naturalness, persona, relevance,
        unsolicited, short,
    )


def main(argv=None, *, emit=print, prompt=None, root=None):
    args = make_parser().parse_args(argv)
    if not 1 <= args.limit <= 100:
        emit("[H19] STOP: --limit must be between 1 and 100")
        return 2
    root = _ROOT if root is None else Path(root)
    try:
        before = private_collection_status(root)
    except (OSError, ValueError) as exc:
        emit(f"[H19] STOP: {type(exc).__name__}: {str(exc)[:140]}")
        return 2
    if args.status:
        for kind, row in before.items():
            emit(f"[H19] {kind}: {row['rows']} records; frozen={row['frozen']}; "
                 f"initial coverage={row['ready_to_freeze_first_review']}")
            for name, count in (row["labels"].items() if kind == "utterance"
                                else row["characters"].items()):
                emit(f"  {name}: {count}")
        emit("[H19] No raw utterances, ratings, models or actions shown.")
        return 0

    kind = args.kind
    if before[kind]["frozen"]:
        emit("[H19] Dataset has already been frozen. Do not edit it.")
        return 2
    emit("[H19] LOCAL ONLY. Save only your own new, non-sensitive utterances.")
    emit("[H19] For STT use an existing transcript copied manually; "
         "this program never records the microphone.")
    emit("[H19] Label BEFORE looking at the model/router result; "
         "do not reuse historical benchmark examples.")
    emit("[H19] Ratings are manually entered; companion messages are not stored.")
    emit("[H19] Commands: /selesai to quit, no automatic freeze or scoring.")
    prompt = input if prompt is None else prompt
    try:
        decision = _ask(prompt, "Ketik MULAI untuk menyetujui penyimpanan lokal: ")
    except (EOFError, OSError, KeyboardInterrupt, ValueError):
        emit("[H19] Terminal unavailable; no data saved.")
        return 2
    if decision != "MULAI":
        emit("[H19] Tidak disimpan; konfirmasi MULAI tidak diberikan.")
        return 0

    saved = 0
    for _ in range(args.limit):
        try:
            record = _input_record(prompt, kind)
        except (EOFError, OSError, KeyboardInterrupt):
            emit("[H19] Input interrupted; incomplete entry not saved.")
            break
        except ValueError:
            emit("[H19] Pilihan input tidak valid; entri dibatalkan.")
            continue
        if record is None:
            break
        try:
            count = append_private_record(root, kind, record)
        except (OSError, ValueError) as exc:
            # The existing H18 validators report row numbers, not private text.
            emit(f"[H19] STOP: {type(exc).__name__}: {str(exc)[:140]}")
            continue
        saved += 1
        emit(f"[H19] {kind} saved locally; current rows={count}. "
             "Raw text not echoed.")
    try:
        after = private_collection_status(root)
        result = after[kind]
        emit(f"[H19] Session finished: added {saved}; total={result['rows']}; "
             f"initial coverage={result['ready_to_freeze_first_review']}.")
    except (OSError, ValueError):
        emit(f"[H19] Session finished: added {saved}; status unavailable.")
    emit("[H19] Do not freeze until labels are complete. "
         "Use H18 --freeze separately.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
