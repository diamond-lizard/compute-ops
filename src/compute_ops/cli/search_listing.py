#!/usr/bin/env python3
# Imported by the search command to print one listing as text or JSON.
"""Render the same resolved request and results in both output formats."""

import json
from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING

from compute_ops.core.markdown_table import markdown_table
from compute_ops.core.reports.report_text import line_safe, plain, safe_row

if TYPE_CHECKING:
    from collections.abc import Mapping

    from compute_ops.core.state.blacklist_types import Machine
    from compute_ops.providers.base.provider_quotes import ProviderDetails


@dataclass(frozen=True, slots=True)
class Listing:
    """One search result: JSON records and the matching table cells.

    ``machines``, ``records``, ``cells`` and ``extras`` are parallel. ``hidden``
    counts the offers on blacklisted machines which were left out, and
    ``problem`` says why the blacklist was not applied.
    """

    key: str
    request: Mapping[str, object]
    records: tuple[Mapping[str, object], ...]
    headings: tuple[str, ...]
    cells: tuple[tuple[object, ...], ...]
    extras: tuple[ProviderDetails, ...]
    machines: tuple[Machine | None, ...]
    hidden: int = 0
    problem: str | None = None


def _value(value: object) -> str | None:
    return str(value) if isinstance(value, Decimal) else plain(value)


def _table(listing: Listing) -> str:
    """Add one column per provider extra, whatever the provider reports."""
    flat = [
        {f"{name}.{key}": v for name, body in extras.items() for key, v in body.items()}
        for extras in listing.extras
    ]
    names = sorted({name for found in flat for name in found})
    heads = (*listing.headings, *(line_safe(n).replace("|", "\\|") for n in names))
    rows = [
        safe_row(*cells, *(_value(found.get(name)) for name in names))
        for cells, found in zip(listing.cells, flat, strict=True)
    ]
    return markdown_table(heads, rows)


def _hidden_line(count: int) -> str:
    offers, machines, them = "offers", "machines", "them"
    if count == 1:
        offers, machines, them = "offer", "machine", "it"
    return (
        f"{count} {offers} hidden: blacklisted {machines}. "
        f"--show-blacklisted lists {them}."
    )


def _found(listing: Listing) -> list[str]:
    """Return the table or why there is none, and how many offers were hidden."""
    if listing.cells:
        found = _table(listing)
    elif listing.hidden:
        found = "All offers were hidden."
    else:
        found = "No offers were returned."
    return [found, _hidden_line(listing.hidden)] if listing.hidden else [found]


def render(listing: Listing, *, as_json: bool) -> str:
    """Return one JSON object, or the request lines followed by a table."""
    if as_json:
        blacklist = {
            "applied": listing.problem is None,
            "problem": listing.problem,
            "hidden": listing.hidden,
        }
        document = {
            "request": listing.request,
            listing.key: listing.records,
            "blacklist": blacklist,
        }
        return json.dumps(document, indent=2, default=str)
    lines = [
        f"{name}: {line_safe(_value(value))}" for name, value in listing.request.items()
    ]
    return "\n".join([*lines, "", *_found(listing)])
