#!/usr/bin/env python3
# Imported by compute_ops.cli.rent_run to reject bad usage before any input is read.
"""Separate what the command line selected from what the config may supply."""

from typing import TYPE_CHECKING

import click

from compute_ops.config.effective_values import EffectiveSettingError, Inputs
from compute_ops.config.rent_selection import RentRequest, validate_rent_selection
from compute_ops.core.native_ids import NativeIdError, native_number
from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    from compute_ops.cli.rent_values import RentValues

PROVIDER = "vast"


def overrides(values: RentValues) -> dict[str, object]:
    """Return the config keys that flags override, only those supplied."""
    candidates = {
        "gpu_count": values["gpu_count"],
        "min_gpu_ram_gb": values["min_gpu_ram_gb"],
        "disk_gb": values["disk_gb"],
        "image": values["image"],
        "new_volume_gb": values["new_volume_gb"],
        "mount_path": values["mount_path"],
    }
    return {key: value for key, value in candidates.items() if value is not None}


def supplied_flags(values: RentValues) -> frozenset[str]:
    """Name the flags on the command line, to tell usage errors from config ones."""
    return frozenset(f"--{key.replace('_', '-')}" for key in overrides(values))


def _require_number(ref: ResourceId | None, hint: str) -> None:
    if ref is None:
        return
    try:
        valid = native_number(ref.native_id) > 0
    except NativeIdError:
        valid = False
    if not valid:
        message = "expected a positive Vast number"
        raise click.BadParameter(message, param_hint=hint)


def _ref(pair: tuple[str, str] | None) -> ResourceId | None:
    return None if pair is None else ResourceId(*pair)


def selectors(values: RentValues) -> RentRequest:
    """Return the explicit selectors, or raise a usage error; nothing is read."""
    offer = ResourceId(*values["quote"])
    if offer.provider != PROVIDER:
        message = "only vast instance quotes can be rented"
        raise click.BadParameter(message, param_hint="QUOTE")
    volume, capacity = _ref(values["volume"]), _ref(values["volume_offer"])
    request = RentRequest(offer, volume, values["create_volume"], capacity)
    try:
        validate_rent_selection(Inputs({}, overrides(values)), request)
    except EffectiveSettingError as error:
        raise click.UsageError(str(error)) from None
    _require_number(offer, "QUOTE")
    _require_number(volume, "--volume")
    _require_number(capacity, "--volume-offer")
    return request
