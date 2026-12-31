#!/usr/bin/env python3
# Imported before each create: pick a name which nothing else carries.
"""Local records first, then the provider's current list; nothing is recorded."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final
from uuid import uuid4

from compute_ops.core.labels import tool_label
from compute_ops.core.reports.inventory_kinds import read_kind
from compute_ops.core.reports.inventory_results import Coverage
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.names import CheckedName, recorded_name
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.provider_outcomes import ProviderCallError

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops.core.listed_volumes import VolumeListing
    from compute_ops.core.reports.inventory_types import InstanceListing
    from compute_ops.core.state.operation_ids import IdGenerator
    from compute_ops.providers.base.provider_failures import FailureCause

TRIES: Final = 3
PAUSE_S: Final = 5.0


class NameRefusedError(StateError):
    """No free name could be established; nothing was recorded or sent for it."""


@dataclass(frozen=True, slots=True)
class NameSource:
    """Where the provider lists names, how to wait and where new IDs come from."""

    instances: InstanceListing
    volumes: VolumeListing | None  # keeps every name of a volume, not one label
    sleep: Callable[[float], None]
    generate: IdGenerator = uuid4


def _listed(source: NameSource, provider: str, kind: ResourceKind) -> set[str | None]:
    """Read every name of this kind afresh; anything less than all of them refuses."""
    cause: FailureCause | None
    if kind is ResourceKind.VOLUME and source.volumes is not None:
        try:
            return {name for row in source.volumes() for name in row.names}
        except ProviderCallError as error:
            cause = error.failure.cause
    else:
        listing = source.instances if kind is ResourceKind.INSTANCE else None
        found = read_kind(provider, listing)
        if found.coverage is Coverage.COMPLETE:
            return {row.label for row in found.rows}
        cause = None if found.fault is None else found.fault.cause
    why = "" if cause is None else f" (cause {cause.value})"
    message = (
        f"The {kind.value} listing could not be read completely{why}, so it is not "
        f"known whether a new name is free. No {kind.value} is created; run the "
        "rental again"
    )
    raise NameRefusedError(message)


def _recorded(root: Path, provider: str, label: str) -> bool:
    with installation(root) as tree, snapshot(tree) as db:
        return recorded_name(db, provider, label)


def choose_name(
    root: Path, source: NameSource, provider: str, kind: ResourceKind, prefix: str
) -> CheckedName:
    """Return a new name found neither in local records nor at the provider.

    A name already in use is given up: after a pause another is checked against
    a fresh listing. After the last try nothing is left to create.
    """
    for tried in range(TRIES):
        if tried:
            source.sleep(PAUSE_S)
        attempt_id = source.generate().hex
        label = tool_label(prefix, attempt_id)
        if _recorded(root, provider, label):
            continue
        if label not in _listed(source, provider, kind):
            return CheckedName(attempt_id, label)
    message = (
        f"{TRIES} new {kind.value} names were all in use already. No {kind.value} "
        "is created; run the rental again"
    )
    raise NameRefusedError(message)
