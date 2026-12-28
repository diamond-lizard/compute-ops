#!/usr/bin/env python3
# Import the values which name a blacklisted machine and say why it is listed.
"""Only an entry the program adds carries what a provider said about an instance."""

from dataclasses import dataclass
from enum import StrEnum
from typing import Final

from compute_ops.core.state.values import checked_integer
from compute_ops.providers.base.identity import nonempty_text

# The last second of the year 9999. Its fraction is left out: dividing the
# microseconds to a float of seconds rounds the last of them up to year 10000.
LATEST_ADDED_AT: Final = 253_402_300_799_000_000


class AddedBy(StrEnum):
    """Who put a machine on the list."""

    OPERATOR = "operator"
    PROGRAM = "program"


def require_provider_name(provider: str) -> None:
    """Require a provider name, which cannot be empty or contain a colon."""
    if ":" in nonempty_text(provider, "provider"):
        message = "Provider name cannot contain a colon"
        raise ValueError(message)


@dataclass(frozen=True, slots=True)
class Machine:
    """One provider's machine number; the same number elsewhere is another one."""

    provider: str
    machine_id: int

    def __post_init__(self) -> None:
        """Require a provider name and a positive number SQLite can hold."""
        require_provider_name(self.provider)
        checked_integer(self.machine_id, minimum=1)


def _require_text(value: object, field: str) -> None:
    """Require text, which may be empty; a damaged row can hold anything."""
    if not isinstance(value, str):
        message = f"Expected text for {field}"
        raise TypeError(message)


@dataclass(frozen=True, slots=True)
class ProgramReport:
    """The instance behind an automatic entry and what the provider said of it."""

    instance_id: str
    provider_message: str

    def __post_init__(self) -> None:
        """Require an instance ID; a provider may have said nothing."""
        nonempty_text(self.instance_id, "instance ID")
        _require_text(self.provider_message, "provider message")


@dataclass(frozen=True, slots=True, kw_only=True)
class BlacklistEntry:
    """A listed machine; without a program report the operator added it.

    ``added_at`` is in microseconds since the epoch.
    """

    machine: Machine
    added_at: int
    reason: str
    report: ProgramReport | None = None

    def __post_init__(self) -> None:
        """Require a valid time and a reason."""
        if checked_integer(self.added_at) > LATEST_ADDED_AT:
            message = "A blacklist entry cannot be dated after the year 9999"
            raise ValueError(message)
        nonempty_text(self.reason, "blacklist reason")

    @property
    def added_by(self) -> AddedBy:
        """Say who added the entry."""
        return AddedBy.OPERATOR if self.report is None else AddedBy.PROGRAM
