#!/usr/bin/env python3
# Decide which providers must be covered and what their listings can prove.
"""Presence is by ID; absence needs a bound, verified and complete listing."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Self

from compute_ops.core.recovery.assess_types import Code, Finding
from compute_ops.core.reports.absence_issues import surveyed
from compute_ops.core.reports.inventory_results import Coverage
from compute_ops.core.reports.resource_keys import key_of, kinds
from compute_ops.core.state.deletion_types import Presence
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from collections.abc import Iterator

    from compute_ops.core.recovery.assess_types import Installed
    from compute_ops.core.reports.inventory_results import (
        AccountInventory,
        ProviderInventory,
    )
    from compute_ops.core.reports.resource_keys import Key
    from compute_ops.providers.base.provider_inventory import InstanceInfo, VolumeInfo


@dataclass(frozen=True, slots=True)
class Observed:
    """One index of the live rows and of the listings that support absence."""

    rows: dict[Key, InstanceInfo | VolumeInfo]
    complete: set[tuple[str, ResourceKind]]

    @classmethod
    def of(cls, inventory: AccountInventory) -> Self:
        """Index every listed row, whether or not its listing was complete."""
        rows = {
            key_of(row.ref, kind): row
            for provider in inventory.providers
            for kind, result in kinds(provider)
            for row in result.rows
        }
        return cls(rows, surveyed(inventory))

    def presence(self, key: Key) -> Presence:
        """Treat a target that no listing can rule out as unknown."""
        if key in self.rows:
            return Presence.LIVE
        covered = (key[0], key[1]) in self.complete
        return Presence.ABSENT if covered else Presence.UNKNOWN


def _evidenced(snapshot: Installed) -> dict[str, set[ResourceKind]]:
    """Name each provider that any local record mentions, with the kinds it did."""
    evidence = snapshot.inventory.evidence
    found: dict[str, set[ResourceKind]] = {name: set() for name, _ in evidence.bindings}
    for item in evidence.inventory.resources:
        found.setdefault(item.target.identity.provider, set()).add(item.target.kind)
    for resolved in evidence.inventory.facts.resolutions:
        found.setdefault(resolved.provider, set()).add(resolved.kind)
    for outcome in evidence.archived:
        found.setdefault(outcome.provider, set())
    for volume in snapshot.retired_volumes:
        found.setdefault(volume.provider, set()).add(ResourceKind.VOLUME)
    for work in (item.work for item in evidence.operations):
        used = found.setdefault(work.outcome.provider, set())
        used.update(attempt.quote.kind for attempt in work.attempts)
        used.update(intent.kind for intent in work.deletions)
    return found


def _listing(provider: ProviderInventory, used: set[ResourceKind]) -> Iterator[Finding]:
    name = provider.name
    if provider.fault is not None or provider.account is None:
        reason = None if provider.fault is None else provider.fault.reason.value
        yield Finding(code=Code.PROVIDER_FAULT, provider=name, detail=reason)
        return
    for kind, result in kinds(provider):
        state = result.coverage
        # A kind the provider cannot list matters only if it was ever used.
        unused = state is Coverage.UNSUPPORTED and kind not in used
        if state is not Coverage.COMPLETE and not unused:
            code = Code.INCOMPLETE_INVENTORY
            yield Finding(code=code, provider=name, kind=kind, detail=state.value)


def coverage_findings(snapshot: Installed) -> Iterator[Finding]:
    """Block on any required provider that was not configured and fully listed."""
    used = _evidenced(snapshot)
    listed = {provider.name: provider for provider in snapshot.inventory.providers}
    for name in sorted(snapshot.configured | used.keys()):
        if name not in snapshot.configured:
            yield Finding(code=Code.UNCONFIGURED_PROVIDER, provider=name)
        elif name not in listed:
            yield Finding(code=Code.UNLISTED_PROVIDER, provider=name)
        else:
            yield from _listing(listed[name], used.get(name, set()))
