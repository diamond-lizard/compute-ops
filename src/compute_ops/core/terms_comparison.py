#!/usr/bin/env python3
# Compare what a new instance reports with its accepted terms, and word the result.
"""Exact decimals only; nothing here reads a provider or changes anything."""

from dataclasses import dataclass, field
from decimal import MAX_EMAX, MIN_EMIN, Context, Decimal, localcontext
from typing import TYPE_CHECKING, Final

from compute_ops.core.deletion_port import Target
from compute_ops.core.destroy_resume_results import destroy_command
from compute_ops.core.reported_terms import ReportedTerms
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from compute_ops.providers.base.identity import ResourceId

# A price within 0.001% of the accepted one differs by rounding only.
LOWER: Final = Decimal("0.99999")
UPPER: Final = Decimal("1.00001")


def prices_match(accepted: Decimal, reported: Decimal) -> bool:
    """Apply the inclusive tolerance, relative to the accepted price, exactly."""
    # The products need only the digits of both factors; comparing never rounds.
    digits = len(accepted.as_tuple().digits) + len(UPPER.as_tuple().digits)
    exact = Context(prec=digits, Emax=MAX_EMAX, Emin=MIN_EMIN, traps=[])
    with localcontext(exact):
        low, high = accepted * LOWER, accepted * UPPER
    return low <= reported <= high


@dataclass(frozen=True, slots=True, kw_only=True)
class TermsComparison:
    """One instance's accepted price and disk beside what it was seen to report."""

    instance: ResourceId
    command: str
    currency: str
    hourly: Decimal | None  # None: the saved accepted price is damaged
    disk_gb: int
    reported: ReportedTerms = field(default_factory=ReportedTerms)

    def _price(self) -> Decimal | None:
        """Return the reported price, if the accepted one can be compared with it."""
        rate = self.reported.hourly
        if self.hourly is None or rate is None or rate.currency != self.currency:
            return None
        return rate.amount

    def differences(self) -> list[str]:
        """Say each reported value that differs from the accepted one."""
        price, disk, found = self._price(), self.reported.disk_gb, []
        name = f"instance {self.instance.provider}:{self.instance.native_id}"
        accepted = self.hourly
        if (
            price is not None
            and accepted is not None
            and not prices_match(accepted, price)
        ):
            unit = f"{self.currency}/hour"
            found.append(
                f"{name} reported a price of {price} {unit}; "
                f"the accepted price is {self.hourly} {unit}"
            )
        if disk is not None and disk != self.disk_gb:
            found.append(
                f"{name} reported {disk} GiB of disk; "
                f"the accepted size is {self.disk_gb} GiB"
            )
        return found

    def warning(self, difference: str, *, destroyable: bool) -> str:
        """Word one difference, with the destroy command while it may be needed."""
        if not destroyable:
            return f"Warning: {difference}."
        target = Target(self.instance, ResourceKind.INSTANCE)
        undo = destroy_command(target, self.command)
        return f"Warning: {difference}. To destroy it: {undo}"

    def lines(self, *, destroyable: bool) -> list[str]:
        """Word the final result: every difference, then what was not compared."""
        found = [self.warning(x, destroyable=destroyable) for x in self.differences()]
        name = f"Instance {self.instance.provider}:{self.instance.native_id}"
        missing = (
            ("hourly price", self._price()),
            ("allocated disk", self.reported.disk_gb),
        )
        found += [
            f"{name}: the {what} was not compared with the accepted terms."
            for what, value in missing
            if value is None
        ]
        return found
