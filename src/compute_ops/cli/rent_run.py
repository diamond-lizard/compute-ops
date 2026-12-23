#!/usr/bin/env python3
# Imported by compute_ops.cli.rent once the command line has been parsed.
"""Validate every input, then open one session and rent through the library."""

from dataclasses import replace
from typing import TYPE_CHECKING

from compute_ops.api_interaction import Askers
from compute_ops.cli.action_binding import bind_absent_state
from compute_ops.cli.action_session import opened_session
from compute_ops.cli.marketplace_errors import refusals
from compute_ops.cli.rent_host import live_rent_host
from compute_ops.cli.rent_outcome import outcome
from compute_ops.cli.rent_policy import rent_request, rental_tools
from compute_ops.cli.rent_refusals import interruption_notice, stops
from compute_ops.cli.rent_request import (
    PROVIDER,
    overrides,
    selectors,
    supplied_flags,
)
from compute_ops.cli.rent_warning import warn_before_rent
from compute_ops.config.location import config_path
from compute_ops.config.rent_inputs import resolve_rent
from compute_ops.config.resolve import load_inputs
from compute_ops.lifecycle import rent
from compute_ops.providers.vast.creation_gate import require_instance_creation
from compute_ops.providers.vast.ssh_access import check_private_key

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.api_outcomes import RentResult
    from compute_ops.cli.rent_host import RentHost
    from compute_ops.cli.rent_values import RentValues
    from compute_ops.config.rent_inputs import RentInputs
    from compute_ops.config.rent_selection import RentRequest as Selectors


def _askers(machine: RentHost, *, yes: bool) -> Askers:
    """Let --yes answer the rental consent and neither other question."""
    consent = replace(machine.actions.confirmation, given_in_advance=yes)
    return Askers(consent, machine.charges, machine.retry)


def _rent(
    machine: RentHost, found: RentInputs, selected: Selectors, *, yes: bool
) -> RentResult:
    access = found.reads.access[PROVIDER]
    request = rent_request(machine, found, selected, access.retry.max_attempts)
    tools = rental_tools(machine, found)
    with opened_session(machine.actions, found.state_dir, access) as session:
        require_instance_creation(enabled=session.instance_creation)
        bind_absent_state(session, machine.actions.confirmation)
        askers = _askers(machine, yes=yes)
        warn_before_rent(session)
        with interruption_notice():
            return rent(session, request, tools, askers)


def run_rent(host: Callable[[], RentHost] | None, values: RentValues) -> str:
    """Return the handoff of a ready rental, or raise a Click error.

    Selectors are judged first, then every rental and failure-path setting and
    the private key; only then are the credential and a session opened.
    """
    selected = selectors(values)
    with refusals(supplied_flags(values)), stops():
        machine = (host or live_rent_host)()
        path = config_path(machine.actions.market.env, selected=values["config_file"])
        found = resolve_rent(load_inputs(path, overrides(values)), selected)
        check_private_key(found.key_path)
        result = _rent(machine, found, selected, yes=values["yes"])
    return outcome(result)
