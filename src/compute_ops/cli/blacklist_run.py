#!/usr/bin/env python3
# Imported by compute_ops.cli.blacklist once arguments have been parsed.
"""Run the blacklist commands through the library's functions."""

from typing import TYPE_CHECKING

import click

from compute_ops.cli.blacklist_change_text import (
    addition_lines,
    none_listed,
    removal_lines,
)
from compute_ops.cli.blacklist_first_use import add_to_new_state
from compute_ops.cli.blacklist_host import (
    leads_to,
    live_host,
    reported,
    selected_inputs,
    state_root,
)
from compute_ops.cli.blacklist_text import as_document, as_table
from compute_ops.config.local_inputs import local_state_dir
from compute_ops.config.read_access import require_read_provider
from compute_ops.maintenance import (
    blacklist_machines,
    read_blacklist,
    unblacklist_machines,
)
from compute_ops.types import NoRecordsError

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops.cli.blacklist_host import Host
    from compute_ops.maintenance import MachineIds


def run_add(
    make_host: Callable[[], Host] | None,
    config_file: Path | None,
    asked: tuple[str, MachineIds],
    reason: str | None,
) -> None:
    """Add the machines and say what was added and what was there before."""
    provider, machine_ids = asked
    with reported():
        require_read_provider(provider)
        host = (make_host or live_host)()
        inputs = selected_inputs(host, config_file)
        configured = local_state_dir(inputs)
        root = leads_to(configured)
        try:
            done = blacklist_machines(root, provider, machine_ids, host.clock, reason)
        except NoRecordsError:
            place, wanted = (configured, root), (provider, machine_ids, reason)
            done = add_to_new_state(host.actions, inputs, place, wanted, host.clock)
    click.echo(addition_lines(done))


def run_remove(
    make_host: Callable[[], Host] | None,
    config_file: Path | None,
    asked: tuple[str, MachineIds],
) -> None:
    """Remove the machines' entries; exit 1 where none of them was listed."""
    provider, machine_ids = asked
    with reported():
        require_read_provider(provider)
        root = state_root((make_host or live_host)(), config_file)
        removed = unblacklist_machines(root, provider, machine_ids)
    if not removed:
        raise click.ClickException(none_listed(provider, machine_ids))
    click.echo(removal_lines(provider, machine_ids, removed))


def run_list(
    make_host: Callable[[], Host] | None,
    config_file: Path | None,
    filters: tuple[MachineIds | None, str | None],
    *,
    as_json: bool,
) -> None:
    """Print the entries that fit, as a table or as one JSON document."""
    machine_ids, text = filters
    with reported():
        root = state_root((make_host or live_host)(), config_file)
        found = read_blacklist(root, machine_ids=machine_ids, text=text)
    if as_json:
        click.echo(as_document(found))
        return
    filtered = machine_ids is not None or text is not None
    click.echo(as_table(found, root, filtered=filtered))
