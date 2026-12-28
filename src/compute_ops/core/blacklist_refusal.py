#!/usr/bin/env python3
# Imported by rental selection and admission to refuse a blacklisted machine.
"""The whole list is read, and whatever cannot be checked refuses the rental."""

import sqlite3
from typing import TYPE_CHECKING

from compute_ops.core.clock import moment
from compute_ops.core.quote_machine import quote_machine
from compute_ops.core.rental_selection_types import Refusal, refuse
from compute_ops.core.reports.report_text import line_safe
from compute_ops.core.state.blacklist_reads import blacklist
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.blacklist_types import BlacklistEntry, Machine
    from compute_ops.providers.base.provider_quotes import Quote


def _entries(db: sqlite3.Connection) -> tuple[BlacklistEntry, ...]:
    try:
        return blacklist(db)
    except (StateError, sqlite3.Error) as error:
        text = (
            "renting is refused because the machine blacklist cannot be read: "
            f"{line_safe(error)}. No instance was created."
        )
        refuse(Refusal.BLACKLIST, text)


def blacklist_run(command: str, action: str, machine: Machine) -> str:
    """Word how to ``add`` or ``remove`` this machine's entry, ending a sentence."""
    provider, number = line_safe(machine.provider), machine.machine_id
    return (
        f"run `{command} blacklist {action} --provider {provider} {number}` with "
        "the same --config-file, if you used one."
    )


def require_unlisted(db: sqlite3.Connection, offer: Quote, command: str) -> None:
    """Refuse a listed machine, or one which cannot be checked against the list.

    The caller owns the snapshot; ``command`` is the tool's command name.
    """
    entries, machine = _entries(db), quote_machine(offer)
    if machine is None:
        if any(entry.machine.provider == offer.provider for entry in entries):
            text = (
                "renting is refused: the quote names no machine, so it cannot be "
                f"checked against the blacklist, which has {line_safe(offer.provider)} "
                "entries. No instance was created."
            )
            refuse(Refusal.BLACKLIST, text)
        return
    found = next((entry for entry in entries if entry.machine == machine), None)
    if found is None:
        return
    provider, number = line_safe(machine.provider), machine.machine_id
    text = (
        f"renting is refused: {provider} machine {number} is blacklisted since "
        f"{moment(found.added_at)}: {line_safe(found.reason)}. No instance was "
        "created. To remove the entry, "
        f"{blacklist_run(command, 'remove', machine)}"
    )
    refuse(Refusal.BLACKLIST, text)


def require_unlisted_now(root: Path, offer: Quote, command: str) -> None:
    """Apply ``require_unlisted`` to a fresh snapshot of state root ``root``."""
    with installation(root) as tree, snapshot(tree) as db:
        require_unlisted(db, offer, command)
