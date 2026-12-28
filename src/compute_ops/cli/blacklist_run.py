#!/usr/bin/env python3
# Imported by compute_ops.cli.blacklist once arguments have been parsed.
"""Run the blacklist commands through the library's functions."""

from typing import TYPE_CHECKING

import click

from compute_ops.cli.blacklist_first_use import add_to_new_state
from compute_ops.cli.blacklist_host import (
    leads_to,
    live_host,
    reported,
    selected_inputs,
    state_root,
)
from compute_ops.cli.blacklist_text import as_document, as_table, entry_lines, named
from compute_ops.config.local_inputs import local_state_dir
from compute_ops.config.read_access import require_read_provider
from compute_ops.maintenance import (
    Machine,
    blacklist_machine,
    read_blacklist,
    unblacklist_machine,
)
from compute_ops.types import NoRecordsError

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops.cli.blacklist_host import Host


def run_add(
    make_host: Callable[[], Host] | None,
    config_file: Path | None,
    asked: tuple[str, int],
    reason: str | None,
) -> None:
    """Add the machine and show what is stored, or the entry it already had."""
    with reported():
        require_read_provider(asked[0])
        host = (make_host or live_host)()
        inputs = selected_inputs(host, config_file)
        configured = local_state_dir(inputs)
        root = leads_to(configured)
        machine = Machine(*asked)
        try:
            done = blacklist_machine(root, machine, host.clock, reason)
        except NoRecordsError:
            place, wanted = (configured, root), (machine, reason)
            done = add_to_new_state(host.actions, inputs, place, wanted, host.clock)
    click.echo(entry_lines(done))


def run_remove(
    make_host: Callable[[], Host] | None,
    config_file: Path | None,
    asked: tuple[str, int],
) -> None:
    """Remove the machine's entry; a machine that is not listed exits 1."""
    with reported():
        require_read_provider(asked[0])
        machine = Machine(*asked)
        root = state_root((make_host or live_host)(), config_file)
        removed = unblacklist_machine(root, machine)
    if not removed:
        message = f"{named(machine)} is not on the blacklist; nothing was changed."
        raise click.ClickException(message)
    click.echo(f"Removed {named(machine)} from the blacklist.")


def run_list(
    make_host: Callable[[], Host] | None,
    config_file: Path | None,
    filters: tuple[int | None, str | None],
    *,
    as_json: bool,
) -> None:
    """Print the entries that fit, as a table or as one JSON document."""
    machine_id, text = filters
    with reported():
        root = state_root((make_host or live_host)(), config_file)
        found = read_blacklist(root, machine_id=machine_id, text=text)
    if as_json:
        click.echo(as_document(found))
        return
    filtered = machine_id is not None or text is not None
    click.echo(as_table(found, root, filtered=filtered))
