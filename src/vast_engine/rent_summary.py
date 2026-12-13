"""What the operator is shown before a rental actually happens.

Everything that will be committed to appears here: the machine, what it costs by
the hour, how dearly its host sells moving data on and off the machine, and
what renting it means for the workflow's cache. Shown even when
confirmation was given in advance, so an unattended run still leaves a record of
exactly what was agreed to.
"""

from vast_engine.costs import bandwidth_rate
from vast_engine.offers import Offer
from vast_engine.volume_plan import VolumePlan, describe_plan


def summarise_rental(offer: Offer, plan: VolumePlan) -> str:
    """Return the whole summary shown before renting one named offer."""
    lines = [
        f"About to rent offer {offer.offer_id}:",
        f"  {describe_hardware(offer)}",
        f"  {describe_machine(offer)}",
        f"  {describe_price(offer)}",
        f"  {describe_bandwidth(offer)}",
        f"  {describe_plan(plan)}",
    ]
    return "\n".join(lines)


def describe_price(offer: Offer) -> str:
    """Return the line describing what the machine costs, and for how long."""
    return (
        f"${offer.price_per_hour:.3f}/hour, with no ceiling enforced and no "
        f"automatic shutdown; it runs until you destroy it."
    )


def describe_bandwidth(offer: Offer) -> str:
    """Return the line saying what moving data on or off this machine costs."""
    return (
        f"bandwidth at {bandwidth_rate(offer.inet_down_cost)} down and "
        f"{bandwidth_rate(offer.inet_up_cost)} up"
    )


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
