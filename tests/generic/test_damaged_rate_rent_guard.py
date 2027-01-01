#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_damaged_rate_rent_guard.py
"""Only a live or unsettled instance with a damaged price refuses a new rental."""

from functools import partial
from typing import TYPE_CHECKING, Final

import pytest
from damaged_rate_support import ALL, DISK, HOURLY, INBOUND, rented, unchecked
from destroy_support import site
from rent_preview_support import Scene
from report_issue_support import released
from resource_fixtures import destroyed
from restore_preflight_support import active_database, damage
from settle_attempt_support import pending
from state_fixtures import bind
from test_rent_admission import Talk, run

from compute_ops.core.rent_price_refusal import require_rates
from compute_ops.core.state.damaged_record import UnreadableRecordError
from compute_ops.core.state.deletion_types import Presence, TargetCheck

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site

CLI: Final = "compute-ops"
PRICE: Final = "A saved price of instance vast:9 is damaged"


@pytest.mark.parametrize("sql", [HOURLY, INBOUND, ALL])
def test_a_rented_instance_refuses_until_it_is_destroyed(
    tmp_path: Path, sql: str
) -> None:
    place = site(tmp_path / "s")
    machine = rented(place.bound)
    root = place.access.root
    require_rates(root, CLI)
    damage(active_database(root), sql)
    with pytest.raises(UnreadableRecordError, match=PRICE):
        require_rates(root, CLI)
    target = machine.target
    check = TargetCheck(target.identity, target.kind, Presence.LIVE)
    destroyed(place.bound, check)
    require_rates(root, CLI)


def test_admission_sees_a_price_damaged_while_consent_was_asked(
    installed_site: Site,
) -> None:
    rented(installed_site.bound)
    root = installed_site.access.root
    scene = Scene(installed_site.access, installed_site.bound.account)
    # Only the damage happens during consent, so the local stamp does not move.
    spoil = partial(damage, active_database(root), HOURLY)
    talk = Talk(scene, hooks={"consent": spoil})
    with pytest.raises(UnreadableRecordError, match=PRICE):
        run(talk)
    assert (talk.sends, talk.asked) == ([], [("consent", False)])


def test_an_unresolved_creation_refuses(tmp_path: Path) -> None:
    bound, attempt = pending(tmp_path)
    damage(active_database(bound.root), HOURLY)
    released = f"forget --rental-attempt {attempt.attempt_id}"
    with pytest.raises(UnreadableRecordError, match=released):
        require_rates(bound.root, CLI)


def test_a_released_creation_does_not(tmp_path: Path) -> None:
    bound = bind(tmp_path)
    released(bound.root)
    damage(active_database(bound.root), HOURLY)
    require_rates(bound.root, CLI)


def test_a_missing_terms_row_is_left_to_other_guards(tmp_path: Path) -> None:
    place = site(tmp_path / "s")
    rented(place.bound)
    damage(active_database(place.access.root), "DELETE FROM instance_terms")
    require_rates(place.access.root, CLI)


@pytest.mark.parametrize("sql", [DISK, "DELETE FROM rental", "DELETE FROM operation"])
def test_other_damage_beside_the_price_keeps_the_unreadable_wording(
    tmp_path: Path, sql: str
) -> None:
    place = site(tmp_path / "s")
    machine = rented(place.bound)
    root = place.access.root
    damage(active_database(root), HOURLY)
    unchecked(root, sql)
    said = f"creation attempt {machine.attempt_id} cannot be read"
    with pytest.raises(UnreadableRecordError, match=said):
        require_rates(root, CLI)
