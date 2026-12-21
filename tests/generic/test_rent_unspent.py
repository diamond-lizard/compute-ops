#!/usr/bin/env python3
# Check refusals and conflicts leave a rental unsent or unclear, with make pytest.
"""Nothing is sent or recorded without consent, exact terms and a verified owner."""

from typing import TYPE_CHECKING

import pytest
from fake_access import EchoTransport, access_in, nothing_recorded
from fake_client import scripted_client
from fake_rental import FIRST, MADE_VOLUME_ID, offer_answer, request, terms
from fake_terminal import FakeTerminal
from fake_transport import ok
from rent_support import FRESH_ANSWERS
from resource_fixtures import adopted
from state_fixtures import ScriptedOwner, viewed

from compute_ops.core.confirmation import Confirmation
from compute_ops.core.state.resource_conflict import ResourceConflictError
from compute_ops.core.state.resource_inventory import recorded_all
from compute_ops.core.state.schema import StateError
from compute_ops.core.state_access import StateAccess
from compute_ops.core.volume_action import VolumeMeansError
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.vast.rent import RentalDeclinedError, rent_named_offer
from compute_ops.providers.vast.rent_terms import RentalTermsError

if TYPE_CHECKING:
    from pathlib import Path


def test_a_declined_rental_sends_and_records_nothing(tmp_path: Path) -> None:
    access, bound, owner = access_in(tmp_path)
    transport = EchoTransport([ok(offer_answer())])
    declined = Confirmation(ask=lambda _: "no", input_stream=FakeTerminal())
    with pytest.raises(RentalDeclinedError):
        rent_named_offer(scripted_client(transport), access, request(), declined)
    assert (len(transport.requests), owner.calls) == (1, 0)
    assert nothing_recorded(bound.root)


def test_missing_terms_send_and_record_nothing(tmp_path: Path) -> None:
    access, bound, owner = access_in(tmp_path)
    transport = EchoTransport([ok(offer_answer())])
    with pytest.raises(RentalTermsError, match="exact terms"):
        rent_named_offer(
            scripted_client(transport),
            access,
            request(terms=None),
            Confirmation(given_in_advance=True),
        )
    assert (len(transport.requests), owner.calls) == (1, 0)
    assert nothing_recorded(bound.root)


@pytest.mark.parametrize("path", ["/a/", "/a//b", "//a", "/a/./b", "/a/../b", "/a\0"])
def test_a_noncanonical_mount_path_sends_nothing(tmp_path: Path, path: str) -> None:
    access, bound, _ = access_in(tmp_path)
    transport = EchoTransport([])
    asked = request(volume_plan=FIRST, mount_path=path, terms=terms(volume=True))
    with pytest.raises(VolumeMeansError):
        rent_named_offer(scripted_client(transport), access, asked, Confirmation())
    assert (transport.requests, nothing_recorded(bound.root)) == ([], True)


def test_an_unavailable_owner_refuses_before_anything_is_recorded(
    tmp_path: Path,
) -> None:
    access, bound, _ = access_in(tmp_path)
    nobody = StateAccess(access.root, ScriptedOwner((None,)), access.clock)
    transport = EchoTransport([ok(offer_answer())])
    with pytest.raises(StateError, match="Verify the provider account"):
        rent_named_offer(
            scripted_client(transport),
            nobody,
            request(),
            Confirmation(given_in_advance=True),
        )
    assert (len(transport.requests), nothing_recorded(bound.root)) == (1, True)


def test_a_volume_record_of_another_origin_with_the_same_number_is_rejected(
    tmp_path: Path,
) -> None:
    access, bound, _ = access_in(tmp_path)
    other = adopted(bound, str(MADE_VOLUME_ID), ResourceKind.VOLUME)
    transport = EchoTransport([ok(offer_answer()), *FRESH_ANSWERS])
    with pytest.raises(ResourceConflictError):
        rent_named_offer(
            scripted_client(transport),
            access,
            request(volume_plan=FIRST, mount_path="/volume", terms=terms(volume=True)),
            Confirmation(given_in_advance=True),
        )
    sent = [item.method for item in transport.requests]
    assert sent == ["POST"] * 4 + ["PUT", "GET"]
    with viewed(bound.root) as db:
        assert recorded_all(db) == (other,)
        later = db.execute("SELECT status, candidate_id FROM attempt").fetchall()
        assert later == [("unclear", str(MADE_VOLUME_ID))]
