#!/usr/bin/env python3
# The request and result records of restore staging; imported, never run.
"""Carry approved consent facts in and a verified, unpublished stage out."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from compute_ops.core.state.backup_manifest_records import Discrepancy
    from compute_ops.core.state.pin_files import Reader
    from compute_ops.core.state.publication_context import Destination
    from compute_ops.core.state.publication_seal import Evidence
    from compute_ops.core.state.publication_stage import Stage
    from compute_ops.core.state.recovery import Recovery, RestoreReceipt
    from compute_ops.core.state.restore_snapshot_identity import Admission
    from compute_ops.core.state.restore_stage_pins import Finding
    from compute_ops.providers.base.verified_account import VerifiedAccount


@dataclass(frozen=True, slots=True)
class RestoreRequest:
    """What the coordinator approved; staging itself consults no provider.

    ``proof`` is the incoming account the caller already verified. Without
    one, ``admission`` must name the exact backup content the caller approved;
    staging then compares it with the manifest actually verified and with the
    receipt's snapshot identity. ``destination`` describes the outgoing mapping
    the stage must leave alone. ``reader`` is the local fingerprint reader run
    on staged pin copies; it must not use the network.
    """

    proof: VerifiedAccount | None
    receipt: RestoreReceipt
    destination: Destination
    reader: Reader
    admission: Admission | None = None

    def __post_init__(self) -> None:
        """Refuse a request that carries neither an account proof nor admission."""
        if self.proof is None and self.admission is None:
            message = "Expected a verified account or an admitted snapshot"
            raise StateError(message)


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
