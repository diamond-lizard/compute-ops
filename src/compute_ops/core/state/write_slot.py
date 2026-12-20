#!/usr/bin/env python3
# Serialize every writable handle owned by a single state-area writer.
"""SQLite checkpointing can continue beyond COMMIT, including during close."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from types import TracebackType


@dataclass(slots=True)
class WriteSlot:
    """One reservation per thread-bound writer, not per tree or transaction."""

    _busy: bool = False

    def require_idle(self) -> None:
        """Reject writes and switches while a prior writable handle is live."""
        if self._busy:
            message = "A writable SQLite handle is already open for this state area"
            raise StateError(message)

    def __enter__(self) -> None:
        """Reserve this area before file creation or SQLite configuration."""
        self.require_idle()
        self._busy = True

    def __exit__(
        self,
        _kind: type[BaseException] | None,
        _error: BaseException | None,
        _trace: TracebackType | None,
    ) -> None:
        """Release after the connection, its cursors and checkpoint have closed."""
        self._busy = False
