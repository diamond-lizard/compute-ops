#!/usr/bin/env python3
# Drive paid rents through real state while one earlier survivor still bills.
"""Providers and people are scripted; the writer, locks, stamps and state are real."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
import rental_charge_support as rc
from create_attempt_support import LOST
from creation_support import status_of
from destroy_resume_support import KindPort
from destroy_support import Naps
from destroy_support import Site as Root
from port_support import at
from readiness_fakes import INSTANCE, OTHER, VOLUME
from rent_lifecycle_support import Fresh, Voices, rent_at
from rent_preview_support import held
from test_rent_delivery import deleter
from test_rent_retry_lifecycle import sessions

from compute_ops.core.rent_types import Status
from compute_ops.core.rental_charge_choice import confirm
from compute_ops.core.retry_quit_choice import Disposition
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.schema import StateError

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site
    from rent_delivery_support import Answer

    from compute_ops.providers.base.identity import ResourceId


def survivor_site(
    parent: Path, volumes: list[Answer], instances: list[Answer]
) -> Fresh:
    site = Fresh(parent=parent, port=deleter(), volumes=volumes, instances=instances)
    rc.exhaust(Root(site.access, site.bound, Naps()), at())
    return site


class Declining(Voices):
    """Acknowledge the first charges question and decline every later one."""

    def answer(self, who: str, prompt: str) -> str:
        """Answer as scripted, except for any charges question after the first."""
        reply = super().answer(who, prompt)
        later = [name for name, _ in self.asked].count("charges") > 1
        return "no" if who == "charges" and later else reply


def test_one_acknowledged_charge_pays_through_the_held_writer(tmp_path: Path) -> None:
    site = survivor_site(tmp_path, [VOLUME], [INSTANCE])
    writers: list[bool] = []

    def create() -> ResourceId:
        writers.append(held(site.access.root))
        return INSTANCE

    site.instances[:] = [create]
    voices = Voices(site.bound.root, {})
    result = rent_at(site, voices, advance=False)
    assert result.status is Status.RENTED
    assert voices.asked == [("charges", False), ("consent", False)]
    assert writers == [True]
    assert (len(site.volume_orders), len(site.instance_orders)) == (1, 1)
    assert site.port is not None
    assert site.port.sends == []


def test_a_declined_charge_after_a_retry_keeps_the_release(tmp_path: Path) -> None:
    site = survivor_site(tmp_path, [VOLUME, OTHER], [LOST, INSTANCE])
    voices = Declining(site.bound.root, {"retry": "retry"})
    result = rent_at(site, voices, sessions=sessions(site))
    (earlier,) = result.earlier
    assert earlier.outcome is not None
    assert earlier.outcome.disposition is Disposition.RETRY
    assert result.status is Status.CHARGES
    assert [who for who, _ in voices.asked] == ["charges", "retry", "charges"]
    (first,) = site.instance_orders
    assert status_of(site.bound, first.attempt.attempt_id) is AttemptStatus.RELEASED
    assert len(site.volume_orders) == 1


def test_no_outstanding_still_requires_the_exact_scope(installed_site: Site) -> None:
    resolve = rc.resolving(installed_site, KindPort([Presence.LIVE]))
    found = rc.assessed(installed_site, resolve)
    assert found.items == ()
    assert confirm(found, found.scope, None) is None
    seen = found.scope.observed
    moved = replace(found.scope, observed=replace(seen, revision=seen.revision + 1))
    with pytest.raises(StateError, match="changed since"):
        confirm(found, moved, None)
