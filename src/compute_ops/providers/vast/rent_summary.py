"""What the operator is shown before a rental actually happens.

Everything that will be committed to appears here: the machine, what it costs by
the hour, how dearly its host sells moving data on and off the machine, and
the planned volume attachment. Shown even when
confirmation was given in advance, so an unattended run still leaves a record of
exactly what was agreed to.
"""

from typing import TYPE_CHECKING

from compute_ops.core.volume_plan import VolumePlan, creates_volume, describe_plan
from compute_ops.providers.vast.rent_accepted import describe_accepted, describe_live

if TYPE_CHECKING:
    from compute_ops.providers.vast.offers import Offer
    from compute_ops.providers.vast.rent_terms import RentalTerms


def summarise_rental(offer: Offer, plan: VolumePlan, terms: RentalTerms) -> str:
    """Return the whole summary shown before renting one named offer."""
    accepted = describe_accepted(terms, creates=creates_volume(plan.intent))
    lines = [
        f"About to rent offer {offer.offer_id}:",
        f"  {describe_hardware(offer)}",
        f"  {describe_machine(offer)}",
        *accepted,
        f"  {describe_live(offer)}",
        f"  {describe_plan(plan)}",
    ]
    return "\n".join(lines)


def describe_hardware(offer: Offer) -> str:
    """Return the line describing what the machine actually is."""
    return (
        f"{offer.gpu_count} x {offer.gpu_name}, {offer.gpu_ram_gb:.0f}GB per GPU, "
        f"{offer.disk_space_gb:.0f}GB disk"
    )


def describe_machine(offer: Offer) -> str:
    """Return the line describing where the machine is and how it is regarded."""
    standing = "verified" if offer.verified else "unverified"
    return (
        f"machine {offer.machine_id} in {offer.location}, {standing}, "
        f"reliability {offer.reliability:.3f}"
    )
