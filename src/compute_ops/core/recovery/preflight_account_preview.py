#!/usr/bin/env python3
# Show only the outgoing facts attributable to each known account change.
"""Incoming inventory proves nothing about outgoing costs; use local evidence."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.recovery.preflight_charges import Charge, quote_charges

if TYPE_CHECKING:
    from compute_ops.core.recovery.preflight_compare_types import AccountTransition
    from compute_ops.core.recovery.preflight_types import Exposure, ResourceTerms
    from compute_ops.core.state.resources import Resource


@dataclass(frozen=True, slots=True, kw_only=True)
class AccountPreview:
    """A transition with the outgoing records and accepted rates it leaves behind."""

    transition: AccountTransition
    resources: tuple[Resource, ...]
    charges: tuple[Charge, ...]


def _rates(entry: ResourceTerms) -> tuple[Charge, ...]:
    """Project accepted rates; a manual record has none, never a zero."""
    if entry.quote is None:
        return ()
    return quote_charges(entry.resource.target.label, entry.quote)


def account_previews(
    transitions: tuple[AccountTransition, ...], outgoing: Exposure
) -> tuple[AccountPreview, ...]:
    """Attribute outgoing resources and rates to each provider's old account."""
    return tuple(
        AccountPreview(
            transition=t,
            resources=tuple(
                r
                for r in outgoing.resources
                if r.target.identity.provider == t.provider
            ),
            charges=tuple(
                charge
                for entry in outgoing.charges
                if entry.resource.target.identity.provider == t.provider
                for charge in _rates(entry)
            ),
        )
        for t in transitions
    )
