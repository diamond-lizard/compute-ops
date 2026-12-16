"""What an instance has cost so far, from its price and how long it has run.

Deliberately pure, and given the elapsed time rather than reading a clock, so
that the same arithmetic can be shown before destroying something, in ordinary
status reporting, and in a test, without any of them differing.

The elapsed time comes from vast.ai's own report of when an instance started,
not from local bookkeeping, because vast.ai's account state is what is actually
being charged for.

What comes out is an estimate of the instance's own cost. Storage for a
persistent volume is charged separately and is not counted here, and the
rates a host publishes for moving data in either direction are quoted beside
that estimate only when both of them are known at once: naming one rate but
not its counterpart would tell half of what moving data costs.
"""

from decimal import Decimal

type Price = Decimal | float

SECONDS_PER_HOUR = 3600.0

GIGABYTES_PER_TERABYTE = 1024


def elapsed_hours(started_at: float, now: float) -> float:
    """Return how long something has been running, in hours.

    A start time in the future --- clocks do disagree --- counts as no time at
    all, rather than as a negative cost.
    """
    return max(0.0, (now - started_at) / SECONDS_PER_HOUR)


def exact(price_per_hour: Price) -> Decimal:
    """Return a price as an exact decimal; a float is read as its shortest text."""
    if isinstance(price_per_hour, Decimal):
        return price_per_hour
    return Decimal(str(price_per_hour))


def accrued_cost(price_per_hour: Price, hours: float) -> Decimal:
    """Return the approximate cost of running for a given number of hours.

    The accepted price is exact, so it is multiplied exactly; only the elapsed
    time, which is measured, is approximate.
    """
    return exact(price_per_hour) * Decimal(max(0.0, hours))


def bandwidth_rate(cost_per_gb: float | None) -> str:
    """Return a published per-gigabyte rate shown per terabyte."""
    return (
        "n/p"
        if cost_per_gb is None
        else f"${cost_per_gb * GIGABYTES_PER_TERABYTE:.2f}/TB"
    )


def describe_cost(
    price_per_hour: Price,
    hours: float,
    *,
    inet_down_cost: float | None = None,
    inet_up_cost: float | None = None,
) -> str:
    """Return one line saying how long something has run and what that cost."""
    if inet_down_cost is None or inet_up_cost is None:
        parenthetical = "(instance only; volume storage is charged separately)"
    else:
        parenthetical = (
            "(instance only; volume storage and bandwidth charged "
            f"separately --- bandwidth at {bandwidth_rate(inet_down_cost)} "
            f"down and {bandwidth_rate(inet_up_cost)} up)"
        )
    return (
        f"running for {hours:.1f}h at ${price_per_hour:.3f}/hour, "
        f"about ${accrued_cost(price_per_hour, hours):.2f} so far "
        f"{parenthetical}"
    )
