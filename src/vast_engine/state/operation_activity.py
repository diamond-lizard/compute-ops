#!/usr/bin/env python3
# Keep execution lock lifetime independent of short installation and SQL scopes.
"""One current operation per writer, with an atomic transfer of responsibility."""

from contextlib import ExitStack
from dataclasses import dataclass, field

from vast_engine.state.schema import StateError


@dataclass(slots=True)
class Activity:
    """Own the retained file context until settlement or writer unwind."""

    current: str | None = None
    _files: ExitStack = field(default_factory=ExitStack)

    def require_idle(self) -> None:
        """Forbid a new execution or installation switch across unfinished work."""
        if self.current is not None:
            message = "An operation is still running under this writer"
            raise StateError(message)

    def retain(self, op_id: str, locked: ExitStack) -> None:
        """Take the already locked successor before releasing its predecessor."""
        previous = self._files
        self._files = locked.pop_all()
        self.current = op_id
        previous.close()

    def release(self) -> None:
        """End execution, not durable authority or the global writer scope."""
        self.current = None
        self._files.close()
