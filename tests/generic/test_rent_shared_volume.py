#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_rent_shared_volume.py
"""A shared volume's delete command waits for every user, not for one instance."""

from dataclasses import replace
from typing import TYPE_CHECKING

from create_attempt_support import LOST, Lookup
from destroy_resume_support import KindPort
from rent_delivery_support import Site, plan_of, ports_of
from test_rent_delivery import go

from compute_ops.core.deletion_port import Sent
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.resources import Target as Found
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.provider_failures import FailureCause, ProviderFailure
from compute_ops.providers.base.provider_observation import CompleteNegative, ExactMatch
from compute_ops.providers.base.provider_outcomes import ProviderCallError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.deletion_port import Target
    from compute_ops.providers.base.identity import ResourceKind
    from compute_ops.providers.base.provider_observation import LookupResult
    from compute_ops.providers.base.ssh_target import SshTarget

SHARED = (
    "volume vast:0011 is kept: also listed as used by vast:999; it may still exist "
    "and be billing; to delete: compute-ops destroy-volume vast:0011, only after "
    "every instance using it is gone"
)


class Shared(KindPort):
    """List another instance as a user of every volume."""

    __slots__ = ()

    def users(
        self,
        volume: Target,
        *,
        once: bool = False,  # noqa: ARG002
    ) -> tuple[ResourceId, ...]:
        """Record the read and name instance 999."""
        self.calls.append(("users", volume.kind.value, volume.identity.native_id))
        return (ResourceId("vast", "999"),)


def _unreachable(*_: object) -> SshTarget:
    raise ProviderCallError(ProviderFailure(FailureCause.NETWORK), "unreachable")


def test_a_shared_volume_waits_for_every_user(tmp_path: Path) -> None:
    port = Shared([Presence.LIVE], [Sent(Reply.REFUSED)])
    site = Site(parent=tmp_path, port=port)
    done = go(site, plan_of(site), replace(ports_of(site), target=_unreachable))
    assert port.sends == [("instance", "4242")]
    assert SHARED in done.detail
    assert done.detail.count("destroy-volume vast:0011") == 1
    assert "only after instance vast:4242" not in done.detail


def test_a_shared_volume_of_an_unresolved_instance_waits_for_its_release(
    tmp_path: Path,
) -> None:
    port = Shared([Presence.LIVE])
    site = Site(parent=tmp_path, port=port, instances=[LOST])
    done = go(site, plan_of(site))
    label = site.instance_orders[0].attempt.label
    assert port.sends == []
    assert (
        f"{SHARED} and the rental attempt for label {label} is released with "
        "forget --rental-attempt"
    ) in done.detail
    assert done.detail.count("destroy-volume vast:0011") == 1


def test_an_instance_adopted_after_the_volume_check_asks_for_no_release(
    tmp_path: Path,
) -> None:
    port = Shared([Presence.LIVE], [Sent(Reply.REFUSED)])

    def found(kind: ResourceKind, label: str) -> LookupResult[Found]:
        """Match the instance only once the volume's users have been read."""
        if any(what == "users" for what, _, _ in port.calls):
            return ExactMatch(Found(ResourceId("vast", "4242"), kind, label))
        return CompleteNegative()

    site = Site(parent=tmp_path, port=port, instances=[LOST], lookup=Lookup([found]))
    done = go(site, plan_of(site))
    assert port.sends == [("instance", "4242")]
    assert SHARED in done.detail
    assert "forget --rental-attempt" not in done.detail
