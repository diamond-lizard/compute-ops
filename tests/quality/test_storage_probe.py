#!/usr/bin/env python3
# Run filesystem classification checks with make pytest on either host platform.
"""Do not assume a writable temporary location implies a disk-backed filesystem."""

import plistlib
from typing import TYPE_CHECKING

import pytest
from storage_probe import Storage, linux_mount, mac_volume

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize(
    ("suffix", "expected"),
    [
        ("xfs /dev/nvme0n1p3 rw", Storage("xfs")),
        ("ext4 /dev/mapper/data rw", Storage("ext4")),
        ("tmpfs tmpfs rw", Storage("tmpfs")),
        ("ext4 /dev/zram0 rw", Storage("ext4")),
        ("xfs /dev/loop1 rw", Storage("xfs")),
        ("overlay overlay rw", Storage("overlay")),
        ("nfs server:/data rw", Storage("nfs")),
        ("", Storage("unknown")),
    ],
)
def test_mount_name_alone_never_proves_persistence(
    tmp_path: Path,
    suffix: str,
    expected: Storage,
) -> None:
    row = f"31 25 8:3 / /data rw shared:2 - {suffix}"
    assert linux_mount(row, tmp_path) == expected


@pytest.mark.parametrize(
    ("bus", "eligible"),
    [("Apple Fabric", True), ("PCI-Express", True), ("Disk Image", False), ("", False)],
)
def test_apfs_needs_recognized_disk_transport(bus: str, *, eligible: bool) -> None:
    data = plistlib.dumps({"FilesystemType": "apfs", "BusProtocol": bus})
    assert mac_volume(data).persistent is eligible


def test_unknown_volume_metadata_cannot_claim_durability() -> None:
    assert not mac_volume(plistlib.dumps({})).persistent
    remote = plistlib.dumps({"FilesystemType": "smbfs", "BusProtocol": "USB"})
    assert not mac_volume(remote).persistent
