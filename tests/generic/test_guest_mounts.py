#!/usr/bin/env python3
# Verify exact mount decoding from the guest's table with make pytest.
"""Tests for reading exact mounts out of the guest's own table of mounts."""

import pytest
from mountinfo_rows import SAMPLE, mount, row

from compute_ops.core.guest_mounts import observe_mount
from compute_ops.providers.base.provider_observation import (
    CompleteNegative,
    Inconclusive,
)


def test_the_mounted_directory_is_decoded_as_the_root() -> None:
    table = row("/dev/vdb1", "/volume", "/a\\040b/V.5/_data")
    seen = mount("/volume", "/dev/vdb1", "/a b/V.5/_data")
    assert observe_mount(table, "/volume") == seen


def test_an_escaped_hash_in_a_source_does_not_spoil_the_table() -> None:
    table = SAMPLE + row("//host/a\\043b\\134043", "/share")
    assert observe_mount(table, "/share") == mount("/share", "//host/a#b\\043")
    assert observe_mount(table, "/volume") == mount("/volume", "/dev/vdb1")


@pytest.mark.parametrize(
    ("path", "source"),
    [
        ("/volume", "/dev/vdb1"),
        ("/mnt/a b", "/dev/vdb2"),
        ("/data/tab\tx", "/dev/vdb3"),
        ("/data/line\nx", "/dev/vdb4"),
        ("/data/back\\slash", "/dev/vdb5"),
        ("/disk", "/dev/disk one"),
    ],
)
def test_a_mount_point_is_decoded_with_its_source(path: str, source: str) -> None:
    assert observe_mount(SAMPLE, path) == mount(path, source)


@pytest.mark.parametrize(
    "path", ["/vol", "/volume/data", "/mnt/a", "/mnt/a\\040b", "/mnt", "volume", "/"]
)
def test_similar_paths_are_a_complete_negative_not_a_mount(path: str) -> None:
    assert observe_mount(SAMPLE, path) == CompleteNegative()


@pytest.mark.parametrize(
    "path", ["/volume/", "//volume", "/./volume", "/mnt//../volume", "/volume\0"]
)
def test_the_requested_path_is_compared_as_spelled_never_normalised(path: str) -> None:
    assert observe_mount(SAMPLE, path) == CompleteNegative()


@pytest.mark.parametrize(
    "table",
    [
        "",
        "\n",
        "/dev/vdb1 /volume ext4 rw 0 0\n",
        "36 25 8:1 / /volume rw ext4 /dev/vdb1 rw\n",
        "36 25 8:1 / /volume rw - ext4 /dev/vdb1\n",
        "36 25 8:1 / /volume rw - ext4 /dev/vdb1 rw extra\n",
        "36 x 8:1 / /volume rw - ext4 /dev/vdb1 rw\n",
        "36 25 81 / /volume rw - ext4 /dev/vdb1 rw\n",
        row("/dev/vdb1", "/volume") + "\n",
        row("/dev/vdb1", "/volume").replace("\n", "\r\n"),
        row("/dev/vdb1", "/volume\\041"),
        row("/dev/vdb1", "/volume\\043"),
        row("/dev/vdb1", "/volume\\"),
        row("/dev/v\tdb", "/volume"),
        row("/dev/vdb1", "/volume", "/a\\041"),
        row("/dev/vdb1", "volume"),
        row("/dev/vdb1", " /volume"),
        SAMPLE + "garbage\n",
    ],
)
def test_malformed_output_never_claims_a_mount(table: str) -> None:
    assert observe_mount(table, "/volume") == Inconclusive.FAILED_READ


@pytest.mark.parametrize(
    "point",
    ["/mnt//a", "/mnt/./a", "/mnt/a/", "//mnt/a", "/mnt/../a", "/mnt/a\0", "/mnt/a\tb"],
)
def test_a_noncanonical_point_cannot_manufacture_a_match(point: str) -> None:
    table = row("/dev/vdb1", point)
    assert observe_mount(table, "/mnt/a") == Inconclusive.FAILED_READ
    assert observe_mount(table, point) == Inconclusive.FAILED_READ


def test_stacked_mounts_at_one_path_are_ambiguous() -> None:
    table = SAMPLE + row("/dev/vdc1", "/volume")
    assert observe_mount(table, "/volume") == Inconclusive.AMBIGUOUS_MATCH
    assert observe_mount(table, "/disk") == mount("/disk", "/dev/disk one")
