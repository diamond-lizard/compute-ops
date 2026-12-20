#!/usr/bin/env python3
# Use a verified endpoint and pinned key for one SSH command.
"""Run one command over ssh on an instance whose pin is proven right now.

Restored pins are never handed out as reusable commands; this is how one is
used. The installation is noted first. The account is then proven fresh by an
injected verifier that receives the same client used to read the instance, and
the instance is fetched with that client. Local state, installation identity
and the pin file are judged together in one grant, after which ssh runs
outside every lock against a private one-record copy of the saved key that
lives only while the runner does. Nothing is written and the recorded pin is
never replaced, whatever is refused.

Residual: the check cannot hold a lock across the provider calls or the
runner, so installed state can still change after the final check and before
the runner starts. The runner then still connects only to the verified
endpoint with the verified key, from the private copy.
"""

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from compute_ops.core.checked_command import checked_command
from compute_ops.core.checked_evidence import current_installation
from compute_ops.core.checked_pin import confirm_unchanged, verified_pin
from compute_ops.core.known_host_record import exact_record
from compute_ops.core.private_pin import private_known_hosts
from compute_ops.core.unverified_pin import UnverifiedPinError
from compute_ops.providers.vast.checked_target import fresh_target

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops.core.command_runner import CommandResult, CommandRunner
    from compute_ops.core.usable_known_hosts import PinLookup
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.verified_account import VerifiedAccount
    from compute_ops.providers.vast.vast_client import VastClient

type AccountVerifier = Callable[[VastClient], VerifiedAccount | None]


@dataclass(frozen=True, slots=True)
class CheckedAccess:
    """What a checked connection needs, each supplied by its owner.

    ``verify`` proves the account now through the given client, or returns
    None; ``pins.proof`` is never used. ``workspace`` is a trusted existing
    directory for the short-lived private copy.
    """

    client: VastClient
    verify: AccountVerifier
    pins: PinLookup
    workspace: Path
    private_key_path: Path


def run_checked(
    access: CheckedAccess,
    instance: ResourceId,
    command: str,
    run: CommandRunner,
) -> CommandResult:
    """Prove account, instance, endpoint and key, then run ``command`` once.

    Refusals are raised before ``run`` is called: an unverifiable or other
    account, an absent or other instance or endpoint, a changed or unreadable
    key, a different installation, or state that moved during the check.
    ``run`` is called synchronously and the private record is gone after it.
    """
    installation_id = current_installation(access.pins.root)
    proof = access.verify(access.client)
    if proof is None:
        message = "The provider account could not be verified"
        raise UnverifiedPinError(message)
    lookup = replace(access.pins, proof=proof)
    target = fresh_target(access.client, access.private_key_path, instance, proof)
    evidence = verified_pin(lookup, target, installation_id)
    fingerprint = evidence.saved.file.fingerprint
    if fingerprint is None:
        message = "The recorded pin holds no key"
        raise UnverifiedPinError(message)
    record = exact_record(evidence.payload, target.host, target.port)
    copy = private_known_hosts(record, fingerprint, lookup.reader, access.workspace)
    with copy as known_hosts:
        confirm_unchanged(lookup, target, evidence)
        return run(checked_command(target, known_hosts, command))
