#!/usr/bin/env python3
# Read an instance once and show a restored pin's saved commands with their check.
"""The shared tail of status and retrieval for a pin carried through a restore."""

from typing import TYPE_CHECKING

from compute_ops.core.restored_commands import restored_commands
from compute_ops.providers.base.provider_observation import (
    CompleteNegative,
    ExactMatch,
    Inconclusive,
)

if TYPE_CHECKING:
    from compute_ops.core.restored_commands import RestoredPin
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.vast.endpoint_check import EndpointReport
    from compute_ops.providers.vast.report_instance_source import (
        ReportInstance,
        ReportSource,
    )


class InstanceUnobservedError(Exception):
    """A report needed an instance that could not be read, so nothing is known."""

    def __init__(self, ref: ResourceId, why: Inconclusive) -> None:
        """Record which instance and why the read decided nothing."""
        self.ref = ref
        self.why = why
        super().__init__(f"could not observe {ref.provider}:{ref.native_id}: {why}")


def observe_instance(
    source: ReportSource, ref: ResourceId, *, tolerate: bool
) -> tuple[ReportInstance | None, bool]:
    """Return the instance (None if absent) and whether the read decided nothing.

    ``tolerate`` is true only while a restored pin's local commands are at
    stake. Otherwise an undecided read raises, and never passes for absence. A
    match naming another instance than the one asked about is undecided too.
    """
    found = source.get_instance(ref)
    if isinstance(found, ExactMatch):
        if found.value.ref == ref:
            return found.value, False
        found = Inconclusive.INCOMPLETE_INVENTORY
    if isinstance(found, CompleteNegative):
        return None, False
    if tolerate:
        return None, True
    raise InstanceUnobservedError(ref, found)


def restored_fields(
    pin: RestoredPin, report: EndpointReport, remote_path: str | None = None
) -> dict[str, str | None]:
    """Return the saved commands together with the endpoint verdict and note."""
    fields = restored_commands(pin, remote_path)
    fields["endpoint_check"] = report.check.value
    fields["endpoint_note"] = report.note
    return fields
