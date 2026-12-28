#!/usr/bin/env python3
# Imported by compute_ops.cli.search once the command line has been parsed.
"""Resolve and validate every input before opening one read-only market."""

from typing import TYPE_CHECKING

import click

from compute_ops.cli.marketplace import live_host, read_inputs
from compute_ops.cli.marketplace_errors import refusals
from compute_ops.cli.search_blacklist import screened
from compute_ops.cli.search_listing import render
from compute_ops.cli.search_modes import find_offers
from compute_ops.cli.search_request import (
    overrides,
    require_volume_id,
    supplied_flags,
)
from compute_ops.config.search_inputs import InstanceSearch, resolve_search
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.vast.host_verification import verification_warnings
from compute_ops.providers.vast.setup_provider_probe import open_vast_setup

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.cli.marketplace import Host
    from compute_ops.cli.search_values import SearchValues


def run_search(host: Callable[[], Host] | None, values: SearchValues) -> str:
    """Return the finished output of one search, or raise a Click error.

    The configuration file, then the credential and the network are read, each
    only after everything before it has been accepted. The blacklist is read
    last, and only warned about where it cannot be.
    """
    ref = None if values["volume"] is None else ResourceId(*values["volume"])
    with refusals(supplied_flags(values)):
        machine = (host or live_host)()
        inputs = read_inputs(machine, values["config_file"], overrides(values))
        found = resolve_search(
            inputs,
            provider=values["provider"],
            capacity=values["volume_offers"],
            filters=values["filters"],
            volume=ref,
        )
        if ref is not None:
            require_volume_id(ref)
        with open_vast_setup(machine.services, found.access) as market:
            listing = find_offers(market, found, values["filters"])
    listing = screened(listing, inputs, show=values["show_blacklisted"])
    if listing.problem is not None:
        click.echo(
            f"Warning: the machine blacklist was not applied: {listing.problem}. "
            "Every offer is shown; rent-instance will refuse while the blacklist "
            "cannot be read.",
            err=True,
        )
    if isinstance(found, InstanceSearch):
        asked = found.filters.verified
        for warning in verification_warnings(listing.extras, wanted=asked):
            click.echo(warning, err=True)
    return render(listing, as_json=values["as_json"])
