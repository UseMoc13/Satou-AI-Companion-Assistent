"""H38-A: local-only preview / management of follow-up knowledge inbox.

No background worker and NO actual desktop/voice notification exists yet.
No microphone, web requests, external accounts, or LLM calls. The user's
existing Knowledge Store remains untouched except additive SQLite tables.

Examples:
  python -m scripts.proactive_followup_h38a --status
  python -m scripts.proactive_followup_h38a --watch-claim 1
  python -m scripts.proactive_followup_h38a --refresh
  python -m scripts.proactive_followup_h38a --preview --mode requested
  python -m scripts.proactive_followup_h38a --snooze 1
  python -m scripts.proactive_followup_h38a --dismiss 1
"""
from __future__ import annotations

import argparse
from pathlib import Path

from satou.memory.knowledge import KnowledgeStore
from satou.research.proactive_followup import (
    MODES, ProactiveKnowledgeInbox, nudge_text,
)


def parser():
    p = argparse.ArgumentParser(description="Inspect local H38-A knowledge notices only.")
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--status", action="store_true", help="Show aggregate status only")
    group.add_argument("--watch-claim", type=int, metavar="ID",
                       help="Explicitly request ONE local claim follow-up")
    group.add_argument("--refresh", action="store_true",
                       help="Review completed existing local evidence records (no new LLM)")
    group.add_argument("--preview", action="store_true",
                       help="Show one eligible nudge WITHOUT delivering or consuming it")
    group.add_argument("--dismiss", type=int, metavar="ID",
                       help="Dismiss one local notice")
    group.add_argument("--snooze", type=int, metavar="ID",
                       help="Delay one local notice for an hour")
    p.add_argument("--data-dir", type=Path, default=Path("data"),
                   help="Existing Satou knowledge data directory")
    p.add_argument("--mode", choices=MODES, default="off",
                   help="Opt-in preview policy; default off")
    p.add_argument("--character", choices=("satou", "capri"), default="capri")
    return p


def main(argv=None, *, emit=print, now=None):
    args = parser().parse_args(argv)
    try:
        # Local metadata only. KnowledgeStore does not search the network.
        knowledge = KnowledgeStore(args.data_dir)
        inbox = ProactiveKnowledgeInbox(args.data_dir, knowledge)
        if args.watch_claim is not None:
            ident, created = inbox.watch(args.watch_claim, requested=True, now=now)
            emit(f"[H38-A] Explicit local follow-up: ID={ident}; "
                 f"{'created' if created else 'already queued'}.")
            emit("[H38-A] NO research/web access or notification was triggered.")
        elif args.refresh:
            result = inbox.refresh_local_reviews(now=now)
            emit(f"[H38-A] Local evidence reviewed: {result['checked']}; "
                 f"newly ready={result['newly_ready']}; NO model or network.")
        elif args.preview:
            offer = inbox.peek(
                mode=args.mode, now=now, idle_seconds=120, local_hour=14,
                voice_idle=True, user_busy=False,
            )
            if offer is None:
                emit("[H38-A] No eligible preview for this opt-in mode.")
            else:
                emit(f"[H38-A] PREVIEW ONLY: id={offer.id}, kind={offer.kind}, "
                     f"claim_id={offer.claim_id}, evidence={offer.evidence}")
                emit("[H38-A] Draft nudge: " + nudge_text(
                    offer, character=args.character))
                emit("[H38-A] NOT delivered. The live GUI and voice are not connected.")
        elif args.snooze is not None:
            saved = inbox.snooze(args.snooze, now=now)
            emit("[H38-A] Snoozed locally." if saved else "[H38-A] Nothing to snooze.")
        elif args.dismiss is not None:
            saved = inbox.dismiss(args.dismiss)
            emit("[H38-A] Dismissed locally." if saved else "[H38-A] Nothing to dismiss.")
        else:
            for state, count in inbox.stats().items():
                emit(f"[H38-A] {state}: {count}")
            emit("[H38-A] Aggregate only; no claim text or private transcript displayed.")
    except (OSError, ValueError, TypeError) as exc:
        # Never include an input claim, URL, or local path in exception output.
        emit(f"[H38-A] STOP: {type(exc).__name__}. No action executed.")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
