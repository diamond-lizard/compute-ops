#!/usr/bin/env python3
# Script whole provider listings and build report callers over a disposable root.
"""A listing answers instances then volumes; nothing here touches the network."""

import json
import stat
from hashlib import sha256
from itertools import count
from typing import TYPE_CHECKING

from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok
from pin_fixtures import bootstrap_pending, usable
from pin_support import fingerprints
from rental_fixtures import running
from state_fixtures import ScriptedOwner

from compute_ops.core.state.completion import complete_rental
from compute_ops.core.state_access import StateAccess
from compute_ops.core.usable_known_hosts import PinLookup

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site
    from state_fixtures import Bound

    from compute_ops.core.state.resources import Resource
    from compute_ops.providers.vast.vast_client import VastClient

NOW = 1_787_007_200.0
INSTANCE_ANSWER = (
    '{"instances": {"id": 9, "ssh_host": "proxy", "ssh_port": 100, '
    '"start_date": 1787000000.0}}'
)
Records = list[dict[str, object]]
OURS = "compute_ops_0123456789abcdef0123456789abcdef"
THEIRS = "someone_elses_tool_zzz"


def client_for(instances: Records, volumes: Records | None = None) -> VastClient:
    """Return a client answering with one whole account state."""
    page = json.dumps({"instances": instances, "next_token": None})
    listing = json.dumps({"volumes": volumes or []})
    return scripted_client(ScriptedTransport([ok(page), ok(listing)]))


def listed(native: int, label: str = OURS, machine: int = 20) -> dict[str, object]:
    """Return one instance row as the provider lists it."""
    return {"id": native, "label": label, "machine_id": machine}


def pins_of(place: Site) -> PinLookup:
    """Return the connection-data lookup for a site, reading real fingerprints."""
    return PinLookup(place.bound.root, place.bound.account, fingerprints)


def completed(place: Site, native: str = "9") -> Resource:
    """Record a rental that finished: instance confirmed, pinned and completed."""
    with running(place.bound) as run:
        found = run.confirm(native)
        usable(run, bootstrap_pending(run, found), "SHA256:first")
        run.now += 1
        with run.step() as db:
            complete_rental(db, place.bound.account, run.attempt.attempt_id, run.now)
    return found


def access_of(bound: Bound) -> StateAccess:
    """Return caller access to a published root, verified as its own account."""
    return StateAccess(bound.root, ScriptedOwner((bound.account,)), count(1).__next__)


def _coordination(path: Path) -> bool:
    """Return whether SQLite alone may create or refresh this file for a reader."""
    if path.name.endswith("-shm"):
        return True
    return path.name.endswith("-wal") and path.stat().st_size == 0


def tree_state(root: Path) -> dict[str, str]:
    """Name every entry below a root with its permission bits and content digest.

    SQLite may recreate its shared-memory index, or an empty log, for any
    reader; those coordination files are the only things left out.
    """
    entries: dict[str, str] = {}
    for path in sorted(root.rglob("*")):
        if _coordination(path):
            continue
        mode = f"{stat.S_IMODE(path.lstat().st_mode):04o}"
        digest = sha256(path.read_bytes()).hexdigest() if path.is_file() else "-"
        entries[str(path.relative_to(root))] = f"{mode} {digest}"
    return entries
