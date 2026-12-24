#!/usr/bin/env python3
# Decide whether an incoming attempt preserves an unresolved or never seen create.
"""Only the exact local attempt ID and every durable fact together preserve it."""

from typing import TYPE_CHECKING, Final

from compute_ops.core.recovery.preflight_compare_types import Field, LostCreate
from compute_ops.core.state.attempts import AttemptStatus

if TYPE_CHECKING:
    from compute_ops.core.recovery.preflight_types import CreateExposure, Exposure

_RANK: Final = {AttemptStatus.UNCONFIRMED: 0, AttemptStatus.UNCLEAR: 1}


def _status_kept(old: CreateExposure, new: CreateExposure) -> bool:
    """Accept an unresolved status that is equal or more cautious, never weaker.

    A confirmed outgoing create is an unseen instance and must stay confirmed;
    whether the incoming state has seen it does not matter.
    """
    if old.attempt.status is AttemptStatus.CONFIRMED:
        return new.attempt.status is AttemptStatus.CONFIRMED
    before, after = _RANK.get(old.attempt.status), _RANK.get(new.attempt.status)
    return before is not None and after is not None and after >= before


def differences(old: CreateExposure, new: CreateExposure) -> tuple[Field, ...]:
    """List every durable fact of the old create the new one does not repeat."""
    a, b = old.attempt, new.attempt
    same = (
        (Field.ACCOUNT, old.account == new.account),
        (Field.PROVIDER, a.provider == b.provider),
        (Field.OPERATION, a.op_id == b.op_id),
        (Field.KIND, a.quote.kind is b.quote.kind),
        (Field.LABEL, a.label == b.label),
        (
            Field.OFFER,
            (a.quote.handle, a.quote.currency) == (b.quote.handle, b.quote.currency),
        ),
        (Field.TERMS, a.quote.terms == b.quote.terms),
        (
            Field.DISCOVERY,
            (a.candidate_id, a.result_id) == (b.candidate_id, b.result_id),
        ),
        (Field.STATUS, _status_kept(old, new)),
        (Field.VOLUME_LINK, old.volume == new.volume),
    )
    return tuple(field for field, equal in same if not equal)


def _recorded(exposure: Exposure) -> frozenset[str | None]:
    """Name the attempts whose resource the state still records."""
    return frozenset(item.attempt_id for item in exposure.resources)


def _lost(
    old: CreateExposure, found: CreateExposure | None, recorded: tuple[bool, bool]
) -> LostCreate | None:
    """Report the loss, or None when the incoming create keeps every fact.

    ``recorded`` says whether the outgoing and the incoming state have a record
    of the attempt's resource. A confirmed create without one was forgotten: the
    incoming state may hold it either way, but one still recorded must stay so.
    """
    was, stays = recorded
    forgotten = old.attempt.status is AttemptStatus.CONFIRMED and not was
    if found is None:
        return LostCreate(old=old, found=None, differs=(), forgotten=forgotten)
    differs = differences(old, found)
    if old.attempt.status is AttemptStatus.CONFIRMED and was and not stays:
        differs = (*differs, Field.RECORD)
    if not differs:
        return None
    return LostCreate(old=old, found=found, differs=differs, forgotten=forgotten)


def lost_creates(outgoing: Exposure, incoming: Exposure) -> tuple[LostCreate, ...]:
    """Judge each outgoing create against the incoming one with the same local ID.

    Local attempt IDs are unique within a state, so one index serves every
    outgoing create; nothing is indexed when there is nothing to protect. An ID
    alone never preserves a create, and no other record is tried instead.
    """
    if not outgoing.creates:
        return ()
    index = {c.attempt.attempt_id: c for c in incoming.creates}
    was, stays = _recorded(outgoing), _recorded(incoming)
    judged = (
        _lost(c, index.get(ident), (ident in was, ident in stays))
        for c in outgoing.creates
        for ident in (c.attempt.attempt_id,)
    )
    return tuple(lost for lost in judged if lost is not None)
