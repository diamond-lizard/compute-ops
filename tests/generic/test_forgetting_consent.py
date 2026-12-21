#!/usr/bin/env python3
# Check that nothing is forgotten without real agreement, with make pytest.
"""Tests that nothing is forgotten unless somebody really agreed."""

import io
from typing import TYPE_CHECKING

import pytest
from destroy_ledger import recorded
from destroy_recovery_support import restore
from destroy_support import site
from forget_support import answered, silent
from port_support import forget_absent
from recovery_site_checks import complete
from resource_fixtures import adopted

from compute_ops.core.confirmation import Confirmation, ConfirmationRequiredError
from compute_ops.core.forgetting import ForgetDeclinedError
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceKind

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site


class FakeTty(io.StringIO):
    """A stream claiming somebody is reading from a terminal."""

    def isatty(self) -> bool:
        """Say yes."""
        return True


def test_saying_no_leaves_every_record_in_place(installed_site: Site) -> None:
    place = installed_site
    adopted(place.bound, "7", ResourceKind.VOLUME)
    ask = Confirmation(
        input_stream=FakeTty(""), ask=lambda _: "no", output=io.StringIO()
    )
    with pytest.raises(ForgetDeclinedError):
        forget_absent(place, ResourceKind.VOLUME, "7", confirmation=ask)
    assert recorded(place) == (("volume", "7"),)


def test_without_anybody_to_ask_nothing_happens(installed_site: Site) -> None:
    place = installed_site
    adopted(place.bound, "7", ResourceKind.VOLUME)
    with pytest.raises(ConfirmationRequiredError):
        forget_absent(place, ResourceKind.VOLUME, "7", confirmation=silent())
    assert recorded(place) == (("volume", "7"),)


def test_a_recovery_completed_at_the_prompt_forgets_nothing(tmp_path: Path) -> None:
    place = site(tmp_path)
    adopted(place.bound, "7", ResourceKind.VOLUME)
    restore(place)
    ask = answered(during=lambda: complete(place))
    with pytest.raises(StateError, match="Local state changed"):
        forget_absent(place, ResourceKind.VOLUME, "7", confirmation=ask)
    assert recorded(place) == (("volume", "7"),)
