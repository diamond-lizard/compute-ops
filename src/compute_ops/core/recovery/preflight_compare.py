#!/usr/bin/env python3
# Compare outgoing and incoming evidence; pure, no state or provider access.
"""Unresolved and unseen creates and delete exclusions must survive replacement."""

from typing import TYPE_CHECKING

from compute_ops.core.recovery.preflight_compare_creates import lost_creates
from compute_ops.core.recovery.preflight_compare_deletes import delete_outcomes
from compute_ops.core.recovery.preflight_compare_types import AccountTransition
from compute_ops.core.recovery.preflight_comparison import Comparison

if TYPE_CHECKING:
    from collections.abc import Mapping

    from compute_ops.core.recovery.preflight_types import Exposure


def _transitions(
    outgoing: Exposure, after: Mapping[str, str]
) -> tuple[AccountTransition, ...]:
    """Name each provider bound to different accounts in the two states."""
    return tuple(
        AccountTransition(provider=p, outgoing=a, incoming=after[p])
        for p, a in outgoing.bindings
        if p in after and after[p] != a
    )


def compare(
    outgoing: Exposure, incoming: Exposure, ended: frozenset[str] = frozenset()
) -> Comparison:
    """Report what replacing outgoing with incoming would lose, unconditionally.

    Every unreadable outgoing attempt is a blocker, even beside a healthy-looking
    incoming row; an unreadable incoming state is a blocker in itself. ``ended``
    names forgotten creations which the incoming state holds as recorded gone.
    """
    needed = outgoing.bindings or outgoing.volume_deletes
    accounts = dict(incoming.bindings) if needed else {}
    lost, excluded = delete_outcomes(outgoing, incoming, accounts)
    return Comparison(
        lost_creates=tuple(
            c
            for c in lost_creates(outgoing, incoming)
            if not (c.forgotten and c.old.attempt.attempt_id in ended)
        ),
        lost_unreadable=outgoing.unreadable_creates,
        lost_deletes=lost,
        incoming_gaps=incoming.gaps,
        incoming_unreadable=incoming.unreadable_creates,
        transitions=_transitions(outgoing, accounts),
        excluded_deletes=excluded,
        outgoing_gaps=outgoing.gaps,
        pending=outgoing.recovery,
    )
