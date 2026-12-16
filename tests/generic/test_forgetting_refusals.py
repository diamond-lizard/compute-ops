"""Tests for every refusal that guards forgetting a record."""

from typing import TYPE_CHECKING

import pytest
from destroy_answers import EMPTY, LISTING, UNLISTED
from destroy_ledger import recorded
from destroy_support import site
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok
from resource_fixtures import adopted

from vast_engine.confirmation import Confirmation
from vast_engine.forget_flow import forget_record
from vast_engine.forgetting import NothingRecordedError, StillOnAccountError
from vast_engine.http_types import NetworkFailureError
from vast_engine.identity import ResourceKind
from vast_engine.retry_errors import TransientFailurePersistedError

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site
    from fake_transport import Answer


def attempt(
    place: Site,
    kind: ResourceKind,
    vast_id: int,
    *answers: Answer,
) -> ScriptedTransport:
    """Try to forget one kind and number, returning the transport used."""
    transport = ScriptedTransport(list(answers))
    forget_record(
        scripted_client(transport),
        place.access,
        kind,
        vast_id,
        Confirmation(given_in_advance=True),
    )
    return transport


def test_refuses_while_the_account_still_lists_the_instance(tmp_path: Path) -> None:
    place = site(tmp_path)
    adopted(place.bound, "9", ResourceKind.INSTANCE)
    with pytest.raises(StillOnAccountError, match="instance 9"):
        attempt(place, ResourceKind.INSTANCE, 9, LISTING)
    assert recorded(place) == (("instance", "9"),)


def test_refuses_while_the_account_still_lists_the_volume(tmp_path: Path) -> None:
    place = site(tmp_path)
    adopted(place.bound, "7", ResourceKind.VOLUME)
    listed = ok('{"volumes": [{"id": 7}]}')
    with pytest.raises(StillOnAccountError, match="volume 7"):
        attempt(place, ResourceKind.VOLUME, 7, listed)
    assert recorded(place) == (("volume", "7"),)


def test_a_different_kind_with_the_same_number_does_not_block_or_count(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    adopted(place.bound, "9", ResourceKind.VOLUME)
    with pytest.raises(NothingRecordedError, match="9"):
        attempt(place, ResourceKind.INSTANCE, 9, EMPTY)
    assert recorded(place) == (("volume", "9"),)


def test_an_unreachable_account_is_a_question_not_an_answer(tmp_path: Path) -> None:
    place = site(tmp_path)
    adopted(place.bound, "7", ResourceKind.VOLUME)
    failed = NetworkFailureError("GET", "/api/v0/volumes/", "timed out")
    with pytest.raises(TransientFailurePersistedError, match="list your volumes"):
        attempt(place, ResourceKind.VOLUME, 7, failed, failed, failed)
    assert recorded(place) == (("volume", "7"),)


def test_an_identifier_nobody_recorded_says_so(tmp_path: Path) -> None:
    place = site(tmp_path)
    with pytest.raises(NothingRecordedError, match="42"):
        attempt(place, ResourceKind.VOLUME, 42, UNLISTED)


def test_a_resource_that_reappears_during_the_prompt_is_not_forgotten(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    adopted(place.bound, "9", ResourceKind.INSTANCE)
    with pytest.raises(StillOnAccountError, match="instance 9"):
        attempt(place, ResourceKind.INSTANCE, 9, EMPTY, LISTING)
    assert recorded(place) == (("instance", "9"),)
