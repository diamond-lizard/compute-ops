#!/usr/bin/env python3
# Imported by a rent's delivery: which failed startups put a machine on the blacklist.
"""Typed facts only; nothing here reads or writes state."""

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from compute_ops.core.startup_errors import InstanceStartupFailedError

if TYPE_CHECKING:
    from compute_ops.core.last_report import LastReport
    from compute_ops.core.startup_stage import Unstarted
    from compute_ops.providers.base.identity import ResourceId


class Blacklisting(StrEnum):
    """What a rent did to the blacklist after its cleanup.

    ``FAILED`` says that the entry could not be confirmed: it was not written,
    or it is not known whether it was.
    """

    ADDED = "added"
    KEPT = "kept"
    FAILED = "failed"
    NOT_APPLICABLE = "not_applicable"


@dataclass(frozen=True, slots=True)
class FailedStartup:
    """A startup for which the instance's machine is to be listed, and why."""

    instance: ResourceId
    reason: str
    said: LastReport


def failed_startup(error: Unstarted, limit: int) -> FailedStartup | None:
    """Return what to list, or None for a limit reached on a refused login."""
    if isinstance(error, InstanceStartupFailedError):
        reason = "the provider reported that startup failed"
    elif error.said.login_refused:
        return None
    else:
        reason = f"startup did not finish within the {limit}s limit"
    return FailedStartup(error.instance, reason, error.said)
