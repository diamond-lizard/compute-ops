#!/usr/bin/env python3
# Import compute_ops.api_inputs to describe what a lifecycle operation should do.
"""Public request and tool types for the operations in ``compute_ops.lifecycle``."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.adoption_types import AdoptRequest
from compute_ops.core.command_runner import CommandResult, CommandRunner, run_command
from compute_ops.core.host_key_record_types import RecordRequest
from compute_ops.core.rent_types import RentRequest
from compute_ops.core.rental_selection_types import RentalSelection
from compute_ops.core.ssh_fingerprints import KeygenReader
from compute_ops.core.state.pin_files import Reader as FingerprintReader
from compute_ops.core.state.rental import Attachment, MountLevel, Rental
from compute_ops.providers.base.provider_filters import Requirement

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.waiting import Waiting

type ObserveHostKey = Callable[[str, int], bytes]
"""Return the known-hosts record the endpoint at host and port presents now."""


@dataclass(frozen=True, slots=True)
class RentalTools:
    """What renting needs beyond the request: key, pacing, commands and pins.

    ``read_key`` returns the public key matching ``private_key_path``.
    """

    private_key_path: Path
    read_key: Callable[[], str]
    waiting: Waiting
    runner: CommandRunner
    reader: FingerprintReader


@dataclass(frozen=True, slots=True)
class HostKeyTools:
    """How a presented host key is observed and fingerprinted.

    ``observe`` must report what the endpoint presents, never echo the
    expectation. ``workspace`` is a trusted directory for short-lived copies.
    """

    observe: ObserveHostKey
    reader: FingerprintReader
    workspace: Path


__all__ = [
    "AdoptRequest",
    "Attachment",
    "CommandResult",
    "CommandRunner",
    "FingerprintReader",
    "HostKeyTools",
    "KeygenReader",
    "MountLevel",
    "ObserveHostKey",
    "RecordRequest",
    "RentRequest",
    "Rental",
    "RentalSelection",
    "RentalTools",
    "Requirement",
    "run_command",
]
