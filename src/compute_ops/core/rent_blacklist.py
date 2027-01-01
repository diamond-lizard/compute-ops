#!/usr/bin/env python3
# Imported by the locked rent: list the machine of a failed startup, after cleanup.
"""The delivery's report stands; whatever happens to the entry only adds a note."""

from dataclasses import replace
from typing import TYPE_CHECKING

from compute_ops.core import rent_blacklist_text as said
from compute_ops.core.blacklist_changes import changing_held
from compute_ops.core.failed_startup import Blacklisting
from compute_ops.core.quote_machine import quote_machine
from compute_ops.core.rent_delivery_reasons import reason
from compute_ops.core.rent_delivery_types import Status
from compute_ops.core.reports.report_text import line_safe
from compute_ops.core.state.blacklist_types import BlacklistEntry, ProgramReport
from compute_ops.core.state.blacklist_writes import add_to_blacklist

if TYPE_CHECKING:
    from compute_ops.core.failed_startup import FailedStartup
    from compute_ops.core.rent_delivery_types import Delivery
    from compute_ops.core.state.blacklist_types import Machine
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state_access import StateAccess
    from compute_ops.providers.base.provider_quotes import Quote


def _added(
    owner: WriterLock, access: StateAccess, machine: Machine, startup: FailedStartup
) -> tuple[Blacklisting, str]:
    """Add the entry and say whether it is new; any failure is raised."""
    report = ProgramReport(startup.instance.native_id, startup.said.words())
    entry = BlacklistEntry(
        machine=machine, added_at=access.clock(), reason=startup.reason, report=report
    )
    with changing_held(owner) as db:
        found = add_to_blacklist(db, (entry,)).already_listed
    if found:
        return Blacklisting.KEPT, said.kept_note(machine)
    note = said.added_note(access.tool.command_name, machine, startup.reason)
    return Blacklisting.ADDED, note


def _noted(
    owner: WriterLock, access: StateAccess, machine: Machine | None, done: Delivery
) -> Delivery:
    startup = done.startup
    if startup is None:
        if machine is None or done.volume_shared:  # the machine is not at fault
            return done
        note = said.option_note(access.tool.command_name, machine)
        return replace(done, blacklist_note=note)
    if machine is None:
        return replace(done, blacklist_note=said.NO_MACHINE)
    outcome, note = _added(owner, access, machine, startup)
    return replace(done, blacklisting=outcome, blacklist_note=note)


def noted(
    owner: WriterLock, access: StateAccess, offer: Quote, done: Delivery
) -> Delivery:
    """Return ``done`` with its machine listed or with how to list it.

    A rental failed by another instance on its volume gets neither note.

    Call after cleanup, under the writer which delivered. A ready rental is
    returned as it is. An ``Exception`` or ``KeyboardInterrupt`` raised while
    listing becomes a note on the returned delivery; any other ``BaseException``,
    such as ``SystemExit``, passes through.
    """
    if done.status is Status.READY:
        return done
    machine = None
    try:
        machine = quote_machine(offer)
        return _noted(owner, access, machine, done)
    except KeyboardInterrupt:
        why = None
    except Exception as error:  # noqa: BLE001 - the delivery report must survive
        why = line_safe(reason(error))
    if done.startup is None:
        return done
    note = said.failed_note(access.tool.command_name, machine, why)
    return replace(done, blacklisting=Blacklisting.FAILED, blacklist_note=note)
