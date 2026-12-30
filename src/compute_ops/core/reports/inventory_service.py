#!/usr/bin/env python3
# Collect every provider's inventory around one consistent local observation.
"""No SQL or lock is held during provider calls; a local change refuses the result."""

from typing import TYPE_CHECKING

from compute_ops.core.reports.inventory_account import checked
from compute_ops.core.reports.inventory_kinds import read_kind, unproven_unused
from compute_ops.core.reports.inventory_releases import released
from compute_ops.core.reports.inventory_results import (
    AccountInventory,
    Coverage,
    Fault,
    KindResult,
    ProviderInventory,
    Reason,
    Unavailable,
)
from compute_ops.core.state.operation_probe import probe
from compute_ops.core.state.snapshot_bracket import bracket

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from compute_ops.core.reports.inventory_results import Scope
    from compute_ops.core.reports.inventory_types import InventorySource
    from compute_ops.core.state.operation_probe import LockProbe
    from compute_ops.core.state.release_evidence import ReleasedLabel
    from compute_ops.core.state.snapshots import ReportEvidence


def refused(name: str, fault: Fault, *, bound: bool) -> ProviderInventory:
    """Report a provider whose listings were never requested."""
    return ProviderInventory(
        name,
        None,
        bound,
        fault,
        KindResult(Coverage.FAILED, fault=fault),
        KindResult(Coverage.FAILED, fault=fault),
    )


def provider_inventory(recorded_account: str | None, scope: Scope) -> ProviderInventory:
    """Verify identity first, then list each kind independently."""
    bound = recorded_account is not None
    if isinstance(scope, Unavailable):
        fault = Fault(Reason.UNAVAILABLE, scope.failure.cause)
        return refused(scope.name, fault, bound=bound)
    return listed(recorded_account, scope)


def listed(recorded_account: str | None, source: InventorySource) -> ProviderInventory:
    """List instances and volumes only for a verified, matching account."""
    bound = recorded_account is not None
    account = checked(recorded_account, source)
    if isinstance(account, Fault):
        return refused(source.name, account, bound=bound)
    instances = read_kind(source.name, source.list_instances)
    volumes = read_kind(source.name, source.list_volumes)
    if not account.sees_every_instance:
        volumes = unproven_unused(volumes)
    return ProviderInventory(source.name, account, bound, None, instances, volumes)


def _providers(
    evidence: ReportEvidence, scopes: Sequence[Scope]
) -> tuple[ProviderInventory, ...]:
    """Use one index for all recorded account bindings in this frame."""
    bindings = dict(evidence.bindings)
    return tuple(
        provider_inventory(bindings.get(scope.name), scope) for scope in scopes
    )


def collect_inventory(
    root: Path,
    scopes: Sequence[Scope],
    *,
    slots: tuple[int, ...] = (),
    probe_lock: LockProbe = probe,
) -> AccountInventory:
    """Bracket all providers; a local change raises instead of returning stale rows."""
    names = [scope.name for scope in scopes]
    if len(set(names)) != len(names):
        message = "Expected one inventory scope per provider"
        raise ValueError(message)

    def listed_with_releases(
        before: ReportEvidence,
    ) -> tuple[tuple[ProviderInventory, ...], tuple[ReleasedLabel, ...]]:
        found = _providers(before, scopes)
        return found, released(root, before, found)

    evidence, (found, releases) = bracket(
        root, listed_with_releases, slots=slots, probe_lock=probe_lock
    )
    return AccountInventory(evidence, found, releases)
