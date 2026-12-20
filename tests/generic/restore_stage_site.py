#!/usr/bin/env python3
# Hold a writer and short guards on a disposable destination for staging tests.
"""A real writer; guards are taken only by the code under test or on request."""

from contextlib import contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING

from publication_support import storage
from restore_stage_fixtures import outgoing

from compute_ops.core.state.installation_guard import installation_guard
from compute_ops.core.state.locks import writer

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state.publication_context import Destination, Storage
    from compute_ops.core.state.publication_io import Publication
    from compute_ops.core.state.transactions import Stamp


@dataclass(frozen=True, slots=True)
class Site:
    """A held writer and checked storage for a destination root; no guard is held."""

    owner: WriterLock
    storage: Storage
    root: Path


@contextmanager
def destination(tmp_path: Path) -> Iterator[Site]:
    """Hold the writer of a destination root, new or installed."""
    root = tmp_path / "dest"
    with writer(root, create=True) as owner:
        yield Site(owner, storage(tmp_path), root)


@contextmanager
def guarded(site: Site) -> Iterator[Publication]:
    """Take a short exclusive guard, as a caller outside staging would."""
    with installation_guard(site.root, exclusive=site.owner, prepare=True) as guard:
        yield site.storage.checked(guard)


def installed(site: Site, expected: Stamp) -> Destination:
    """Describe the installed destination as a restore coordinator would."""
    with guarded(site) as job:
        return outgoing(job, expected)
