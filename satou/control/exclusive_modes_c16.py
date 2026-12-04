"""C16-PC-G1 pure exclusive-control authority; no devices, subprocesses or network.

State transitions are requests, NOT proof that an external engine has stopped.
The runtime adapter must stop/release the old engine and acknowledge it before
starting a new one. No mode is auto-enabled at import or application startup.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class ControlMode(str, Enum):
    OFF = "off"
    PC = "pc"
    GESTURE = "gesture"


class NextStep(str, Enum):
    NO_CHANGE = "no_change"
    STOP_OLD = "stop_old"
    START_NEW = "start_new"
    OFF = "off"


@dataclass(frozen=True)
class ControlLease:
    mode: ControlMode
    generation: int


class ExclusiveControl:
    """Fail-closed gate: a pending switch revokes old grants immediately.

    Only the external runtime may call acknowledge_stopped after confirming
    the old engine released input (including pressed mouse/keyboard keys).
    """

    def __init__(self) -> None:
        self._mode = ControlMode.OFF
        self._pending: ControlMode | None = None
        self._generation = 0

    @property
    def mode(self) -> ControlMode:
        return self._mode

    @property
    def pending(self) -> ControlMode | None:
        return self._pending

    def request(self, target: ControlMode) -> NextStep:
        if not isinstance(target, ControlMode):
            raise TypeError("Trusted ControlMode required")
        if self._pending is not None:
            # Emergency stop overrides a queued start, but NEVER assumes the
            # old driver actually stopped.
            if target is not ControlMode.OFF:
                raise RuntimeError("Transition in progress")
            self._generation += 1
            self._pending = ControlMode.OFF if self._mode is not ControlMode.OFF else None
            return NextStep.STOP_OLD if self._pending else NextStep.OFF
        if target is self._mode:
            return NextStep.NO_CHANGE
        self._generation += 1  # Immediately invalidate all outstanding leases.
        if self._mode is ControlMode.OFF:
            self._pending = target
            return NextStep.START_NEW
        self._pending = target
        return NextStep.STOP_OLD

    def acknowledge_stopped(self, old: ControlMode) -> NextStep:
        if (not isinstance(old, ControlMode) or old is ControlMode.OFF
                or self._pending is None or self._mode is not old):
            raise RuntimeError("No matching stop acknowledgement expected")
        self._mode = ControlMode.OFF
        if self._pending is ControlMode.OFF:
            self._pending = None
            return NextStep.OFF
        return NextStep.START_NEW

    def acknowledge_started(self, started: ControlMode) -> ControlLease:
        if (not isinstance(started, ControlMode) or started is ControlMode.OFF
                or self._mode is not ControlMode.OFF or self._pending is not started):
            raise RuntimeError("Start not authorized or old engine not stopped")
        self._mode = started
        self._pending = None
        return ControlLease(started, self._generation)

    def fail_closed(self) -> NextStep:
        """Revoke leases; caller still must stop an active external driver."""
        self._generation += 1
        if self._mode is not ControlMode.OFF:
            self._pending = ControlMode.OFF
            return NextStep.STOP_OLD
        self._pending = None
        return NextStep.OFF

    def lease(self, mode: ControlMode) -> ControlLease:
        if (not isinstance(mode, ControlMode) or mode is ControlMode.OFF
                or self._pending is not None or self._mode is not mode):
            raise PermissionError("Control mode not active")
        return ControlLease(mode, self._generation)

    def allows(self, lease: ControlLease) -> bool:
        return (isinstance(lease, ControlLease)
                and self._pending is None
                and self._mode is not ControlMode.OFF
                and lease.mode is self._mode
                and type(lease.generation) is int
                and lease.generation == self._generation)

    def status(self) -> dict[str, str]:
        """Constant-only status: no desktop names, snapshots or user text."""
        return {"mode": self._mode.value,
                "pending": self._pending.value if self._pending is not None else "none"}
