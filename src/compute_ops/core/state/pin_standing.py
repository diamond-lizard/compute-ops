#!/usr/bin/env python3
# Tell an ordinary pin from one carried forward out of an earlier installation.
"""A carried pin matches its evidence but this installation never confirmed it."""

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from compute_ops.core.state.pins import HostKey, host_key, usable_pin
from compute_ops.core.state.transactions import stamp

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.pin_evidence import PinFile, PinTarget
    from compute_ops.providers.base.verified_account import VerifiedAccount


class PinUse(StrEnum):
    """Whether a matching pin may back a reusable command."""

    NONE = "none"
    ORDINARY = "ordinary"
    CARRIED = "carried"


@dataclass(frozen=True, slots=True)
class PinStanding:
    """The verdict on one pin and the exact record it was judged against."""

    use: PinUse
    saved: HostKey | None


def pin_standing(
    db: sqlite3.Connection,
    proof: VerifiedAccount,
    current: PinTarget,
    observed: PinFile,
) -> PinStanding:
    """Judge a pin as ``usable_pin`` does, then say where its key came from.

    Recorded by the current installation it is ordinary. Recorded by any
    other installation, as every pin kept through a restore is, it is carried
    and must be proven against the provider again at the moment of use.
    """
    matching = usable_pin(db, proof, current, observed)
    saved = host_key(db, current.slot) if matching else None
    if saved is None:
        return PinStanding(PinUse.NONE, None)
    mine = saved.issued.installation_id == stamp(db).installation_id
    return PinStanding(PinUse.ORDINARY if mine else PinUse.CARRIED, saved)
