#!/usr/bin/env python3
# Check admission refuses while saved records contradict each other.
"""Real state; no preview or acknowledgement can waive the refusal."""

from typing import TYPE_CHECKING

import pytest
from destroy_records import instance
from destroy_support import site
from rent_preview_support import Scene
from rental_fixtures import running
from resource_fixtures import adopted, destroyed, live
from restore_preflight_support import active_database, damage
from state_fixtures import viewed
from test_rent_admission import Talk, run

from compute_ops.core.rent_types import Status
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceKind

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site

REFUSED = r"do not fit together.*Nothing is rented while these records remain"
DAMAGES = [
    pytest.param("UPDATE resource SET native_id = '8'", id="record"),
    pytest.param(
        "UPDATE attempt SET result_id = '8', candidate_id = NULL", id="attempt"
    ),
    pytest.param("DELETE FROM resource", id="key alone"),
]


@pytest.mark.parametrize("sql", DAMAGES)
def test_the_create_transaction_refuses(tmp_path: Path, sql: str) -> None:
    place = site(tmp_path)
    instance(place)
    damage(active_database(place.access.root), sql)
    with pytest.raises(StateError, match=REFUSED), running(place.bound):
        pass


@pytest.mark.parametrize("sql", DAMAGES)
def test_admission_sees_damage_done_while_consent_was_asked(
    installed_site: Site, sql: str
) -> None:
    scene = Scene(installed_site.access, installed_site.bound.account)

    def record() -> None:
        instance(installed_site)
        damage(active_database(installed_site.access.root), sql)

    talk = Talk(scene, hooks={"consent": record})
    done = run(talk)
    assert done.status is Status.BLOCKED
    assert "Nothing is rented while these records remain." in done.detail
    assert talk.sends == []


def test_a_key_alone_names_its_rental_attempt(tmp_path: Path) -> None:
    place = site(tmp_path)
    instance(place)
    with viewed(place.access.root) as db:
        label = db.execute("SELECT label FROM attempt").fetchone()[0]
    damage(active_database(place.access.root), "DELETE FROM resource")
    with pytest.raises(StateError) as told, running(place.bound):
        pass
    assert f"rental attempt vast:9 (label {label})" in str(told.value)


def test_healthy_records_and_a_removal_alone_are_admitted(tmp_path: Path) -> None:
    place = site(tmp_path)
    destroyed(place.bound, live(adopted(place.bound, "9", ResourceKind.INSTANCE)))
    adopted(place.bound, "12", ResourceKind.INSTANCE)
    with running(place.bound) as started:
        assert started.attempt.op_id
