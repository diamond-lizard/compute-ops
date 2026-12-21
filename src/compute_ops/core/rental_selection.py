#!/usr/bin/env python3
# Prepare or recheck a rental's terms from live reads, without spending anything.
"""One contract serves the first preview and every guarded revalidation."""

from dataclasses import replace
from typing import TYPE_CHECKING, Final

from compute_ops.core.rental_selection_key import checked_key, verified_account
from compute_ops.core.rental_selection_ports import inspect_request
from compute_ops.core.rental_selection_prices import live_quote
from compute_ops.core.rental_selection_state import normal, settle
from compute_ops.core.rental_selection_types import (
    Basis,
    PreparedRental,
    Refusal,
    refuse,
)
from compute_ops.core.rental_selection_volume import volume_choice
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.rental import MountLevel
from compute_ops.core.state.transactions import stamp
from compute_ops.providers.base.provider_inventory import VerificationLevel

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.rental_selection_capacity import Confirmed
    from compute_ops.core.rental_selection_ports import SelectionPorts
    from compute_ops.core.rental_selection_types import RentalSelection, VolumeChoice
    from compute_ops.core.state.rental import Rental
    from compute_ops.core.state.transactions import Stamp
    from compute_ops.core.state_access import StateAccess
    from compute_ops.providers.base.verified_account import VerifiedAccount

LEVEL: Final = {
    VerificationLevel.EXACT_IDENTITY: MountLevel.EXACT,
    VerificationLevel.ATTACHMENT_AND_MOUNT: MountLevel.ATTACHMENT,
}


def begin(root: Path) -> Stamp:
    """Read the original installation bounds; refuse during restoration recovery."""
    with installation(root) as tree, snapshot(tree) as db:
        normal(db)
        return stamp(db)


def strongest(policy: Rental, choice: VolumeChoice | None) -> Rental:
    """Return the policy promising the strongest level the provider will verify."""
    att = policy.attachment
    if att is None or choice is None:
        return policy
    return replace(policy, attachment=replace(att, level=LEVEL[choice.level]))


def _same_owner(old: PreparedRental, now: Stamp, proof: VerifiedAccount) -> None:
    then = (old.observed.installation_id, old.proof.provider, old.proof.account_id)
    if then != (now.installation_id, proof.provider, proof.account_id):
        refuse(Refusal.CHANGED, "the installation or account changed; nothing sent")


def select_rental(
    access: StateAccess,
    ports: SelectionPorts,
    request: RentalSelection,
    *,
    accepted: PreparedRental | None = None,
    fresh: Confirmed | None = None,
) -> PreparedRental:
    """Prepare, or recheck against ``accepted``; read-only and never substitutes.

    With ``fresh`` the confirmed volume is checked as this rental's own, before
    the instance is created; no new capacity is requested.
    """
    inspect_request(ports, request, accepted, fresh)
    before = begin(access.root)
    proof = verified_account(access.root, ports.check_access, ports.name)
    if accepted is not None:
        _same_owner(accepted, before, proof)
    command = f"{access.tool.command_name} setup-check"
    held = accepted.key if accepted else None
    key = checked_key(ports.list_ssh_keys, ports.read_key, held, command)
    offer, terms = live_quote(ports.get_quote, request, accepted, ports.volatile)
    basis = Basis(terms.currency, accepted.volume if accepted else None, ports.volatile)
    ref = fresh.volume if fresh else None
    choice = volume_choice(ports.volumes, request, offer, basis, ref)
    policy = accepted.policy if accepted else strongest(request.policy, choice)
    new = PreparedRental(
        request=request,
        policy=policy,
        observed=before,
        proof=proof,
        key=key,
        offer=offer,
        terms=terms,
        volume=choice,
    )
    return settle(access, before, new, fresh)
