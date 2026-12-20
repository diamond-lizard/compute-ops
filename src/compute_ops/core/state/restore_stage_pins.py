#!/usr/bin/env python3
# Choose which backed-up pins a restore stage may carry; the rest stay out.
"""A pin is kept only when its bytes, its database record and the capture agree."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from compute_ops.core.state.backup_pins_compare import compare

if TYPE_CHECKING:
    from compute_ops.core.state.backup_manifest import BackupManifest
    from compute_ops.core.state.backup_manifest_records import PinRecord
    from compute_ops.core.state.backup_pins_provenance import Provenance
    from compute_ops.core.state.publication_seal import Pins

type Reason = Literal["discrepant", "unproven"]
type Finding = tuple[str, Reason]


@dataclass(frozen=True, slots=True)
class Selection:
    """The pins to copy verbatim, every other pin with its reason, recorded keys."""

    preserved: tuple[PinRecord, ...]
    excluded: tuple[Finding, ...]
    keys: dict[str, str]

    @property
    def inventory(self) -> Pins:
        """The exact pin set the stage must hold: slot, size and SHA-256 digest."""
        return tuple((p.slot, p.size, bytes.fromhex(p.digest)) for p in self.preserved)


def select_pins(
    manifest: BackupManifest,
    pins: tuple[PinRecord, ...],
    recorded: tuple[Provenance, ...],
) -> Selection:
    """Keep a verified pin only if a recorded host key backs it and nothing flags it.

    ``recorded`` is read from the verified private database copy. A slot is
    ``discrepant`` when the manifest names it or when the database's own
    evidence, compared without any file reader, contradicts the file: a pending
    write, an unrecorded or empty file, or a bootstrap record that disagrees. A
    manifest warning or database discrepancy vetoes only its own slot. A
    clean manifest cannot make an otherwise ineligible key eligible. A pin
    that is neither flawed nor backed by a recorded key with content is
    ``unproven``. Nothing here consults a provider or an endpoint.
    """
    flawed = {d.slot for d in manifest.discrepancies}
    flawed.update(slot for slot, _ in compare(recorded, pins, {}))
    keyed = {i.slot: i.fingerprint for i in recorded if i.fingerprint is not None}
    kept: list[PinRecord] = []
    left: list[Finding] = []
    for pin in pins:
        if pin.slot in flawed:
            left.append((pin.slot, "discrepant"))
        elif pin.size and pin.slot in keyed:
            kept.append(pin)
        else:
            left.append((pin.slot, "unproven"))
    keys = {pin.slot: keyed[pin.slot] for pin in kept}
    return Selection(tuple(kept), tuple(left), keys)
