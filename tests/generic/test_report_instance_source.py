#!/usr/bin/env python3
# Check what a report may know of one instance, and what it must leave unknown.
"""Absent, unreadable and mismatched are different observations; none is guessed."""

from dataclasses import replace
from typing import TYPE_CHECKING, NamedTuple

import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok, refused

from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.provider_observation import (
    CompleteNegative,
    ExactMatch,
    Inconclusive,
)
from compute_ops.providers.vast.report_instance_source import (
    ReportInstance,
    VastReportSource,
)
from compute_ops.providers.vast.restored_status import (
    InstanceUnobservedError,
    observe_instance,
)

if TYPE_CHECKING:
    from compute_ops.providers.base.provider_observation import LookupResult
    from compute_ops.providers.vast.http_types import HttpResponse

REF = ResourceId("vast", "9")
BARE = ReportInstance(
    ref=REF, started_at=None, inbound_cost=None, outbound_cost=None, endpoint=None
)
OTHER = replace(BARE, ref=ResourceId("vast", "10"))
FAILED, PARTIAL = Inconclusive.FAILED_READ, Inconclusive.INCOMPLETE_INVENTORY
ZERO = ok('{"instances": {"id": 9, "inet_down_cost": 0, "inet_up_cost": null}}')


def seen(answer: HttpResponse) -> LookupResult[ReportInstance]:
    source = VastReportSource(scripted_client(ScriptedTransport([answer])))
    return source.get_instance(REF)


class Fixed(NamedTuple):
    """A source whose observation is decided in advance."""

    found: LookupResult[ReportInstance]

    def get_instance(self, ref: ResourceId) -> LookupResult[ReportInstance]:
        """Answer only for the instance this fake was asked about."""
        return self.found if ref == REF else PARTIAL


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        (ok('{"instances": null}'), CompleteNegative()),
        (refused(403, "forbidden", "not allowed"), FAILED),
        (ok('{"instances": {"id": 10}}'), PARTIAL),
        (ZERO, ExactMatch(replace(BARE, inbound_cost=0.0))),
    ],
)
def test_only_a_complete_answer_is_absence_and_a_zero_rate_is_not_unknown(
    answer: HttpResponse, expected: LookupResult[ReportInstance]
) -> None:
    assert seen(answer) == expected


@pytest.mark.parametrize("ref", [ResourceId("other", "9"), ResourceId("vast", "0")])
def test_a_foreign_or_nonpositive_reference_is_never_read(ref: ResourceId) -> None:
    transport = ScriptedTransport([])
    with pytest.raises(ValueError, match="positive Vast instance reference"):
        VastReportSource(scripted_client(transport)).get_instance(ref)
    assert transport.requests == []


@pytest.mark.parametrize(
    ("found", "expected"),
    [
        (FAILED, (None, True)),
        (ExactMatch(OTHER), (None, True)),
    ],
)
def test_observing_keeps_absent_undecided_and_mismatched_apart(
    found: LookupResult[ReportInstance], expected: tuple[ReportInstance | None, bool]
) -> None:
    assert observe_instance(Fixed(found), REF, tolerate=True) == expected


@pytest.mark.parametrize(
    ("found", "why"), [(FAILED, FAILED), (ExactMatch(OTHER), PARTIAL)]
)
def test_an_undecided_read_raises_when_no_restored_pin_is_at_stake(
    found: LookupResult[ReportInstance], why: Inconclusive
) -> None:
    with pytest.raises(InstanceUnobservedError) as raised:
        observe_instance(Fixed(found), REF, tolerate=False)
    assert (raised.value.ref, raised.value.why) == (REF, why)
