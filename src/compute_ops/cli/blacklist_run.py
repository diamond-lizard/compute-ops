#!/usr/bin/env python3
# Imported by compute_ops.cli.blacklist once arguments have been parsed.
"""Run the blacklist commands through the library's three functions."""

from typing import TYPE_CHECKING

import click

from compute_ops.cli.blacklist_host import live_host, reported, state_root
from compute_ops.cli.blacklist_text import as_document, as_table, entry_lines, named
from compute_ops.config.read_access import require_read_provider
from compute_ops.maintenance import (
    Machine,
    blacklist_machine,
    read_blacklist,
    unblacklist_machine,
)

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
        root = state_root(host, config_file)
        done = blacklist_machine(root, Machine(*asked), host.clock, reason)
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
