#!/usr/bin/env python3
# Keep execution lock lifetime independent of short installation and SQL scopes.
"""One current operation per writer, with an atomic transfer of responsibility."""

from contextlib import ExitStack
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from compute_ops.core.state.operation_ids import RecoveryApproval


@dataclass(slots=True)
class Activity:
    """Own the retained file context until settlement or writer unwind."""

    current: str | None = None
    approval: RecoveryApproval | None = None
    _files: ExitStack = field(default_factory=ExitStack)
    _stages: set[tuple[str, tuple[int, int]]] = field(default_factory=set)

    def require_idle(self) -> None:
        """Forbid a new execution or installation switch across unfinished work."""
        if self.current is not None:
            message = "An operation is still running under this writer"
            raise StateError(message)

    def require_current(self, op_id: str) -> None:
        """Require ownership of the precise operation before renewing or spending."""
        if self.current != op_id:
            message = "Operation requires its own execution lock"
            raise StateError(message)

    def reserve_stage(self, token: str, inode: tuple[int, int]) -> None:
        """Remember a staging directory created under this continuous ownership."""
        self._stages.add((token, inode))

    def require_stage(self, token: str, inode: tuple[int, int]) -> None:
        """Refuse a leftover stage that this writer did not reserve."""
        if (token, inode) not in self._stages:
            message = "Staging directory not reserved by this writer; inspect it"
            raise StateError(message)

    def retain(self, op_id: str, locked: ExitStack) -> None:
        """Take the already locked successor before releasing its predecessor."""
        self.approval = None
        previous = self._files
        self._files = locked.pop_all()
        self.current = op_id
        previous.close()

    def release(self) -> None:
        """End execution, not durable authority or the global writer scope."""
        self.approval = None
        self.current = None
        self._files.close()
