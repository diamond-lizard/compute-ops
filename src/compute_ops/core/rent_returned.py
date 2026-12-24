#!/usr/bin/env python3
# Imported by rent preparation and admission: what a listing shows may stop a rental.
"""One complete listing of the bound account is compared with what state records."""

from typing import TYPE_CHECKING, NamedTuple

from compute_ops.core.instance_names import qualified
from compute_ops.core.listed_stops import listed_stops
from compute_ops.core.reports.inventory_kinds import read_kind
from compute_ops.core.reports.inventory_results import Coverage
from compute_ops.core.state.bindings import verify_account
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.returned_instances import has_released
from compute_ops.core.state.unrecorded_instances import was_restored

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
            "this state does not account for could be billing unnoticed. Nothing is "
            "rented; run the rental again"
        )
        return Checked((text,))
    listed = {row.ref: row for row in found.rows}
    with installation(access.root) as tree, snapshot(tree) as db:
        verify_account(db, proof)
        found_here = listed_stops(db, proof.provider, listed, access.tool)
        hidden = has_released(db, proof.provider) or was_restored(db)
    stops = tuple(item.text for item in found_here)
    back = {item.ref for item in found_here if item.returned}
    unlabelled = [
        qualified(ref)
        for ref, row in listed.items()
        if not row.label and ref not in back
    ]
    if not (hidden and unlabelled):
        return Checked(stops)
    note = (
        f"Listed without a label: {', '.join(unlabelled)}. One of them could be "
        "billing for a released rental attempt, or for a rental which a restored "
        "backup does not hold; check them in the provider's console"
    )
    return Checked(stops, (note,))
