#!/usr/bin/env python3
# Exercise synthetic Linux block topologies with make pytest on either platform.
"""A disk filesystem label does not identify what backs its block device."""

from typing import TYPE_CHECKING

import pytest
from linux_block_fixtures import block_node, device_bus, usb_partition
from linux_storage import local_disk
from storage_probe import Storage, linux_mount

if TYPE_CHECKING:
    from pathlib import Path


def test_mount_uses_partition_identity_instead_of_source_name(tmp_path: Path) -> None:
    pci = device_bus(tmp_path / "devices", "pci")
    (tmp_path / "8:1").symlink_to(usb_partition(pci), target_is_directory=True)
    row = "31 25 8:1 / /data rw - xfs /dev/root rw"
    assert linux_mount(row, tmp_path) == Storage("xfs", persistent=True)
    assert not linux_mount(row.replace("8:1", "8:2"), tmp_path).persistent


@pytest.mark.parametrize(
    ("controller", "local"),
    [("xhci-hcd.0", True), ("vhci_hcd.0", False), ("vhci_hcd", False)],
)
def test_platform_usb_controller_locality(
    tmp_path: Path, controller: str, *, local: bool
) -> None:
    platform = device_bus(tmp_path / "devices", "platform")
    partition = usb_partition(platform / controller)
    (tmp_path / "8:1").symlink_to(partition, target_is_directory=True)
    assert local_disk(tmp_path, "8:1") is local


@pytest.mark.parametrize("name", ["nbd0", "zram0", "loop1", "vda", "dm-0", "sda"])
def test_virtual_unknown_and_unresolved_devices_fail_closed(
    tmp_path: Path,
    name: str,
) -> None:
    node = block_node(tmp_path / "devices", name)
    (tmp_path / "8:1").symlink_to(node, target_is_directory=True)
    row = f"31 25 8:1 / /data rw - ext4 /dev/{name} rw"
    assert not linux_mount(row, tmp_path).persistent


def test_mapper_requires_every_underlying_device_to_be_local(tmp_path: Path) -> None:
    stack = block_node(tmp_path / "devices/virtual/block", "dm-0")
    (tmp_path / "253:0").symlink_to(stack, target_is_directory=True)
    pci = device_bus(tmp_path / "devices", "pci")
    (stack / "slaves/sda1").symlink_to(usb_partition(pci), target_is_directory=True)
    assert local_disk(tmp_path, "253:0")
    volatile = block_node(stack.parent, "zram0")
    (stack / "slaves/zram0").symlink_to(volatile, target_is_directory=True)
    assert not local_disk(tmp_path, "253:0")


def test_recursive_mapper_and_missing_dependencies_are_rejected(tmp_path: Path) -> None:
    stack = block_node(tmp_path / "devices/virtual/block", "dm-0")
    (tmp_path / "253:0").symlink_to(stack, target_is_directory=True)
    child = stack / "slaves/dm-0"
    child.symlink_to(stack, target_is_directory=True)
    assert not local_disk(tmp_path, "253:0")
    child.unlink()
    child.symlink_to(tmp_path / "missing", target_is_directory=True)
    assert not local_disk(tmp_path, "253:0")


def test_nvme_requires_local_transport(tmp_path: Path) -> None:
    controller = device_bus(tmp_path / "devices", "pci") / "nvme0"
    disk = block_node(controller, "nvme0n1")
    (tmp_path / "259:0").symlink_to(disk, target_is_directory=True)
    transport = controller / "transport"
    transport.write_bytes(b"tcp\n")
    assert not local_disk(tmp_path, "259:0")
    transport.write_bytes(b"pcie\n")
    assert local_disk(tmp_path, "259:0")
