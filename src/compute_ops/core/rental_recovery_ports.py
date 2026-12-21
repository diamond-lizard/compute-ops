#!/usr/bin/env python3
# Resolve the stored provider's exact adapter now and read its released labels.
"""Authority fails closed before any lookup; a released label is only reported."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.rental_recovery_report import Late
from compute_ops.core.state.bindings import account_id
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.operation_state import released_keys
from compute_ops.core.state.release_evidence import released_label
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.provider_observation import CompleteNegative, ExactMatch
from compute_ops.providers.base.provider_outcomes import ProviderCallError

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops.core.create_attempt_types import AttemptLookup
    from compute_ops.core.destroy_resume_results import Resolved
    from compute_ops.core.state.pin_files import Reader
    from compute_ops.core.state.resources import Target
    from compute_ops.providers.base.provider_observation import LookupResult


@dataclass(frozen=True, slots=True)
class Adapter:
    """The exact stored provider's port and label lookup, resolved for this run."""

    resolved: Resolved
    lookup: AttemptLookup


@dataclass(frozen=True, slots=True)
class Ports:
    """Injected boundaries: provider resolution, the pin file reader and waiting."""

    resolve: Callable[[str], Adapter | None]
    reader: Reader
    sleep: Callable[[float], None]


def trusted(root: Path, ports: Ports, provider: str) -> Adapter | None:
    """Resolve the provider now; None unless its proof is the stored account's."""
    found = ports.resolve(provider)
    if found is None:
        return None
    proof = found.resolved.proof
    with installation(root) as tree, snapshot(tree) as db:
        bound = account_id(db, provider) == proof.account_id
    return found if bound and proof.provider == provider else None


def _observe(
    adapter: Adapter | None, kind: ResourceKind, label: str
) -> LookupResult[Target] | None:
    """Read one exact label; None when no trusted adapter or the read failed."""
    if adapter is None:
        return None
    try:
        return adapter.lookup.observe(kind, label)
    except ProviderCallError:
        return None


def late_arrivals(
    root: Path, adapters: dict[str, Adapter | None], ports: Ports
) -> tuple[tuple[Late, ...], int]:
    """Look up every released label once, exactly; report what exists now.

    Nothing is changed, deleted or adopted. Every label is read, so older
    releases are never starved; the count is of labels that could not be read
    conclusively (no trusted provider, a failed read or an unclear answer).
    """
    with installation(root) as tree, snapshot(tree) as db:
        keys = released_keys(db)
    late: list[Late] = []
    unchecked = 0
    for provider, name, label in keys:
        if provider not in adapters:
            adapters[provider] = trusted(root, ports, provider)
        kind = ResourceKind(name)
        seen = _observe(adapters[provider], kind, label)
        if isinstance(seen, CompleteNegative):
            continue
        found = seen.value if isinstance(seen, ExactMatch) else None
        if found is None or (found.identity.provider, found.kind) != (provider, kind):
            unchecked += 1
            continue
        with installation(root) as tree, snapshot(tree) as db:
            release = released_label(db, provider, kind, label)
        if release is None or found.label != label:
            unchecked += 1
        else:
            late.append(Late(kind, label, found.identity, release))
    return tuple(late), unchecked
