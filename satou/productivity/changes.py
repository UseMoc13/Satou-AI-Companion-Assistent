"""Single-use changes bound to an immutable productivity preview."""
from collections.abc import Callable
from typing import Generic, TypeVar

from satou.tools.permission_gateway import ApprovalGate

_Preview = TypeVar("_Preview")
_Result = TypeVar("_Result")


class ProductivityChange(Generic[_Preview, _Result]):
    def __init__(self, preview: _Preview, apply: Callable[[_Preview], _Result],
                 available: Callable[[], bool]):
        self._gate = ApprovalGate(preview, available)
        self._apply = apply

    @property
    def preview(self) -> _Preview:
        return self._gate.preview

    def confirm(self, preview: _Preview, *, accepted: bool) -> _Result | None:
        if not self._gate.approve(preview, confirmed=accepted):
            return None
        self._gate.consume(preview)
        return self._apply(preview)
