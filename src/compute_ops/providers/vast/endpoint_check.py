#!/usr/bin/env python3
# Say at status time whether the provider still reports a restored pin's endpoint.
"""Compare one already-read provider observation with a restored pin's endpoint.

Nothing here asks the provider again or writes anything, and the result is about
status time only, never a live SSH check; commands always use the saved address
and key. ``confirmed``: a trusted exact record, read while the account is proven
for the run, names the saved endpoint. ``changed``: it names another. ``unverified``:
anything else --- a failed lookup, an absent instance, no or another account
proof, or a record that is not exact.
"""

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from compute_ops.providers.vast.fresh_account import account_problem

if TYPE_CHECKING:
    from compute_ops.core.restored_commands import RestoredPin
    from compute_ops.providers.base.verified_account import VerifiedAccount
    from compute_ops.providers.vast.fresh_account import AccountCheck
    from compute_ops.providers.vast.report_instance_source import ReportInstance

SCOPE = "This was a provider lookup at status time, not a live SSH check."
COMMANDS = "The commands use the saved address and key only; the pin was not replaced."


class EndpointCheck(StrEnum):
    """How the provider's endpoint compared with the saved one."""

    CONFIRMED = "confirmed"
    CHANGED = "changed"
    UNVERIFIED = "unverified"


@dataclass(frozen=True, slots=True)
class EndpointReport:
    """The verdict and the sentence that says what it does and does not show."""

    check: EndpointCheck
    note: str


def _unverified(reason: str) -> EndpointReport:
    """Warn that the saved endpoint could not be compared with the provider's."""
    note = f"WARNING endpoint unverified ({reason}). {COMMANDS} {SCOPE}"
    return EndpointReport(EndpointCheck.UNVERIFIED, note)


def judge_instance(
    pin: RestoredPin,
    instance: ReportInstance | None,
    *,
    lookup_failed: bool,
    local: VerifiedAccount,
    account: AccountCheck | None,
) -> EndpointReport:
    """Compare the observation status already made with the saved endpoint."""
    if lookup_failed:
        return _unverified("the provider lookup failed")
    if instance is None:
        return _unverified("the provider no longer lists the instance")
    problem = account_problem(pin, local, account)
    if problem is not None:
        return _unverified(problem)
    reported = instance.endpoint
    if reported is None:
        return _unverified("the provider record is not an exact one for this instance")
    if reported == (pin.target.host, pin.target.port):
        note = (
            f"Endpoint confirmed: the provider reports {pin.target.endpoint}, "
            f"the saved endpoint. {SCOPE}"
        )
        return EndpointReport(EndpointCheck.CONFIRMED, note)
    note = (
        f"WARNING endpoint changed: the provider reports {reported[0]}:{reported[1]}, "
        f"but the saved pin is for {pin.target.endpoint}. {COMMANDS} {SCOPE}"
    )
    return EndpointReport(EndpointCheck.CHANGED, note)
