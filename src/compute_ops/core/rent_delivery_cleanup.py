#!/usr/bin/env python3
# Resolve the account's deletion session and run the existing cleanup over it.
"""Every delete goes through a port which notes it, so a report can say so."""

from dataclasses import replace
from typing import TYPE_CHECKING, NamedTuple

from compute_ops.core.rent_delivery_reasons import reason
from compute_ops.core.rent_delivery_sent import WatchedPort
from compute_ops.core.rent_delivery_stages import who
from compute_ops.core.rental_cleanup import cleanup_rental
from compute_ops.core.rental_cleanup_work import recover_one
from compute_ops.core.rental_repair_pin import PinRepair
from compute_ops.core.rental_selection_key import verified_account
from compute_ops.core.rental_selection_types import SelectionError
from compute_ops.providers.base.provider_outcomes import ProviderCallError

if TYPE_CHECKING:
    from compute_ops.core.create_attempt_types import Unresolved
    from compute_ops.core.destroy_resume_results import Resolved
    from compute_ops.core.rent_flow import Flow
    from compute_ops.core.rental_cleanup_report import CleanupResult
    from compute_ops.core.rental_resource_report import ResourceReport


class Cleaned(NamedTuple):
    """What cleanup did, and why an unverifiable host key file stopped it."""

    result: CleanupResult | None
    reports: tuple[ResourceReport, ...]
    done: bool
    pin: str = ""


def session(flow: Flow) -> Resolved | str:
    """Verify the account now, then resolve its deletion session, or say why not."""
    sel = flow.selection
    try:
        proof = verified_account(flow.access.root, sel.check_access, sel.name)
    except (SelectionError, ProviderCallError) as error:
        return f"the account could not be verified now ({reason(error)})"
    if who(proof) != who(flow.run.proof):
        return "the verified account is not this rental's account"
    held = flow.ports.session(proof)
    if held is None or who(held.proof) != who(proof):
        return "no deletion session exists for that exact account"
    return replace(held, port=WatchedPort(held.port, flow.sent))


def clean(flow: Flow, held: Resolved, original: Unresolved | None) -> Cleaned:
    """Run the existing ordered cleanup; return its result, reports and readiness."""
    run, ports = flow.run, flow.ports
    sleep, reader = ports.waiting.sleep, flow.ctrl_c.survive(ports.reader)
    if original is not None:
        result = cleanup_rental(run, ports.lookup, held, sleep, original=original)
        return Cleaned(result, result.resources, result.ready)
    seen = recover_one(run, ports.lookup, held, reader, sleep)
    done = seen.completed or bool(seen.cleanup and seen.cleanup.ready)
    refused = seen.pin.outcome is PinRepair.REFUSED
    pin = seen.pin.detail if refused else ""
    return Cleaned(seen.cleanup, seen.resources, done, pin)
