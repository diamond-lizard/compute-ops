#!/usr/bin/env python3
# Build real disposable installations holding the volume states selection reads.
"""Every helper writes through public state operations; none uses raw SQL."""

from contextlib import contextmanager
from dataclasses import replace
from typing import TYPE_CHECKING

from attempt_support import POLICY
from fake_access import access_in
from rental_fixtures import running
from rental_selection_market_support import USE, Market, selection_ports
from rental_selection_terms_support import ASK, FakeVolumes, refusal
from resource_fixtures import adopted, live
from state_fixtures import decided

from compute_ops.core.rental_selection import select_rental
from compute_ops.core.rental_selection_capacity import Confirmed
from compute_ops.core.state.delete_intent import Consent
from compute_ops.core.state.deletion_types import DeleteBudget
from compute_ops.core.state.deletions import Deletion
from compute_ops.core.state.locks import writer
from compute_ops.core.state.operation_handoff import debit
from compute_ops.core.state.operations import begin
from compute_ops.core.state.rental import Attachment, MountLevel
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from state_fixtures import Bound

    from compute_ops.core.rental_selection_types import Refusal, RentalSelection
    from compute_ops.core.state.resources import Resource
    from compute_ops.core.state_access import StateAccess

CREATED = ResourceId("vast", "0011")


def installed(parent: Path) -> tuple[StateAccess, Bound]:
    """Publish a real installation and return access to it with its binding."""
    access, bound, _ = access_in(parent)
    return access, bound


def other_install(parent: Path) -> StateAccess:
    """Publish a second, unrelated installation."""
    return installed(parent / "other")[0]


def blocked(
    parent: Path,
    market: Market,
    request: RentalSelection = ASK,
    *,
    supports: bool = True,
) -> Refusal:
    """Select against a fresh installation and return the refusal reason."""
    access, _ = installed(parent)
    ports = selection_ports(market, FakeVolumes(), supports=supports)
    return refusal(lambda: select_rental(access, ports, request))


def warnings_of(access: StateAccess, fake: FakeVolumes) -> tuple[str, ...]:
    """Select an existing volume and return the ownership warnings shown."""
    prepared = select_rental(access, selection_ports(Market(), fake), USE)
    assert prepared.volume is not None
    return prepared.volume.warnings


def same_id_instance(bound: Bound) -> None:
    """Record an instance sharing the existing volume's native ID."""
    adopted(bound, "9", ResourceKind.INSTANCE)


def tool_volume(bound: Bound, native_id: str = "9") -> Resource:
    """Record a volume this tool's labels can claim, with no open rental."""
    return adopted(bound, native_id, ResourceKind.VOLUME)


def uncertain_delete(bound: Bound, item: Resource) -> None:
    """Charge one delete try whose effect is never resolved."""
    target = live(item)
    consent = Consent(target, DeleteBudget(1, 30), confirmed=True)
    with writer(bound.root) as owner:
        intent = begin(owner, decided(owner, bound.account, 10), consent)
        assert isinstance(intent, Deletion)
        debit(owner, decided(owner, bound.account, 11), intent, target)


@contextmanager
def fresh_run(bound: Bound) -> Iterator[tuple[Confirmed, str]]:
    """Hold a real rental whose fresh volume is confirmed, before the instance."""
    policy = replace(POLICY, attachment=Attachment("/data", MountLevel.EXACT, 120))
    with running(bound, policy) as run:
        run.confirm(CREATED.native_id)
        yield Confirmed(CREATED, run.attempt.op_id), run.attempt.label
