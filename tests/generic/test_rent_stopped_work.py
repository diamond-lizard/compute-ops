#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_rent_stopped_work.py
"""An error in earlier work names what it stopped at and what was finished."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import pytest
from create_attempt_support import Lookup
from destroy_resume_support import INSTANCE, VOLUME, KindPort, strand
from destroy_support import site_from_bound
from port_support import at
from rent_preview_support import Scene, preview
from rental_later_recovery_support import interrupted, rows
from stopped_work_support import CHECK, FULL, noted

from compute_ops.core.state.deletion_types import Presence

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site

    from compute_ops.core.deletion_port import Target
    from compute_ops.providers.base.identity import ResourceKind

pytest_plugins = ("installed_fixtures",)


@dataclass(slots=True)
class FailingVolumes(KindPort):
    """Raise ``failure`` at every volume read; instances answer from the script."""

    failure: BaseException = field(default_factory=lambda: OSError(FULL))

    def observe(self, target: Target, *, inventory: bool = False) -> Presence:
        """Fail once a volume is read."""
        if target.kind is VOLUME:
            self.calls.append(("failed", target.kind.value, target.identity.native_id))
            raise self.failure
        return KindPort.observe(self, target, inventory=inventory)


@pytest.mark.parametrize("kind", [OSError, KeyboardInterrupt])
def test_a_failed_recheck_names_the_rental_and_keeps_earlier_deletions(
    tmp_path: Path, kind: type[BaseException]
) -> None:
    bound = interrupted(tmp_path, "instance")
    ((op, attempt, label),) = rows(
        bound, "SELECT op_id, attempt_id, label FROM attempt WHERE kind = 'instance'"
    )
    place = site_from_bound(bound)
    strand(place, at("9", INSTANCE))
    scene = Scene(place.access, bound.account, port=KindPort([Presence.ABSENT]))

    def broken(_kind: ResourceKind, _label: str) -> None:
        raise kind(FULL)

    scene.lookup = Lookup([broken])  # type: ignore[list-item]
    with pytest.raises(kind, match=FULL) as caught:
        preview(scene)
    said = noted(caught.value)
    assert f"The recheck of earlier rental {op} did not finish" in said
    assert CHECK in said
    assert f"instance creation of attempt {attempt}, label {label}" in said
    assert "destroy-volume vast:0011" in said
    assert "Earlier deletion: " in said
    assert scene.lookup.calls == [(INSTANCE, label)]
    assert (scene.market.calls, scene.listing.reads) == (["access"], 0)


@pytest.mark.parametrize("kind", [OSError, KeyboardInterrupt])
def test_a_failed_deletion_is_named_with_those_already_finished(
    installed_site: Site, kind: type[BaseException]
) -> None:
    strand(installed_site, at("9", INSTANCE))
    strand(installed_site, at("11", VOLUME))
    port = FailingVolumes([Presence.ABSENT], failure=kind(FULL))
    scene = Scene(installed_site.access, installed_site.bound.account, port=port)
    with pytest.raises(kind, match=FULL) as caught:
        preview(scene)
    said = noted(caught.value)
    assert "Resumed deletion of volume vast:11 did not finish" in said
    assert CHECK in said
    assert "Earlier deletion: " in said
    assert "vast:9" in said
    assert port.calls[-1] == ("failed", "volume", "11")
    assert port.sends == []
    assert scene.market.calls == ["access"]
