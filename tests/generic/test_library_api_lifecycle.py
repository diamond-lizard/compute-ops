#!/usr/bin/env python3
# Check supported lifecycle calls on real state with a scripted provider wire.
"""The guards behind the library surface refuse, and their outcomes come through."""

import io
from typing import TYPE_CHECKING, Never

import pytest
from destroy_answers import EMPTY, LISTING
from destroy_ledger import recorded
from destroy_records import instance
from library_api_support import answering, askers, rig_session, rig_tools, session_at
from rental_selection_terms_support import ASK
from vast_rental_adapter_support import Rig

from compute_ops import Confirmation, ResourceId, ResourceKind
from compute_ops.api_inputs import (
    AdoptRequest,
    HostKeyTools,
    RecordRequest,
    RentRequest,
)
from compute_ops.api_outcomes import DeliveryStatus, RentStatus
from compute_ops.lifecycle import adopt, forget, record_host_key, rent
from compute_ops.types import StateError, StillOnAccountError, Target

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site

NINE = Target(ResourceId("vast", "9"), ResourceKind.INSTANCE)
FINGERPRINT = "SHA256:" + "A" * 43


def never_observed(_host: str, _port: int) -> Never:
    message = "No endpoint may be observed"
    raise AssertionError(message)


def never_read(_path: Path) -> Never:
    message = "No key may be fingerprinted"
    raise AssertionError(message)


@pytest.mark.parametrize(
    ("reply", "status", "creates"),
    [("yes", RentStatus.RENTED, 1), ("no", RentStatus.DECLINED, 0)],
)
def test_rent_reports_the_guarded_outcome_of_the_consent_answer(
    tmp_path: Path, reply: str, status: RentStatus, creates: int
) -> None:
    rig = Rig(tmp_path)
    tools = rig_tools(rig, tmp_path / "key")
    request = RentRequest(ASK, tools.waiting)
    result = rent(rig_session(rig), request, tools, askers(lambda _: reply))
    assert result.status is status
    assert len(rig.wire.sent("PUT")) == creates
    delivered = result.delivery
    assert (delivered is not None) == bool(creates)
    if delivered is not None:
        assert delivered.status is DeliveryStatus.READY


def test_forget_refuses_a_listed_instance_and_drops_a_vanished_one(
    installed_site: Site,
) -> None:
    place = installed_site
    instance(place)
    listed, _ = session_at(place, LISTING)
    with pytest.raises(StillOnAccountError):
        forget(listed, NINE, answering("yes"))
    assert recorded(place) == (("instance", "9"),)
    gone, _ = session_at(place, EMPTY, EMPTY)
    assert forget(gone, NINE, answering("yes"))
    assert recorded(place) == ()


def test_advance_consent_never_adopts_or_pins(
    installed_site: Site, tmp_path: Path
) -> None:
    session, wire = session_at(installed_site)
    advance = Confirmation(given_in_advance=True, output=io.StringIO())
    with pytest.raises(StateError, match="interactive answer"):
        adopt(session, AdoptRequest(NINE.kind, NINE.identity), advance)
    tools = HostKeyTools(never_observed, never_read, tmp_path)
    wanted = RecordRequest(NINE.identity, FINGERPRINT)
    with pytest.raises(StateError, match="interactive answer"):
        record_host_key(session, wanted, tools, advance)
    assert wire.requests == []
    assert recorded(installed_site) == ()
