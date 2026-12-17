#!/usr/bin/env python3
# Build synthetic Linux block-device topologies.
"""Model block nodes, buses and partitions without consulting host devices."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path


def block_node(parent: Path, name: str) -> Path:
    """Create a block node with a readable dependency directory."""
    node = parent / name
    (node / "slaves").mkdir(parents=True)
    return node


def device_bus(parent: Path, name: str) -> Path:
    """Add a device ancestor exposing its bus via a subsystem link."""
    child = parent / name
    child.mkdir(parents=True)
    (child / "subsystem").symlink_to(child, target_is_directory=True)
    return child


def usb_partition(controller: Path) -> Path:
    """Model a USB-attached SCSI partition below the selected controller."""
    bus = device_bus(device_bus(controller, "usb"), "scsi")
    partition = block_node(bus, "sda") / "sda1"
    partition.mkdir()
    (partition / "partition").touch()
    return partition
