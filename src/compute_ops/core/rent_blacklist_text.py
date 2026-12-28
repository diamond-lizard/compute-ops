#!/usr/bin/env python3
# Imported by the locked rent: word what became of a machine's blacklist entry.
"""Each note is one line naming the machine; none repeats a line of a report."""

from typing import TYPE_CHECKING, Final

from compute_ops.core.blacklist_refusal import blacklist_run
from compute_ops.core.reports.report_text import line_safe

if TYPE_CHECKING:
    from compute_ops.core.state.blacklist_types import Machine

NO_MACHINE: Final = "The quote names no machine, so nothing was added to the blacklist."


def _name(machine: Machine) -> str:
    return f"{line_safe(machine.provider)} machine {machine.machine_id}"


def added_note(command: str, machine: Machine, why: str) -> str:
    """Say that the machine was listed and how to take it off again."""
    remove = blacklist_run(command, "remove", machine)
    return (
        f"{_name(machine)} was added to the blacklist: {why}. To remove the "
        f"entry, {remove}"
    )


def kept_note(machine: Machine) -> str:
    """Say that an entry was there already."""
    return f"{_name(machine)} was already on the blacklist; its entry was kept."


def option_note(command: str, machine: Machine) -> str:
    """Offer the command which lists the machine, without advising it."""
    add = blacklist_run(command, "add", machine)
    return f"If you want later rentals to avoid {_name(machine)}, {add}"


def failed_note(command: str, machine: Machine | None, why: str | None) -> str:
    """Say that no entry is confirmed; ``why`` None stands for a Ctrl-C.

    The failure may have followed the commit, so the entry may be there.
    """
    if machine is None:
        return f"Nothing was added to the blacklist: {why or 'interrupted'}."
    name = _name(machine)
    said = f"{name} could not be confirmed as added to the blacklist: {why}."
    if why is None:
        said = (
            f"It is not known whether {name} was added to the blacklist: "
            "interrupted by the operator."
        )
    return f"{said} To add it, {blacklist_run(command, 'add', machine)}"
