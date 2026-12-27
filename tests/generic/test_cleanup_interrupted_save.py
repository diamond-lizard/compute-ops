#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_cleanup_interrupted_save.py
"""An ID known only from an interrupted save is still the ID the report names."""

from dataclasses import replace
from typing import TYPE_CHECKING

from create_attempt_support import LOST, Lookup, exact
from damaged_page_support import tear_table
from local_failure_support import delivered
from rent_delivery_support import Site, plan_of
from rental_selection_terms_support import ASK
from unsaved_create_support import Clock

from compute_ops.core.rent_delivery_types import Status
from compute_ops.core.state.installation_files import DATABASE

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.resources import Target
    from compute_ops.providers.base.identity import ResourceKind
    from compute_ops.providers.base.provider_observation import LookupResult


class Tearing(Clock):
    """After raising a queued failure, damage the database at the next reading."""

    path: Path
    armed = False

    def __call__(self) -> int:
        """Damage the attempt table once, then behave as the plain clock."""
        if self.armed:
            self.armed = False
            tear_table(self.path, "attempt")
        elif self.failures:
            self.armed = True
        return Clock.__call__(self)


def test_an_interrupted_save_with_unreadable_state_names_the_id(
    tmp_path: Path,
) -> None:
    clock = Tearing()

    def seen(kind: ResourceKind, label: str) -> LookupResult[Target]:
        clock.failures.append(KeyboardInterrupt())
        return exact("4242")(kind, label)  # type: ignore[operator]

    site = Site(parent=tmp_path, port=None, instances=[LOST], lookup=Lookup([seen]))
    clock.path = site.bound.root / "active" / DATABASE
    site.access = replace(site.access, clock=clock)
    done = delivered(site, plan_of(site, ASK))
    label = site.instance_orders[0].attempt.label
    assert done.status is Status.INTERRUPTED
    assert f"Instance vast:4242 (label {label}) was not destroyed" in done.detail
    assert "Its ID is not known here" not in done.detail
