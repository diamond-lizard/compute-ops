#!/usr/bin/env python3
# Imported by the automatic blacklist tests: a rental which starts as scripted.
"""A watched wire records how many machines were listed as each request arrived."""

import sqlite3
from contextlib import closing
from typing import TYPE_CHECKING, Final
from urllib.parse import urlsplit

from restore_preflight_support import active_database
from vast_rental_adapter_support import Rig
from vast_rental_wire_support import NEW, Wire, answer

from compute_ops.maintenance import read_blacklist

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops.core.state.blacklist_types import BlacklistEntry
    from compute_ops.providers.vast.http_types import HttpRequest, HttpResponse

ONE: Final = f"/api/v0/instances/{NEW}/"


def entries(root: Path) -> tuple[BlacklistEntry, ...]:
    """Return everything now on the blacklist."""
    return read_blacklist(root).entries


def stored(root: Path) -> int:
    """Count the rows directly: no installation guard is taken, so none nests."""
    with closing(sqlite3.connect(active_database(root), autocommit=True)) as raw:
        return len(raw.execute("SELECT machine_id FROM blacklist").fetchall())


class Reporting(Wire):
    """A new instance whose reads carry ``changed``; a delete removes it."""

    watched: Path | None = None  # the state root whose blacklist is counted

    def __init__(
        self, changed: dict[str, object], *, named: bool = True, kept: bool = False
    ) -> None:
        """With ``named`` false there is no endpoint; ``kept`` outlives its delete."""
        super().__init__()
        self.changed, self.named, self.kept = changed, named, kept
        self.listed: list[int] = []

    def send(self, request: HttpRequest) -> HttpResponse:
        """Script the instance's reads and delete; all else as a rental."""
        if self.watched is not None:
            self.listed.append(stored(self.watched))
        route = (request.method, urlsplit(request.url).path)
        if route == ("DELETE", ONE):
            self.requests.append(request)
            self.record = self.record if self.kept else None
            return answer({"success": True})
        if route != ("GET", ONE) or self.record is None:
            return super().send(request)
        self.requests.append(request)
        record = {
            k: v
            for k, v in self.record.items()
            if self.named or not k.startswith("ssh_")
        }
        return answer({"instances": record | self.changed})


def reporting(
    parent: Path,
    changed: dict[str, object] | None = None,
    *,
    named: bool = True,
    kept: bool = False,
) -> tuple[Rig, Reporting]:
    """Return a rig over such a wire."""
    wire = Reporting(changed or {}, named=named, kept=kept)
    return Rig(parent, wire=wire), wire


def once_created(wire: Wire, action: Callable[[], object]) -> Callable[[], None]:
    """Return a hook which runs ``action`` once, after the create was sent."""
    done: list[object] = []

    def hook() -> None:
        if wire.sent("PUT") and not done:
            done.append(None)
            action()

    return hook
