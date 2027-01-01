#!/usr/bin/env python3
# Persist and reconstruct quote details inside the caller's state transaction.
"""Map commercial terms to exactly one typed row per attempt."""

from typing import TYPE_CHECKING

from compute_ops.core.state.damaged_price import saved_price
from compute_ops.core.state.terms import (
    Applicability,
    Bandwidth,
    InstanceTerms,
    VolumeTerms,
)
from compute_ops.core.state.values import decode_amount, encode_amount, required_price

if TYPE_CHECKING:
    import sqlite3


def store_terms(
    db: sqlite3.Connection,
    attempt_id: str,
    terms: InstanceTerms | VolumeTerms,
    volume_id: str | None,
    fresh_id: str | None,
) -> None:
    """Record the accepted rates and actual attachment, never a live estimate."""
    if isinstance(terms, VolumeTerms):
        db.execute(
            "INSERT INTO volume_terms "
            "(attempt_id, requested_gb, price_per_gb_month, quoted_hourly, "
            "machine_id) VALUES (?, ?, ?, ?, ?)",
            (
                attempt_id,
                terms.requested_gb,
                encode_amount(required_price(terms.price_per_gb_month)),
                encode_amount(required_price(terms.quoted_hourly)),
                terms.machine_id,
            ),
        )
        return
    db.execute(
        "INSERT INTO instance_terms (attempt_id, disk_gb, hourly_rate, "
        "inbound_mode, inbound_rate, inbound_unit, "
        "outbound_mode, outbound_rate, outbound_unit, "
        "attached_volume_id, fresh_attempt_id) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            attempt_id,
            terms.disk_gb,
            encode_amount(terms.hourly_rate),
            terms.inbound.mode.value,
            encode_amount(terms.inbound.rate),
            terms.inbound.unit,
            terms.outbound.mode.value,
            encode_amount(terms.outbound.rate),
            terms.outbound.unit,
            volume_id,
            fresh_id,
        ),
    )


type VolumeRow = tuple[int, str, str, int, str | None]
type InstanceRow = tuple[
    int, str, str, str | None, str | None, str, str | None, str | None
]


def volume_from_row(row: VolumeRow) -> VolumeTerms:
    """Rebuild one stored row; a damaged storage rate alone stays unknown."""
    return VolumeTerms(row[0], saved_price(row[1]), saved_price(row[2]), row[3], row[4])


def instance_from_row(row: InstanceRow) -> InstanceTerms:
    """Rebuild the accepted compute and traffic rates from one stored row."""
    return InstanceTerms(
        row[0],
        required_price(decode_amount(row[1])),
        Bandwidth(Applicability(row[2]), decode_amount(row[3]), row[4]),
        Bandwidth(Applicability(row[5]), decode_amount(row[6]), row[7]),
    )
