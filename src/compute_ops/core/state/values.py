#!/usr/bin/env python3
# Use these codecs at the boundary between domain values and SQLite rows.
"""Preserve identity, mount paths and exact prices independently of SQLite affinity."""

import re
from decimal import Decimal
from typing import TYPE_CHECKING, Final

from compute_ops.core.state.schema import MAX_INTEGER
from compute_ops.providers.base.identity import ResourceId, ResourceKind, nonempty_text

if TYPE_CHECKING:
    from enum import StrEnum

_CANONICAL: Final = re.compile(r"(?:0|[1-9][0-9]*)(?:\.[0-9]*[1-9])?")
# Bound zero padding before expanding compact inputs such as 1e999999999.
_MAX_ADJUSTED_EXPONENT: Final = 1_000_000


def require_enum(value: object, expected: type[StrEnum]) -> None:
    """Reject raw strings and unrelated enums before accessing a member's value."""
    if not isinstance(value, expected):
        message = f"Expected a member of {expected.__name__}"
        raise TypeError(message)


def resource_key(resource: ResourceId, kind: ResourceKind) -> tuple[str, str, str]:
    """Return separate provider, kind and native ID parameters for a lookup."""
    return resource.provider, kind.value, resource.native_id


def mount_path(value: object) -> str:
    """Validate absolute guest paths without normalizing their original spelling."""
    path = nonempty_text(value, "mount path")
    if not path.startswith("/") or "\x00" in path:
        message = "Expected an absolute guest mount path without NUL"
        raise ValueError(message)
    return path


def checked_integer(value: object, *, minimum: int = 0) -> int:
    """Validate an integer count, duration or timestamp before SQLite coercion."""
    if isinstance(value, bool) or not isinstance(value, int):
        message = "Expected an integer"
        raise TypeError(message)
    if not minimum <= value <= MAX_INTEGER:
        message = f"Expected a nonnegative SQLite integer of at least {minimum}"
        raise ValueError(message)
    return value


def _check_magnitude(amount: Decimal) -> None:
    """Limit the leading digit to one million places either side of the units."""
    if abs(amount.adjusted()) > _MAX_ADJUSTED_EXPONENT:
        message = "Amount exceeds the supported fixed-point exponent range"
        raise ValueError(message)


def required_price(value: object) -> Decimal:
    """Require a known rate before accepting financial terms."""
    if value is None:
        message = "Missing published price"
        raise ValueError(message)
    if not isinstance(value, Decimal):
        message = "Expected a Decimal amount"
        raise TypeError(message)
    if not value.is_finite() or value < 0:
        message = "Expected a finite nonnegative amount"
        raise ValueError(message)
    if not value.is_zero():
        _check_magnitude(value)
    return value


def encode_amount(value: object) -> str | None:
    """Encode a nonnegative Decimal exactly, keeping unknown amounts as SQL NULL."""
    if value is None:
        return None
    amount = required_price(value)
    if amount.is_zero():
        return "0"
    text = format(amount, "f")
    return text.rstrip("0").removesuffix(".") if "." in text else text


def decode_amount(value: object) -> Decimal | None:
    """Read only canonical decimal text or NULL, never a coerced SQLite number."""
    if value is None:
        return None
    if not isinstance(value, str):
        message = "Expected text or NULL for a stored amount"
        raise TypeError(message)
    if not _CANONICAL.fullmatch(value):
        message = "Expected a canonical nonnegative decimal amount"
        raise ValueError(message)
    amount = Decimal(value)
    _check_magnitude(amount)
    return amount
