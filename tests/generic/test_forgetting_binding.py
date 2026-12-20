#!/usr/bin/env python3
# Check a forget stays bound to the installation, recovery and account shown.
"""Restores, recoveries and account changes around the prompt refuse the forget."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from destroy_answers import UNLISTED
from destroy_ledger import recorded
from destroy_recovery_support import restore
from destroy_support import site
from forget_support import Tripwire, agreed, answered, forget
from resource_fixtures import adopted
from state_fixtures import ScriptedOwner

from compute_ops.core.confirmation import Confirmation
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site

VOLUME = ResourceKind.VOLUME


def recorded_volume(tmp_path: Path) -> Site:
    """Return a site that records volume 7 and nothing else."""
    place = site(tmp_path)
    adopted(place.bound, "7", VOLUME)
    return place


def test_an_installation_replaced_at_the_prompt_forgets_nothing(
    tmp_path: Path,
) -> None:
    place = recorded_volume(tmp_path)
    ask = answered(during=lambda: restore(place))
    with pytest.raises(StateError, match="Local state changed"):
        forget(place, VOLUME, 7, UNLISTED, UNLISTED, confirmation=ask)
    assert recorded(place) == (("volume", "7"),)


def test_a_new_revision_with_the_same_lines_is_still_forgotten(
    tmp_path: Path,
) -> None:
    place = recorded_volume(tmp_path)

    def other_record() -> None:
        adopted(place.bound, "8", VOLUME)

    ask = answered(during=other_record)
    forget(place, VOLUME, 7, UNLISTED, UNLISTED, confirmation=ask)
    assert recorded(place) == (("volume", "8"),)


def test_advance_consent_is_refused_while_a_recovery_is_pending(
    tmp_path: Path,
) -> None:
    place = recorded_volume(tmp_path)
    restore(place)
    with pytest.raises(StateError, match="omit advance consent"):
        forget(place, VOLUME, 7, UNLISTED, UNLISTED, confirmation=agreed())
    assert recorded(place) == (("volume", "7"),)


def test_a_recovery_that_appears_before_the_writer_refuses_advance_consent(
    tmp_path: Path,
) -> None:
    place = recorded_volume(tmp_path)
    shown = Tripwire(lambda: restore(place))
    ask = Confirmation(given_in_advance=True, output=shown)
    with pytest.raises(StateError, match="omit advance consent"):
        forget(place, VOLUME, 7, UNLISTED, UNLISTED, confirmation=ask)
    assert recorded(place) == (("volume", "7"),)


def test_an_account_that_differs_after_the_prompt_refuses_the_forget(
    tmp_path: Path,
) -> None:
    place = recorded_volume(tmp_path)
    account = place.bound.account
    other = replace(account, account_id="someone-else")
    for second in (other, None):
        access = replace(place.access, verify=ScriptedOwner((account, second)))
        with pytest.raises(StateError, match="account"):
            forget(replace(place, access=access), VOLUME, 7, UNLISTED, UNLISTED)
        assert recorded(place) == (("volume", "7"),)
