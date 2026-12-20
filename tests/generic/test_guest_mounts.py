#!/usr/bin/env python3
# Verify exact mount decoding from the guest's table with make pytest.
"""Tests for reading exact mounts out of the guest's own table of mounts."""

from pathlib import PurePosixPath

import pytest

from compute_ops.core.guest_mounts import observe_mount
from compute_ops.providers.base.provider_inventory import GuestMount
from compute_ops.providers.base.provider_observation import (
    CompleteNegative,
    ExactMatch,
    Inconclusive,
)

SAMPLE = (
    "overlay /root overlay rw,relatime 0 0\n"
    "/dev/vdb1 /volume ext4 rw 0 0\n"
    "/dev/vdb2 /mnt/a\\040b ext4 rw 0 0\n"
    "/dev/vdb3 /data/tab\\011x ext4 rw 0 0\n"
    "/dev/vdb4 /data/line\\012x ext4 rw 0 0\n"
    "/dev/vdb5 /data/back\\134slash ext4 rw 0 0\n"
    "/dev/disk\\040one /disk ext4 rw 0 0\n"
)


def mount(path: str, source: str) -> ExactMatch[GuestMount]:
    """Return the exact observation of one decoded mount."""
    return ExactMatch(GuestMount(path=PurePosixPath(path), source=source))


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
        "/dev/vdb1 /volume ext4 rw 0\n",
        "/dev/vdb1 /volume ext4 rw 0 0 extra\n",
        "/dev/vdb1 /volume ext4 rw 0 0\n\n",
        "/dev/vdb1 /volume ext4 rw x 0\n",
        "/dev/vdb1 /volume ext4 rw 0 0\r\n",
        "/dev/vdb1 /volume\\041 ext4 rw 0 0\n",
        "/dev/vdb1 /volume\\043 ext4 rw 0 0\n",
        "/dev/vdb1 /volume\\ ext4 rw 0 0\n",
        "/dev/v\tdb /volume ext4 rw 0 0\n",
        "/dev/vdb1 volume ext4 rw 0 0\n",
        "/dev/vdb1  /volume ext4 rw 0 0\n",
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
    table = f"/dev/vdb1 {point} ext4 rw 0 0\n"
    assert observe_mount(table, "/mnt/a") == Inconclusive.FAILED_READ
    assert observe_mount(table, point) == Inconclusive.FAILED_READ


def test_stacked_mounts_at_one_path_are_ambiguous() -> None:
    table = SAMPLE + "/dev/vdc1 /volume xfs rw 0 0\n"
    assert observe_mount(table, "/volume") == Inconclusive.AMBIGUOUS_MATCH
    assert observe_mount(table, "/disk") == mount("/disk", "/dev/disk one")
