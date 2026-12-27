#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_setup_state.py
"""The state directory line passes without creating or changing anything."""

from typing import TYPE_CHECKING

import pytest
from cli_ancestor_support import search_only
from cli_setup_state_support import (
    ABSENT,
    CONFIRM,
    EXISTING,
    absent_line,
    checked,
    tree,
    written,
)
from state_fixtures import bind

from compute_ops.core.state.snapshots import local_evidence

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize("parts", [("state",), ("a", "b", "state")])
def test_an_absent_area_passes_and_stays_absent(
    tmp_path: Path, parts: tuple[str, ...]
) -> None:
    root = tmp_path.joinpath(*parts)
    config = written(tmp_path, str(root))
    before = tree(tmp_path)
    done, line = checked(config)
    assert (done.exit_code, done.stderr) == (0, "")
    assert line == absent_line(str(root), root)
    assert tree(tmp_path) == before
    assert not (tmp_path / parts[0]).exists()


@pytest.mark.parametrize("bound", [False, True], ids=["absent", "existing"])
def test_a_link_to_the_area_is_named_with_the_real_path(
    tmp_path: Path, *, bound: bool
) -> None:
    disk = tmp_path / "disk"
    disk.mkdir()
    (tmp_path / "link").symlink_to(disk)
    root, spelled = disk / "state", tmp_path / "link" / "state"
    if bound:
        bind(disk)
    done, line = checked(written(tmp_path, str(spelled)))
    place = f"{root} (state_dir names {spelled}, which leads there through a link)"
    assert done.exit_code == 0
    expected = f"ok: state directory: {place}: {EXISTING}"
    assert line == (expected if bound else absent_line(place, root))
    assert root.exists() is bound


def test_a_doubled_leading_slash_is_no_link(tmp_path: Path) -> None:
    root = tmp_path / "state"
    done, line = checked(written(tmp_path, f"/{root}"))
    assert done.exit_code == 0
    assert line == absent_line(str(root), root)


def test_an_unreadable_parent_still_passes_and_announces_a_question(
    tmp_path: Path,
) -> None:
    outer = tmp_path / "outer"
    (outer / "home").mkdir(parents=True)
    root = outer / "home" / "state"
    with search_only(outer):
        done, line = checked(written(tmp_path, str(root)))
    assert done.exit_code == 0
    assert line == f"ok: state directory: {root}: {ABSENT}{CONFIRM}"
    assert not root.exists()


def test_existing_records_pass_and_are_left_as_they_were(tmp_path: Path) -> None:
    root = bind(tmp_path).root
    # An ordinary read first, so that any SQLite companion file already exists.
    local_evidence(root)
    config = written(tmp_path, str(root))
    before = tree(tmp_path)
    done, line = checked(config)
    assert (done.exit_code, done.stderr) == (0, "")
    assert line == f"ok: state directory: {root}: {EXISTING}"
    assert tree(tmp_path) == before
