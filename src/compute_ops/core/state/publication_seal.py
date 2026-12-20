#!/usr/bin/env python3
# Commit to typed logical state before installation publication.
"""Compare a canonical, order-independent inventory without hashing SQLite files."""

import hashlib
from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.schema import (
    APPLICATION_ID,
    SCHEMA_VERSION,
    TABLES,
    StateError,
)

if TYPE_CHECKING:
    from collections.abc import Iterable

    from compute_ops.core.state.publication_receipt import Switch
    from compute_ops.core.state.transactions import Stamp
    from compute_ops.providers.base.verified_account import VerifiedAccount

type Scalar = str | int | bytes | None
type Row = tuple[Scalar, ...]
type Pins = tuple[tuple[str, int, bytes], ...]


def _bytes(value: object) -> bytes:
    if value is None:
        return b"n" + bytes(8)
    if isinstance(value, int):
        tag, data = b"i", str(value).encode("ascii")
    elif isinstance(value, str):
        tag, data = b"s", value.encode("utf-8")
    elif isinstance(value, bytes):
        tag, data = b"b", value
    else:
        message = "Unexpected field type in publication evidence"
        raise StateError(message)
    return tag + len(data).to_bytes(8) + data


def _row(values: Row) -> bytes:
    digest = hashlib.sha256(len(values).to_bytes(8))
    for value in values:
        digest.update(_bytes(value))
    return digest.digest()


def inventory(rows: Iterable[Row]) -> bytes:
    """Order by fixed-size encoded row keys, preserving duplicate multiplicity."""
    keys = sorted(_row(row) for row in rows)
    digest = hashlib.sha256(len(keys).to_bytes(8))
    for key in keys:
        digest.update(key)
    return digest.digest()


@dataclass(frozen=True, slots=True)
class Evidence:
    """All tables and files expected after the authorised transformation."""

    stamp: Stamp
    tables: tuple[bytes, ...]
    pins: Pins

    def seal(self, plan: Switch) -> str:
        """Bind independent expectations to this switch, not its progress phase."""
        return _row(
            (
                "compute-ops publication 1",
                APPLICATION_ID,
                SCHEMA_VERSION,
                plan.prior,
                plan.outgoing,
                plan.incoming,
                plan.token,
                self.stamp.installation_id,
                self.stamp.revision,
                *self.tables,
                inventory(self.pins),
            ),
        ).hex()


def initial(stamp: Stamp, proof: VerifiedAccount) -> Evidence:
    """Derive the initial inventory from verified inputs, not the new database."""
    if stamp.revision != 1 or proof.provider != "vast":
        message = "Expected initial Vast installation and revision"
        raise StateError(message)
    rows: dict[str, tuple[Row, ...]] = {
        "binding": ((proof.provider, proof.account_id, proof.verified_at),),
        "installation": ((1, stamp.installation_id, 1, proof.provider),),
    }
    return Evidence(stamp, tuple(inventory(rows.get(t, ())) for t in TABLES), ())
