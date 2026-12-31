#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_adoption_listed_size.py
"""The preview shows the size bought, then the size listed now, from the live read."""

from typing import TYPE_CHECKING

import pytest
from adoption_fixtures import Operator, named, run
from adoption_recovery_support import restored_unresolved
from adoption_support import LABEL, FakePort
from attempt_support import VOLUME
from destroy_support import site

from compute_ops.core.state.terms import VolumeTerms
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

DISK = ResourceKind.VOLUME
BOUGHT = VOLUME.terms.requested_gb if isinstance(VOLUME.terms, VolumeTerms) else 0
LISTED = "  Listed by Vast now: size "


def preview(operator: Operator) -> list[str]:
    """Return the lines shown to the operator."""
    return operator.shown.getvalue().splitlines()


@pytest.mark.parametrize("listed", [BOUGHT + 4, BOUGHT - 4])
def test_a_different_listed_size_is_warned_about_with_both_sizes(
    tmp_path: Path, listed: int
) -> None:
    place, attempt = restored_unresolved(tmp_path, DISK)
    port = FakePort({(DISK, "11"): attempt.label}, sizes={(DISK, "11"): listed})
    operator = Operator()
    run(place, port, named(DISK, "11"), operator.confirmation())
    lines = preview(operator)
    here = next(i for i, x in enumerate(lines) if "Accepted terms:" in x)
    assert f"size bought {BOUGHT} GiB" in lines[here]
    assert lines[here + 1] == f"{LISTED}{listed} GiB"
    assert lines[here + 2] == (
        f"  Warning: Vast lists this volume with {listed} GiB now, "
        f"not the {BOUGHT} GiB bought"
    )


@pytest.mark.parametrize("listed", [BOUGHT, None])
def test_an_equal_or_unknown_listed_size_adds_no_warning(
    tmp_path: Path, listed: int | None
) -> None:
    place, attempt = restored_unresolved(tmp_path, DISK)
    sizes: dict[tuple[ResourceKind, str], int] = {}
    if listed is not None:
        sizes[DISK, "11"] = listed
    port = FakePort({(DISK, "11"): attempt.label}, sizes=sizes)
    operator = Operator()
    run(place, port, named(DISK, "11"), operator.confirmation())
    shown = "unknown" if listed is None else f"{listed} GiB"
    assert f"{LISTED}{shown}" in preview(operator)
    assert not any("Warning:" in x for x in preview(operator))


def test_a_manual_adoption_shows_the_listed_size_without_a_warning(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    port = FakePort({(DISK, "11"): LABEL}, sizes={(DISK, "11"): BOUGHT + 4})
    operator = Operator()
    run(place, port, named(DISK, "11"), operator.confirmation())
    assert f"{LISTED}{BOUGHT + 4} GiB" in preview(operator)
    assert not any("Warning:" in x for x in preview(operator))


def test_an_instance_preview_has_no_listed_size_line(tmp_path: Path) -> None:
    host = ResourceKind.INSTANCE
    place = site(tmp_path)
    operator = Operator()
    port = FakePort({(host, "9"): LABEL})
    run(place, port, named(host, "9"), operator.confirmation())
    assert not any(LISTED in x for x in preview(operator))
