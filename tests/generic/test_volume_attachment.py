"""Tests for when a volume is made, and which one an instance comes up with."""

import json
from typing import TYPE_CHECKING

import pytest
from fake_access import EchoTransport, access_in, nothing_recorded, reopened
from fake_agreement import holds
from fake_client import scripted_client
from fake_rental import CAPACITY, CREATED, FIRST, offer_answer, request, terms
from fake_terminal import FakeTerminal
from fake_transport import lost_connection, ok
from resource_fixtures import adopted
from state_fixtures import viewed

from compute_ops.core.confirmation import Confirmation
from compute_ops.core.state.term_reads import attached_volume
from compute_ops.core.volume_plan import VolumeIntent, VolumePlan
from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.vast.rent import RentalDeclinedError, rent_named_offer
from compute_ops.providers.vast.retry_errors import AmbiguousOutcomeError

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from state_fixtures import Bound

EXISTING = VolumePlan(VolumeIntent.REUSE, existing_volume_id=9, existing_machine_id=20)


def test_the_volume_is_only_made_once_the_operator_has_agreed(
    installed_bound: Bound,
) -> None:
    access = reopened(installed_bound)
    transport = EchoTransport([ok(offer_answer()), ok(CAPACITY)])
    rented = request(volume_plan=FIRST, mount_path="/volume", terms=terms(volume=True))
    declined = Confirmation(ask=lambda _: "no", input_stream=FakeTerminal())
    with pytest.raises(RentalDeclinedError):
        rent_named_offer(scripted_client(transport), access, rented, declined)
    assert len(transport.requests) == 2
    assert nothing_recorded(installed_bound.root)


def test_an_existing_volume_is_attached_rather_than_another_being_made(
    installed_bound: Bound,
) -> None:
    adopted(installed_bound, "9", ResourceKind.VOLUME)
    answers = [ok(offer_answer()), holds(9, 20), ok(offer_answer()), ok(CREATED)]
    transport = EchoTransport(answers)
    made = rent_named_offer(
        scripted_client(transport),
        reopened(installed_bound),
        request(volume_plan=EXISTING, mount_path="/volume"),
        Confirmation(given_in_advance=True),
    )
    sent = json.loads(transport.requests[3].body or b"{}")
    assert sent["volume_info"]["volume_id"] == 9
    methods = [item.method for item in transport.requests]
    assert methods == ["POST", "GET", "POST", "PUT"]
    with viewed(installed_bound.root) as db:
        assert attached_volume(db, made.attempt_id or "") == ResourceId("vast", "9")


def test_cleanup_never_targets_reused_storage_even_when_the_create_is_lost(
    tmp_path: Path,
) -> None:
    access, bound, _ = access_in(tmp_path)
    adopted(bound, "9", ResourceKind.VOLUME)
    started = [ok(offer_answer()), holds(9, 20), ok(offer_answer())]
    transport = EchoTransport([*started, lost_connection(), ok("{}")])
    with pytest.raises(AmbiguousOutcomeError):
        rent_named_offer(
            scripted_client(transport),
            access,
            request(volume_plan=EXISTING, mount_path="/volume"),
            Confirmation(given_in_advance=True),
        )
    with viewed(bound.root) as db:
        row = db.execute("SELECT attachment, volume_cleanup FROM rental").fetchone()
        assert row == ("existing", "none")
        fresh = db.execute("SELECT fresh_attempt_id FROM instance_terms").fetchone()
        assert fresh == (None,)
        assert db.execute("SELECT count(*) FROM deletion").fetchone() == (0,)


def test_a_rental_with_no_cache_comes_up_without_a_volume(
    installed_bound: Bound,
) -> None:
    transport = EchoTransport([ok(offer_answer()), ok(offer_answer()), ok(CREATED)])
    rent_named_offer(
        scripted_client(transport),
        reopened(installed_bound),
        request(),
        Confirmation(given_in_advance=True),
    )
    sent = json.loads(transport.requests[2].body or b"{}")
    assert "volume_info" not in sent
