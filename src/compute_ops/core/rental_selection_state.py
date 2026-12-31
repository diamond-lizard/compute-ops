#!/usr/bin/env python3
# Read local state around a selection: recovery, reuse risk, origin and ownership.
"""Every read is a short, read-only snapshot; no provider call happens inside one."""

from dataclasses import replace
from typing import TYPE_CHECKING

from compute_ops.core.blacklist_refusal import require_unlisted
from compute_ops.core.rental_ownership_notes import bought_terms, ownership_warnings
from compute_ops.core.rental_selection_key import require_bound
from compute_ops.core.rental_selection_types import Refusal, refuse
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.recovery import require_normal
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.transactions import stamp
from compute_ops.core.state.volume_risk import require_reusable

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.rental_selection_capacity import Confirmed
    from compute_ops.core.rental_selection_types import PreparedRental, VolumeChoice
    from compute_ops.core.state.transactions import Stamp
    from compute_ops.core.state_access import StateAccess

_ORIGIN = (
    "SELECT a.label FROM attempt a JOIN operation o USING (op_id) "
    "WHERE a.op_id = ? AND a.provider = ? AND a.kind = 'volume' "
    "AND a.status = 'confirmed' AND a.result_id = ? AND a.handle = ? "
    "AND a.gone_at IS NULL AND o.purpose = 'rental' AND o.origin_installation = ?"
)


def normal(db: sqlite3.Connection) -> None:
    """Refuse selection while restoration recovery is pending."""
    try:
        require_normal(db)
    except StateError as error:
        refuse(Refusal.STATE, str(error))


def _origin(
    db: sqlite3.Connection, choice: VolumeChoice, rental_id: str, home: str
) -> None:
    ref, terms, info = choice.attach, choice.terms, choice.info
    if ref is None or terms is None or info is None:
        refuse(Refusal.VOLUME, "no confirmed fresh volume to attach")
    key = (rental_id, ref.provider, ref.native_id, terms.handle, home)
    found = db.execute(_ORIGIN, key).fetchone()
    if found is None or info.label != found[0]:
        refuse(
            Refusal.VOLUME, "not this rental's confirmed volume, or its label differs"
        )


def _reserve(
    db: sqlite3.Connection,
    choice: VolumeChoice | None,
    confirmed: Confirmed | None,
    names: tuple[str, str],
) -> VolumeChoice | None:
    if choice is None or choice.attach is None:
        return choice
    rental_id = confirmed.rental_id if confirmed else None
    try:
        require_reusable(db, choice.attach, rental_id=rental_id)
    except StateError as error:
        refuse(Refusal.VOLUME, str(error))
    if rental_id is not None:
        _origin(db, choice, rental_id, names[1])
    label = choice.info.label if choice.info else None
    notes = ownership_warnings(db, choice.attach, label, names[0])
    bought = bought_terms(db, choice.attach)
    return replace(choice, warnings=notes, bought=bought)


def settle(
    access: StateAccess,
    before: Stamp,
    prepared: PreparedRental,
    confirmed: Confirmed | None,
) -> PreparedRental:
    """Recheck local state and the blacklist; add reuse verdicts."""
    with installation(access.root) as tree, snapshot(tree) as db:
        now = stamp(db)
        normal(db)
        require_unlisted(db, prepared.offer, access.tool.command_name)
        if now != before:
            refuse(Refusal.STATE, "local state changed during selection; start again")
        require_bound(db, prepared.proof)
        names = (access.tool.label_prefix, now.installation_id)
        choice = _reserve(db, prepared.volume, confirmed, names)
    return replace(prepared, volume=choice)
