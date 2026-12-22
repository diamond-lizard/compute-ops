#!/usr/bin/env python3
# Imported by the rent-instance modules to type the parsed command line.
"""Name the arguments of one rent-instance invocation."""

from typing import TYPE_CHECKING, TypedDict

if TYPE_CHECKING:
    from pathlib import Path


class RentValues(TypedDict):
    """The parsed arguments; an omitted option is None or False."""

    quote: tuple[str, str]
    gpu_count: int | None
    min_gpu_ram_gb: float | None
    disk_gb: int | None
    image: str | None
    volume: tuple[str, str] | None
    create_volume: bool
    new_volume_gb: int | None
    volume_offer: tuple[str, str] | None
    mount_path: str | None
    yes: bool
    config_file: Path | None
