#!/usr/bin/env python3
# Validate Vast marketplace filters before a provider call is possible.
"""Translate provider-qualified flags into structured marketplace constraints."""

from typing import TYPE_CHECKING

from compute_ops.core.config_errors import ConfigError
from compute_ops.providers.vast.offer_query import OfferFilters

if TYPE_CHECKING:
    from collections.abc import Sequence


_MACHINE = "vast.machine_id"
_MACHINE_ONLY = frozenset({_MACHINE})
_INSTANCE_FIELDS = frozenset(
    {_MACHINE, "vast.min_reliability", "vast.region", "vast.verified"}
)


class SearchFilterError(ConfigError):
    """An invalid provider filter, without echoing its supplied value."""


def _pairs(filters: Sequence[str], allowed: frozenset[str]) -> dict[str, str]:
    values: dict[str, str] = {}
    for flag in filters:
        name, separator, value = flag.partition("=")
        if not separator or name not in allowed:
            message = "--filter: expected a supported Vast filter for this search mode"
            raise SearchFilterError(message)
        if name in values or not value.strip():
            message = f"--filter {name}: expected one nonblank value"
            raise SearchFilterError(message)
        values[name] = value
    return values


def _machine(value: str | None) -> int | None:
    if value is None:
        return None
    message = "--filter vast.machine_id: expected a positive integer"
    if not value.isascii() or not value.isdecimal():
        raise SearchFilterError(message)
    try:
        number = int(value)
    except ValueError:
        raise SearchFilterError(message) from None
    if number <= 0:
        raise SearchFilterError(message)
    return number


def _reliability(value: str | None) -> float | None:
    if value is None:
        return None
    message = "--filter vast.min_reliability: expected a number between zero and one"
    try:
        number = float(value)
    except ValueError:
        raise SearchFilterError(message) from None
    if not 0 <= number <= 1:
        raise SearchFilterError(message)
    return number


def _verified(value: str | None) -> bool | None:
    if value is None:
        return None
    if value not in {"true", "false"}:
        message = "--filter vast.verified: expected true or false"
        raise SearchFilterError(message)
    return value == "true"


def parse_search_filters(filters: Sequence[str], *, capacity: bool) -> OfferFilters:
    """Validate the filter prefix, mode and value before query construction."""
    values = _pairs(filters, _MACHINE_ONLY if capacity else _INSTANCE_FIELDS)
    return OfferFilters(
        verified=_verified(values.get("vast.verified")),
        min_reliability=_reliability(values.get("vast.min_reliability")),
        region=values.get("vast.region"),
        machine_id=_machine(values.get(_MACHINE)),
    )
