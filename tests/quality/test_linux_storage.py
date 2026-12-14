#!/usr/bin/env python3
# Exercise synthetic Linux block topologies with make pytest on either platform.
"""A disk filesystem label does not identify what backs its block device."""

from pathlib import Path

import pytest
from linux_storage import local_disk
from storage_probe import Storage, linux_mount


def _node(parent: Path, name: str) -> Path:
    """Create a block node with a readable dependency directory."""
    node = parent / name
    (node / "slaves").mkdir(parents=True)
    return node


def _bus(parent: Path, name: str) -> Path:
    """Add a device ancestor exposing its bus via a subsystem link."""
    child = parent / name
    child.mkdir(parents=True)
    (child / "subsystem").symlink_to(child, target_is_directory=True)
    return child


def _partition(root: Path) -> Path:
    """Model the host's USB-attached SCSI partition without accessing sysfs."""
    bus = _bus(_bus(root / "devices", "usb"), "scsi")
    partition = _node(bus, "sda") / "sda1"
    partition.mkdir()
    (partition / "partition").touch()
    return partition


def test_mount_uses_partition_identity_instead_of_source_name(tmp_path: Path) -> None:
    (tmp_path / "8:1").symlink_to(_partition(tmp_path), target_is_directory=True)
    row = "31 25 8:1 / /data rw - xfs /dev/root rw"
    assert linux_mount(row, tmp_path) == Storage("xfs", persistent=True)
    assert not linux_mount(row.replace("8:1", "8:2"), tmp_path).persistent


@pytest.mark.parametrize("name", ["nbd0", "zram0", "loop1", "vda", "dm-0", "sda"])
def test_virtual_unknown_and_unresolved_devices_fail_closed(
    tmp_path: Path,
    name: str,
) -> None:
    node = _node(tmp_path / "devices", name)
    (tmp_path / "8:1").symlink_to(node, target_is_directory=True)
    row = f"31 25 8:1 / /data rw - ext4 /dev/{name} rw"
    assert not linux_mount(row, tmp_path).persistent


def test_mapper_requires_every_underlying_device_to_be_local(tmp_path: Path) -> None:
    stack = _node(tmp_path / "devices/virtual/block", "dm-0")
    (tmp_path / "253:0").symlink_to(stack, target_is_directory=True)
    (stack / "slaves/sda1").symlink_to(_partition(tmp_path), target_is_directory=True)
    assert local_disk(tmp_path, "253:0")
    volatile = _node(stack.parent, "zram0")
    (stack / "slaves/zram0").symlink_to(volatile, target_is_directory=True)
    assert not local_disk(tmp_path, "253:0")


def test_recursive_mapper_and_missing_dependencies_are_rejected(tmp_path: Path) -> None:
    stack = _node(tmp_path / "devices/virtual/block", "dm-0")
    (tmp_path / "253:0").symlink_to(stack, target_is_directory=True)
    child = stack / "slaves/dm-0"
    child.symlink_to(stack, target_is_directory=True)
    assert not local_disk(tmp_path, "253:0")
    child.unlink()
    child.symlink_to(tmp_path / "missing", target_is_directory=True)
    assert not local_disk(tmp_path, "253:0")


def test_nvme_requires_local_transport(tmp_path: Path) -> None:
    controller = _bus(tmp_path / "devices", "pci") / "nvme0"
    disk = _node(controller, "nvme0n1")
    (tmp_path / "259:0").symlink_to(disk, target_is_directory=True)
    transport = controller / "transport"
    transport.write_bytes(b"tcp\n")
    assert not local_disk(tmp_path, "259:0")
    transport.write_bytes(b"pcie\n")
    assert local_disk(tmp_path, "259:0")
