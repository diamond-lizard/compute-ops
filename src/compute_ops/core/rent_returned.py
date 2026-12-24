#!/usr/bin/env python3
# Imported by rent preparation and admission: returned instances stop every rental.
"""One complete listing of the bound account is compared with what state let go of."""

from typing import TYPE_CHECKING, NamedTuple

from compute_ops.core.instance_names import qualified
from compute_ops.core.reports.inventory_kinds import read_kind
from compute_ops.core.reports.inventory_results import Coverage
from compute_ops.core.returned_text import describe_returned
from compute_ops.core.state.bindings import verify_account
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.returned_instances import has_released, returned_instances

if TYPE_CHECKING:
    from compute_ops.core.reports.inventory_types import InstanceListing
    from compute_ops.core.state_access import StateAccess
    from compute_ops.providers.base.verified_account import VerifiedAccount


class Checked(NamedTuple):
    """Why this rental must stop, and what to show before consent otherwise."""

    stops: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()


def check_returned(
    access: StateAccess,
    listing: InstanceListing,
    proof: VerifiedAccount,
) -> Checked:
    """Read the listing once; send nothing and change no record.

    ``proof`` is the freshly verified account of the listing's own connection.
    A listing which failed or is incomplete stops the rental.
    """
    found = read_kind(proof.provider, listing)
    if found.coverage is not Coverage.COMPLETE:
        fault = found.fault
        cause = None if fault is None else fault.cause
        why = "" if cause is None else f" (cause {cause.value})"
        text = (
            f"The instance listing could not be read completely{why}, so an instance "
            "this state let go of could be billing unnoticed. Nothing is rented; "
            "run the rental again"
        )
        return Checked((text,))
    listed = {row.ref: row for row in found.rows}
    with installation(access.root) as tree, snapshot(tree) as db:
        verify_account(db, proof)
        pairs = ((ref, row.label) for ref, row in listed.items())
        returned = returned_instances(db, proof.provider, pairs)
        released = has_released(db, proof.provider)
    stops = tuple(
        describe_returned(item, listed[item.instance].compute_rate, access.tool)
        for item in returned
    )
    unlabelled = [qualified(ref) for ref, row in listed.items() if not row.label]
    if not (released and unlabelled):
        return Checked(stops)
    note = (
        f"Listed without a label: {', '.join(unlabelled)}. One of them could be the "
        "instance of a released rental attempt and be billing; check them in the "
        "provider's console"
    )
    return Checked(stops, (note,))
