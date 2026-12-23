#!/usr/bin/env python3
# Use a verified endpoint and pinned key for one SSH or SCP command.
"""Run one command, or copy one path back, on an instance whose pin is proven now.

The account is proven fresh by an injected verifier given the client that reads
the instance, and state, installation and pin are judged together. The runner
then runs outside every lock against a private one-record copy of the saved key
that lives only while it runs. No managed state is written and the recorded pin
is never replaced; a copy writes only its explicit local destination.
"""

from contextlib import contextmanager
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from compute_ops.core.checked_command import checked_command
from compute_ops.core.checked_copy import copied, download_from, download_operands
from compute_ops.core.checked_evidence import current_installation
from compute_ops.core.checked_pin import confirm_unchanged, verified_pin
from compute_ops.core.known_host_record import exact_record
from compute_ops.core.private_pin import private_known_hosts
from compute_ops.core.unverified_pin import UnverifiedPinError
from compute_ops.providers.base.verified_account import UNPROVEN_KEY
from compute_ops.providers.vast.checked_target import fresh_target

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from pathlib import Path

    from compute_ops.core.command_runner import CommandResult, CommandRunner
    from compute_ops.core.usable_known_hosts import PinLookup
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.ssh_target import SshTarget
    from compute_ops.providers.base.verified_account import VerifiedAccount
    from compute_ops.providers.vast.vast_client import VastClient

type AccountVerifier = Callable[[VastClient], VerifiedAccount | None]


@dataclass(frozen=True, slots=True)
class CheckedAccess:
    """Inputs; ``workspace`` is a trusted directory, ``pins.proof`` is unused."""

    client: VastClient
    verify: AccountVerifier
    pins: PinLookup
    workspace: Path
    private_key_path: Path


@contextmanager
def _proven(
    access: CheckedAccess, instance: ResourceId
) -> Iterator[tuple[SshTarget, Path]]:
    """Prove account, instance, endpoint and key, then yield them with the copy.

    Every refusal is raised before anything is yielded, and the private record
    is gone on every exit.
    """
    installation_id = current_installation(access.pins.root)
    proof = access.verify(access.client)
    if proof is None:
        raise UnverifiedPinError(UNPROVEN_KEY)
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
        yield target, known_hosts


def run_checked(
    access: CheckedAccess,
    instance: ResourceId,
    command: str,
    run: CommandRunner,
) -> CommandResult:
    """Prove the connection, then run ``command`` once, synchronously."""
    with _proven(access, instance) as (target, known_hosts):
        return run(checked_command(target, known_hosts, command))


def copy_checked(
    access: CheckedAccess,
    instance: ResourceId,
    remote_path: str,
    destination: str | Path,
    run: CommandRunner,
) -> CommandResult:
    """Validate the operands, prove the connection, then copy the path back, once."""
    operands = download_operands(remote_path, destination)
    with _proven(access, instance) as (target, known_hosts):
        return copied(run(download_from(target, known_hosts, operands)))
