#!/usr/bin/env python3
# Supply free names and begin real rentals for disposable tests, with make pytest.
"""The listings are complete and empty; no test waits for the pause between names."""

from contextlib import contextmanager
from typing import TYPE_CHECKING, Final
from uuid import uuid4

from compute_ops.core.labels import tool_label
from compute_ops.core.name_choice import NameSource
from compute_ops.core.rental_start import begin_locked_rental
from compute_ops.core.reports.inventory_types import InventoryBatch
from compute_ops.core.state.locks import writer
from compute_ops.core.state.names import CheckedName

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

    from compute_ops.core.listed_volumes import ListedVolume
    from compute_ops.core.rental_run import RentalRun
    from compute_ops.core.state.rental import Rental
    from compute_ops.core.state.terms import Quote
    from compute_ops.core.state_access import StateAccess
    from compute_ops.providers.base.provider_inventory import InstanceInfo
    from compute_ops.providers.base.verified_account import VerifiedAccount


def _instances() -> InventoryBatch[InstanceInfo]:
    return InventoryBatch((), complete=True)


def _volumes() -> tuple[ListedVolume, ...]:
    return ()


def _unslept(_seconds: float) -> None:
    """Pass the pause between two names without waiting."""


FREE_NAMES: Final = NameSource(_instances, _volumes, _unslept)


def checked(prefix: str = "compute_ops") -> CheckedName:
    """Return a new attempt ID and name, as if nothing had carried them."""
    attempt_id = uuid4().hex
    return CheckedName(attempt_id, tool_label(prefix, attempt_id))


@contextmanager
def begin_rental[T](
    access: StateAccess,
    proof: VerifiedAccount,
    policy: Rental,
    first: Quote,
    check: Callable[[], T],
) -> Iterator[tuple[RentalRun, T]]:
    """Begin the rental and hold W and O until the block ends, however it ends."""
    with writer(access.root) as owner:
        held = begin_locked_rental(
            owner, access, proof, policy, first, check=check, names=FREE_NAMES
        )
        with held as run:
            yield run
