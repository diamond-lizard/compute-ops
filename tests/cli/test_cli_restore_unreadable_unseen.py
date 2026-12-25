#!/usr/bin/env python3
# Check the advice over damaged never-seen instances with make pytest.
"""Real backups and damaged rows: a command is named only where it still works."""

from functools import partial
from typing import TYPE_CHECKING

import pytest
from destroy_records import fresh_rental, instance
from destroy_support import site
from restore_preflight_support import active_database, damage
from sighting_restore_support import backup, restore_over

from compute_ops.cli.restore_blocker_text import blocker_lines
from compute_ops.core.recovery.install_results import Refused

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from destroy_support import Site


def _refusal(folder: Path, build: Callable[[Site], object], sql: str) -> str:
    place = site(folder)
    older = backup(place)
    build(place)
    damage(active_database(place.bound.root), sql)
    result = restore_over(folder, place, older)
    assert isinstance(result, Refused)
    assert result.preview is not None
    return "\n".join(blocker_lines(result.preview))


@pytest.mark.parametrize(
    ("sql", "build", "named", "absent"),
    [
        (
            "DELETE FROM instance_terms",
            partial(instance, unseen=True),
            "cannot destroy or forget it",
            ("destroy-instance", "forget --", "adopt"),
        ),
        (
            "DELETE FROM volume_terms",
            partial(fresh_rental, unseen=True),
            "compute-ops destroy-instance vast:9",
            ("cannot destroy or forget it",),
        ),
    ],
    ids=["own-terms", "volume-terms"],
)
def test_an_unseen_instance_is_offered_only_what_works(
    tmp_path: Path,
    sql: str,
    build: Callable[[Site], object],
    named: str,
    absent: tuple[str, ...],
) -> None:
    said = _refusal(tmp_path, build, sql)
    assert "check instance vast:9 in the Vast console" in said
    assert named in said
    assert "preserves this evidence" not in said
    assert [word for word in absent if word in said] == []
