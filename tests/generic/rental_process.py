#!/usr/bin/env python3
# Run a real fresh-volume rental in a child that pauses at a named boundary.
"""The parent kills the paused child; nothing is patched, only injected."""

from itertools import count
from typing import TYPE_CHECKING, Final

from create_attempt_support import Lookup
from readiness_fakes import INSTANCE, VOLUME
from rent_lifecycle_support import Fresh, Voices, rent_at
from state_fixtures import Bound, ScriptedOwner

from compute_ops.core.state.snapshots import local_evidence
from compute_ops.core.state_access import StateAccess
from compute_ops.providers.base.provider_observation import CompleteNegative

if TYPE_CHECKING:
    from collections.abc import Callable
    from multiprocessing.connection import Connection
    from pathlib import Path

    from destroy_resume_support import KindPort

    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.provider_inventory import VolumeInfo
    from compute_ops.providers.base.provider_observation import LookupResult
    from compute_ops.providers.base.verified_account import VerifiedAccount

HOLD_SECONDS: Final = 60


class Reopened(Fresh):
    """A site over a root that already exists; nothing new is published."""

    def __post_init__(self) -> None:
        """Keep the caller's root instead of publishing another installation."""


def reopen[S: Reopened](  # noqa: PLR0913
    kind: type[S],
    root: Path,
    account: VerifiedAccount,
    lookup: Lookup,
    port: KindPort | None = None,
    *,
    at: int = 2000,
) -> S:
    """Open a used root as a later process would, its clock starting at ``at``."""
    site = kind(parent=root.parent, port=port, lookup=lookup)
    owner = ScriptedOwner((account,))
    site.access = StateAccess(root, owner, count(at).__next__)
    site.bound = Bound(root, account, local_evidence(root).observed)
    return site


class Pausing(Reopened):
    """A reopened site that holds until killed at one named boundary."""

    pipe: Connection
    stop: str

    def arm(self, stop: str, pipe: Connection) -> None:
        """Hold the send of a create, or the first volume read after confirming."""
        self.stop, self.pipe = stop, pipe
        if stop == "volume-sent":
            self.volumes = [self.hold(VOLUME)]
        elif stop == "instance-sent":
            self.instances = [self.hold(INSTANCE)]

    def pause(self) -> None:
        """Announce the pause, then wait to be killed."""
        self.pipe.send_bytes(b"paused")
        self.pipe.poll(HOLD_SECONDS)

    def hold(self, reply: ResourceId) -> Callable[[], ResourceId]:
        """Return a send that pauses before answering."""

        def answer() -> ResourceId:
            self.pause()
            return reply

        return answer

    def get_volume(self, ref: ResourceId) -> LookupResult[VolumeInfo]:
        """Pause at the first read of the confirmed volume, before any dispatch."""
        if self.stop == "volume-confirmed" and self.volume_orders:
            self.pause()
        return super().get_volume(ref)


def rent_until(
    root: Path, account: VerifiedAccount, stop: str, pipe: Connection
) -> None:
    """Rent with a fresh volume through the coordinator, pausing at the boundary."""
    site = reopen(Pausing, root, account, Lookup([CompleteNegative()]), at=1000)
    site.arm(stop, pipe)
    rent_at(site, Voices(root))
