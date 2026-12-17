#!/usr/bin/env python3
# The request and result records of restore staging; imported, never run.
"""Carry approved consent facts in and a verified, unpublished stage out."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from vast_engine.state.backup_manifest_records import Discrepancy
    from vast_engine.state.bindings import VerifiedAccount
    from vast_engine.state.pin_files import Reader
    from vast_engine.state.publication_context import Destination
    from vast_engine.state.publication_seal import Evidence
    from vast_engine.state.publication_stage import Stage
    from vast_engine.state.recovery import Recovery, RestoreReceipt
    from vast_engine.state.restore_stage_pins import Finding


@dataclass(frozen=True, slots=True)
class RestoreRequest:
    """What the coordinator approved; staging itself consults no provider.

    ``proof`` is the incoming account the caller already verified.
    ``destination`` describes the outgoing mapping the stage must leave alone.
    ``reader`` is the local fingerprint reader run on staged pin copies; it
    must not use the network.
    """

    proof: VerifiedAccount
    receipt: RestoreReceipt
    destination: Destination
    reader: Reader


@dataclass(frozen=True, slots=True)
class StagedRestore:
    """A complete, verified, still unpublished recovery installation.

    ``stage`` and ``evidence`` are exactly what a later switch consumes;
    ``evidence.pins`` is the pin set the stage holds. ``pins`` lists each
    backed-up pin kept out of the stage and why, and ``discrepancies``
    repeats everything the backup reported at capture.
    """

    stage: Stage
    evidence: Evidence
    recovery: Recovery
    pins: tuple[Finding, ...]
    discrepancies: tuple[Discrepancy, ...]
