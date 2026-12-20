#!/usr/bin/env python3
# Resolve and pin where a verified backup will be published, without writing it.
"""Borrow the writer and installation; own only the destination descriptor."""

import os
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from compute_ops.core.state.backup_destination_default import default_parent
from compute_ops.core.state.backup_destination_live import observe_live
from compute_ops.core.state.backup_destination_outside import require_outside
from compute_ops.core.state.backup_destination_route import parent_route
from compute_ops.core.state.backup_parent import (
    Parent,
    require_absent,
    require_component,
)
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from pathlib import Path

    from compute_ops.core.state.filesystem import Filesystem
    from compute_ops.core.state.installation_access import Installation
    from compute_ops.core.state.locks import WriterLock


@dataclass(frozen=True, slots=True)
class Destination:
    """A pinned parent and an absent final name; valid only inside its context."""

    parent: Parent
    final: str
    default: bool


def _token() -> str:
    return os.urandom(8).hex()


def _now() -> datetime:
    return datetime.now(UTC)


@contextmanager
def backup_destination(  # noqa: PLR0913
    owner: WriterLock,
    tree: Installation,
    filesystem: Filesystem,
    to: Path | None = None,
    *,
    name: str | None = None,
    clock: Callable[[], datetime] = _now,
    token: Callable[[], str] = _token,
) -> Iterator[Destination]:
    """Pin `to`'s parent, or the private default, and close it on exit.

    `name` picks the final component, only under the default parent; it is
    validated before that parent can be created.
    """
    if name is not None and to is not None:
        message = "A chosen backup name applies only to the default destination"
        raise StateError(message)
    live = observe_live(owner, tree)
    with ExitStack() as stack:
        if to is None:
            stamp = f"backup-{clock():%Y%m%dT%H%M%SZ}-{token()}"
            final = stamp if name is None else name
            require_component(final)
            parent = default_parent(stack, owner, filesystem)
        else:
            parent, final = parent_route(stack, to)
            require_outside(parent.fd, live)
        require_component(final)
        try:
            filesystem.mount(parent.fd)
        except OSError as error:
            message = f"Cannot establish the mount of {parent.path}"
            raise StateError(message) from error
        require_absent(parent.fd, final)
        yield Destination(parent, final, to is None)
