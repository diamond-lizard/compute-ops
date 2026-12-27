#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_cleanup_late_identity.py
"""An ID which only cleanup learns must still be named when cleanup fails."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from create_attempt_support import LOST, Lookup, exact
from local_failure_ports import Arming
from local_failure_support import delivered
from rent_delivery_support import Site, plan_of, ports_of
from unsaved_create_support import Clock

from compute_ops.core.destroy_resume_results import Resolved
from compute_ops.core.rent_delivery_types import Status
from compute_ops.providers.base.provider_observation import CompleteNegative

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.rent_delivery_types import Delivery
    from compute_ops.core.state.resources import Target
    from compute_ops.providers.base.identity import ResourceKind
    from compute_ops.providers.base.provider_observation import LookupResult
    from compute_ops.providers.base.verified_account import VerifiedAccount


def found_late(folder: Path, *, unsaved: bool) -> tuple[Site, Arming, Delivery]:
    """Lose the create reply, then find the instance only once cleanup looks."""
    clock = Clock()
    cleaning: list[VerifiedAccount] = []
    port = Arming(clock)

    def seen(kind: ResourceKind, label: str) -> LookupResult[Target]:
        if not cleaning:
            return CompleteNegative()
        if unsaved:
            clock.failures.append(OSError("disk full"))
        return exact("4242")(kind, label)  # type: ignore[operator]

    site = Site(parent=folder, port=port, instances=[LOST], lookup=Lookup([seen]))
    site.access = replace(site.access, clock=clock)

    def session(proof: VerifiedAccount) -> Resolved:
        cleaning.append(proof)
        return Resolved(port, proof)

    done = delivered(site, plan_of(site), replace(ports_of(site), session=session))
    return site, port, done


@pytest.mark.parametrize(
    ("unsaved", "sends", "fate"),
    [
        (False, [("instance", "4242")], "Deletion of instance vast:4242 (label {})"),
        (True, [], "Instance vast:4242 (label {}) was not destroyed"),
    ],
)
def test_an_instance_found_during_cleanup_is_named_by_its_id(
    tmp_path: Path, *, unsaved: bool, sends: list[tuple[str, str]], fate: str
) -> None:
    site, port, done = found_late(tmp_path, unsaved=unsaved)
    assert (done.status, port.sends) == (Status.UNRESOLVED_INSTANCE, sends)
    assert fate.format(site.instance_orders[0].attempt.label) in done.detail
    assert "the instance with label" not in done.detail.lower()
