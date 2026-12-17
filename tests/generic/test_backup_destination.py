#!/usr/bin/env python3
# Check explicit backup destinations against live state and symlinked routes.
"""Refusals leave both the destination tree and the installation untouched."""

import os
from typing import TYPE_CHECKING

import pytest
from backup_destination_support import listing, make_root, opened, outside, refused

if TYPE_CHECKING:
    from pathlib import Path


def test_new_name_in_outside_parent_borrows_a_pinned_fd(tmp_path: Path) -> None:
    root = make_root(tmp_path)
    out = outside(tmp_path)
    before = listing(tmp_path)
    with opened(root, out / "b") as dest:
        assert (dest.final, dest.default, dest.parent.path) == ("b", False, out)
        fd = dest.parent.fd
        assert os.fstat(fd).st_ino == out.stat().st_ino
    with pytest.raises(OSError, match="Bad file descriptor"):
        os.fstat(fd)
    assert listing(tmp_path) == before


@pytest.mark.parametrize(
    ("parts", "match"),
    [
        (("active", "x"), "overlaps"),
        (("active", "known-hosts", "x"), "overlaps"),
        (("active", "operations", "x"), "overlaps"),
        (("x",), "private backups"),
        (("backups", "x"), "real directory"),
        (("active", "missing", "x"), "real directory"),
    ],
)
def test_live_and_missing_parents_are_refused(
    tmp_path: Path, parts: tuple[str, ...], match: str
) -> None:
    root = make_root(tmp_path)
    refused(tmp_path, root, root.joinpath(*parts), match)


@pytest.mark.parametrize("kind", ["live", "unrelated"])
def test_symlink_in_route_is_refused(tmp_path: Path, kind: str) -> None:
    root = make_root(tmp_path)
    link = tmp_path / "link"
    link.symlink_to(root / "active" if kind == "live" else outside(tmp_path))
    refused(tmp_path, root, link / "x", "without symlinks")


def test_dotdot_and_non_directory_parents_are_refused(tmp_path: Path) -> None:
    root = make_root(tmp_path)
    out = outside(tmp_path)
    (out / "file").write_text("data")
    refused(tmp_path, root, out / ".." / "state" / "active" / "x", "'..'")
    refused(tmp_path, root, out / "file" / "x", "real directory")
