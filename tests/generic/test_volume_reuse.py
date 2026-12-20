"""Tests for which volumes a root has, and for keeping two roots apart."""

import json
from typing import TYPE_CHECKING

import pytest
from attempt_support import FRESH
from fake_access import access_in, reopened
from fake_client import scripted_client
from fake_transport import ScriptedTransport, lost_connection, ok
from rental_fixtures import running
from resource_fixtures import adopted

from compute_ops.core.volume_view import ExistingVolume
from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.vast.volume_reuse import (
    ReuseUndeterminedError,
    existing_volumes,
)

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from state_fixtures import Bound

    from compute_ops.providers.vast.vast_client import VastClient


def account_with(*volume_ids: int, machine: int = 20) -> VastClient:
    """Return a client whose account holds exactly these volumes."""
    volumes = [{"id": volume_id, "machine_id": machine} for volume_id in volume_ids]
    return scripted_client(ScriptedTransport([ok(json.dumps({"volumes": volumes}))]))


def volume(native_id: str, machine: int = 20) -> ExistingVolume:
    """Return the volume as it is expected to be reported."""
    return ExistingVolume(ResourceId("vast", native_id), machine)


def test_a_volume_the_account_still_has_is_usable(installed_bound: Bound) -> None:
    access, bound = reopened(installed_bound), installed_bound
    adopted(bound, "9", ResourceKind.VOLUME)
    assert existing_volumes(account_with(9), access) == [volume("9")]


def test_where_a_volume_sits_is_what_the_account_says_now(
    installed_bound: Bound,
) -> None:
    access, bound = reopened(installed_bound), installed_bound
    adopted(bound, "9", ResourceKind.VOLUME)
    assert existing_volumes(account_with(9, machine=33), access) == [volume("9", 33)]


def test_a_volume_the_account_no_longer_has_is_not_reused(
    installed_bound: Bound,
) -> None:
    access, bound = reopened(installed_bound), installed_bound
    adopted(bound, "9", ResourceKind.VOLUME)
    assert existing_volumes(account_with(1234), access) == []


def test_a_root_never_sees_the_other_root_s_volume(tmp_path: Path) -> None:
    development, dev_bound, _ = access_in(tmp_path / "development")
    production, prod_bound, _ = access_in(tmp_path / "production")
    adopted(dev_bound, "9", ResourceKind.VOLUME)
    adopted(prod_bound, "8", ResourceKind.VOLUME)
    assert existing_volumes(account_with(9, 8), development) == [volume("9")]
    assert existing_volumes(account_with(9, 8), production) == [volume("8")]


def test_a_volume_reserved_by_a_rental_is_not_offered_for_reuse(
    installed_bound: Bound,
) -> None:
    access, bound = reopened(installed_bound), installed_bound
    with running(bound, FRESH) as run:
        run.confirm("9")
    assert existing_volumes(account_with(9), access) == []


def test_an_account_that_cannot_be_reached_is_undetermined_not_a_guess(
    installed_bound: Bound,
) -> None:
    access, bound = reopened(installed_bound), installed_bound
    adopted(bound, "9", ResourceKind.VOLUME)
    answers = [lost_connection() for _ in range(6)]
    client = scripted_client(ScriptedTransport(answers))
    with pytest.raises(ReuseUndeterminedError, match="cannot tell"):
        existing_volumes(client, access)


def test_a_root_with_no_records_asks_the_account_nothing(
    installed_bound: Bound,
) -> None:
    access = reopened(installed_bound)
    transport = ScriptedTransport([])
    assert existing_volumes(scripted_client(transport), access) == []
    assert transport.requests == []
