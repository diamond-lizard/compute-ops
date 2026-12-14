#!/usr/bin/env python3
# Persist and reconstruct quote details inside the caller's state transaction.
"""Map commercial terms to exactly one typed row per attempt."""

import sqlite3

from vast_engine.identity import ResourceKind
from vast_engine.state.schema import StateError
from vast_engine.state.terms import Applicability, Bandwidth, InstanceTerms, VolumeTerms
from vast_engine.state.values import decode_amount, encode_amount, required_price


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
            "(attempt_id, requested_gb, price_per_gb_month, quoted_hourly) "
            "VALUES (?, ?, ?, ?)",
            (
                attempt_id,
                terms.requested_gb,
                encode_amount(terms.price_per_gb_month),
                encode_amount(terms.quoted_hourly),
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


def read_terms(
    db: sqlite3.Connection,
    attempt_id: str,
    kind: ResourceKind,
) -> InstanceTerms | VolumeTerms:
    """Reconstruct the original quote or fail closed on missing evidence."""
    if kind is ResourceKind.VOLUME:
        row = db.execute(
            "SELECT requested_gb, price_per_gb_month, quoted_hourly "
            "FROM volume_terms WHERE attempt_id = ?",
            (attempt_id,),
        ).fetchone()
        if row is not None:
            return VolumeTerms(
                row[0],
                required_price(decode_amount(row[1])),
                required_price(decode_amount(row[2])),
            )
    else:
        row = db.execute(
            "SELECT disk_gb, hourly_rate, inbound_mode, inbound_rate, inbound_unit, "
            "outbound_mode, outbound_rate, outbound_unit FROM instance_terms "
            "WHERE attempt_id = ?",
            (attempt_id,),
        ).fetchone()
        if row is not None:
            return InstanceTerms(
                row[0],
                required_price(decode_amount(row[1])),
                Bandwidth(Applicability(row[2]), decode_amount(row[3]), row[4]),
                Bandwidth(Applicability(row[5]), decode_amount(row[6]), row[7]),
            )
    message = "Missing accepted terms for creation attempt"
    raise StateError(message)
