"""Bounded readiness barrier for an already requested app launch.

Only approved process/window metadata. No new dispatch, UI text, or cloud.
A stable, enabled, non-hung top-level window is a readiness proxy, not proof
that application content has loaded.
"""
from __future__ import annotations

import time
from satou.tools.ciae_browser_delivery_h41 import _allowed

WAIT_SECONDS=12.0
POLL_SECONDS=0.25
STABLE_SECONDS=0.75


def wait_ready(path,*,authorize,native=None,clock=time.monotonic,sleep=time.sleep):
    if not _allowed(authorize):
        return "cancelled"
    if native is None:
        from satou.tools.ciae_registered_window import Win32
        native=Win32
    try:
        api=native(path)
        deadline=clock()+WAIT_SECONDS
        last=None
        since=None
        for attempt in range(49):
            if not _allowed(authorize):
                return "cancelled"
            rows=api.windows()
            if not _allowed(authorize):
                return "cancelled"
            if rows is None:
                return "incomplete"
            if len(rows)>1:
                return "ambiguous"
            now=clock()
            row=rows[0] if rows else None
            ready=row is not None and api.ready(row) is True
            if not _allowed(authorize):
                return "cancelled"
            if now>=deadline:
                break
            if ready:
                if row!=last:
                    last,since=row,now
                elif now-since>=STABLE_SECONDS:
                    return "ready"
            else:
                last=since=None
            remaining=deadline-clock()
            if remaining<=0 or attempt==48:
                break
            sleep(min(POLL_SECONDS,remaining))
        return "timeout"
    except (OSError,ValueError,TypeError,AttributeError,RuntimeError):
        return "incomplete"
