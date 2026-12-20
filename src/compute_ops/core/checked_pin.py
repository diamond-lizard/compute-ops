#!/usr/bin/env python3
# Revalidate the saved key and installation before checked SSH.
"""Prove a recorded pin against live facts and keep its verified bytes.

Local state is read in short shared grants with none held while the fingerprint
reader runs. Each judgement of SQL state and of the pin payload happens inside
one grant, together with the installation identity, so a tree switched between
the steps is seen. The provider is never contacted here and nothing is written.
"""

from typing import TYPE_CHECKING

from compute_ops.core.checked_evidence import PinEvidence
from compute_ops.core.endpoint_syntax import split_endpoint
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.pin_evidence import PinFile, PinTarget
from compute_ops.core.state.pin_payload import payload_in
from compute_ops.core.state.pin_reads import read_pin_in
from compute_ops.core.state.pin_slots import PinSlotError
from compute_ops.core.state.pin_standing import PinUse, pin_standing
from compute_ops.core.state.transactions import stamp
from compute_ops.core.unverified_pin import UnverifiedPinError
from compute_ops.core.usable_known_hosts import slot_of

if TYPE_CHECKING:
    from compute_ops.core.state.pin_standing import PinStanding
    from compute_ops.core.usable_known_hosts import PinLookup
    from compute_ops.providers.base.ssh_target import SshTarget


def _want(lookup: PinLookup, target: SshTarget) -> PinTarget:
    """Name the recorded instance's slot at the endpoint the provider gave now."""
    with installation(lookup.root) as tree:
        slot = slot_of(tree, target.instance)
    if slot is None:
        message = "No pin is recorded for this instance"
        raise UnverifiedPinError(message)
    return PinTarget(target.instance, slot, target.endpoint)


def _judge(
    lookup: PinLookup, want: PinTarget, observed: PinFile, installation_id: str
) -> tuple[PinStanding, bytes]:
    """Judge state, installation and payload together inside one grant."""
    with installation(lookup.root) as tree, snapshot(tree) as db:
        if stamp(db).installation_id != installation_id:
            message = "The installation changed during the check; nothing was run"
            raise UnverifiedPinError(message)
        standing = pin_standing(db, lookup.proof, want, observed)
        used = standing.use is not PinUse.NONE
        return standing, payload_in(tree, want.slot) if used else b""


def verified_pin(
    lookup: PinLookup, target: SshTarget, installation_id: str
) -> PinEvidence:
    """Return the pin's evidence only when it matches the live endpoint exactly."""
    want = _want(lookup, target)
    try:
        seen = read_pin_in(lookup.root, want, lookup.reader)
    except PinSlotError as error:
        message = "The recorded pin file cannot be trusted; inspect the slot"
        raise UnverifiedPinError(message) from error
    standing, payload = _judge(lookup, want, seen, installation_id)
    saved = standing.saved
    if standing.use is PinUse.NONE or saved is None:
        message = "No recorded pin proves current for this instance and endpoint"
        raise UnverifiedPinError(message)
    if split_endpoint(saved.file.target.endpoint) != (target.host, target.port):
        message = "The recorded endpoint is not the one the provider reports"
        raise UnverifiedPinError(message)
    return PinEvidence(standing.use, saved, payload, installation_id)


def confirm_unchanged(
    lookup: PinLookup, target: SshTarget, evidence: PinEvidence
) -> None:
    """Refuse if the installation, the recorded key or the file moved since."""
    slot = evidence.saved.file.target.slot
    want = PinTarget(target.instance, slot, target.endpoint)
    observed = PinFile(want, evidence.saved.file.fingerprint)
    standing, payload = _judge(lookup, want, observed, evidence.installation_id)
    same = standing.use is evidence.use and standing.saved == evidence.saved
    if not same or payload != evidence.payload:
        message = "The recorded pin changed before it was used; nothing was run"
        raise UnverifiedPinError(message)
