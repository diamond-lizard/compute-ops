#!/usr/bin/env python3
# Resolve Linux mount device numbers for make check-persistent.
"""Require recognized local disks beneath partitions and supported block stacks."""

import re
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from pathlib import Path

_MAX_DEPTH: Final = 16


def local_disk(devices: Path, number: str) -> bool:
    """Resolve the kernel major:minor link, never the mount's displayed source."""
    if not re.fullmatch(r"[0-9]+:[0-9]+", number):
        return False
    try:
        return _backed(devices / number, frozenset())
    except OSError, UnicodeError:
        return False


def _backed(link: Path, ancestors: frozenset[Path]) -> bool:
    """Follow only known stack types and require evidence for every dependency."""
    node = link.resolve(strict=True)
    if node in ancestors or len(ancestors) >= _MAX_DEPTH:
        return False
    visited = ancestors | {node}
    if (node / "partition").is_file():
        return _backed(node.parent, visited)
    children = list((node / "slaves").iterdir())
    if re.fullmatch(r"dm-[0-9]+|md[0-9]+", node.name):
        return bool(children) and all(_backed(child, visited) for child in children)
    if children or "virtual" in node.parts:
        return False
    return _local_transport(node)


def _local_transport(node: Path) -> bool:
    """Match disk family and transport; a PCI ancestor alone can also mean network."""
    if re.fullmatch(r"nvme[0-9]+n[0-9]+", node.name):
        transport = (node.parent / "transport").read_text(encoding="ascii").strip()
        return transport == "pcie" and "pci" in _buses(node)
    if re.fullmatch(r"sd[a-z]+", node.name):
        buses = _buses(node)
        return "scsi" in buses and not buses.isdisjoint({"usb", "ata_port", "ata_link"})
    if re.fullmatch(r"mmcblk[0-9]+", node.name):
        return "mmc" in _buses(node)
    return False


def _buses(node: Path) -> set[str]:
    """Use subsystem links on the actual device ancestry, not device aliases."""
    buses: set[str] = set()
    for parent in node.parents:
        if parent.name == "devices":
            break
        # USB/IP exposes ordinary USB and SCSI buses below a virtual controller.
        if parent.name == "vhci_hcd" or parent.name.startswith("vhci_hcd."):
            return set()
        subsystem = parent / "subsystem"
        if subsystem.is_symlink():
            buses.add(subsystem.resolve(strict=True).name)
    return buses
