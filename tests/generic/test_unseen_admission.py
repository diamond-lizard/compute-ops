#!/usr/bin/env python3
# Check that the locked admission itself refuses while an instance is unseen.
"""No preview or acknowledgement is involved: the state alone refuses."""

from typing import TYPE_CHECKING

import pytest
from destroy_records import instance
from destroy_support import site
from rent_preview_support import Scene
from rental_fixtures import running
from test_rent_admission import Talk, run

from compute_ops.core.rent_types import Status
from compute_ops.core.state.schema import StateError

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site


def test_a_new_rental_is_refused_under_the_lock(tmp_path: Path) -> None:
    place = site(tmp_path)
    instance(place, unseen=True)
    with pytest.raises(StateError, match=r"Never shown.*vast:9"), running(place.bound):
        pass


def test_admission_sees_one_recorded_while_consent_was_asked(
    installed_site: Site,
) -> None:
    scene = Scene(installed_site.access, installed_site.bound.account)

    def record() -> None:
        instance(installed_site, unseen=True)

    done = run(Talk(scene, hooks={"consent": record}))
    assert done.status is Status.BLOCKED
    assert "vast:9" in done.detail
