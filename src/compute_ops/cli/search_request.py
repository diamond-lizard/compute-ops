#!/usr/bin/env python3
# Imported by compute_ops.cli.search_run to interpret the parsed flags.
"""Separate what the command line supplied from what the config may supply."""

from typing import TYPE_CHECKING

import click

from compute_ops.core.native_ids import NativeIdError, native_number

if TYPE_CHECKING:
    from compute_ops.cli.search_values import SearchValues
    from compute_ops.providers.base.identity import ResourceId


def overrides(values: SearchValues) -> dict[str, object]:
    """Return the config keys that flags override, only those supplied."""
    candidates = {
        "gpu_count": values["gpu_count"],
        "min_gpu_ram_gb": values["min_gpu_ram_gb"],
        "disk_gb": values["disk_gb"],
        "gpu_model": values["gpu_model"],
        "new_volume_gb": values["new_volume_gb"],
    }
    return {key: value for key, value in candidates.items() if value is not None}


def supplied_flags(values: SearchValues) -> frozenset[str]:
    """Name the flags on the command line, to tell usage errors from config ones."""
    flags = {f"--{key.replace('_', '-')}" for key in overrides(values)}
    flags |= {"--provider", "--filter"}
    if values["volume"] is not None:
        flags.add("--volume")
    if values["volume_offers"]:
        flags.add("--volume-offers")
    return frozenset(flags)


def require_volume_id(ref: ResourceId) -> None:
    """Refuse an ID Vast cannot hold before any credential or network use."""
    try:
        valid = native_number(ref.native_id) > 0
    except NativeIdError:
        valid = False
    if not valid:
        message = "expected a positive Vast volume ID"
        raise click.BadParameter(message, param_hint="--volume")
