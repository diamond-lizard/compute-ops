#!/usr/bin/env python3
# Adopt the listed instance 9 and read what the state then holds about it.
"""The listing and the operator are scripted; every read is of the real state."""

from typing import TYPE_CHECKING

from adoption_fixtures import Operator, named, run
from adoption_support import FakePort
from state_fixtures import viewed

from compute_ops.core.state.connections import connection
from compute_ops.core.state.history import archive
from compute_ops.core.state.history_eligibility import candidates
from compute_ops.core.state.installation import installation
from compute_ops.core.state.locks import writer
from compute_ops.core.state.snapshots import local_evidence
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from destroy_support import Site

    from compute_ops.core.adoption_types import AdoptionResult
    from compute_ops.core.state.locks import WriterLock

REMOVED = "was recorded here before and its record has since been removed"
_INSTANCE = ResourceKind.INSTANCE


def keep(place: Site, label: str, operator: Operator | None = None) -> AdoptionResult:
    """Adopt instance 9, listed with this label, answering at a terminal."""
    port = FakePort({(_INSTANCE, "9"): label})
    ask = (Operator() if operator is None else operator).confirmation()
    return run(place, port, named(_INSTANCE, "9"), ask)


def rows(place: Site, sql: str) -> list[tuple[object, ...]]:
    """Read plain rows from a fresh snapshot."""
    with viewed(place.bound.root) as db:
        return db.execute(sql).fetchall()


def current(place: Site) -> list[tuple[object, ...]]:
    """Return instance 9's record with its attempt's gone time and standing marks."""
    return rows(
        place,
        "SELECT s.provenance, s.label, a.gone_at, EXISTS (SELECT 1 FROM deletion d "
        "WHERE d.native_id = s.native_id AND d.outcome = 'gone' "
        "AND d.resolved_at IS NULL) FROM resource s "
        "LEFT JOIN attempt a USING (attempt_id) WHERE s.native_id = '9' "
        "AND s.kind = 'instance'",
    )


def kept(label: str) -> list[tuple[object, ...]]:
    """Spell the record of a kept instance: manual and not recorded as gone."""
    return [("manual", label, None, 0)]


def keep_and_check(place: Site, label: str, phrase: str) -> None:
    """Keep the instance, requiring the preview to tell its past and the cost."""
    operator = Operator()
    done = keep(place, label, operator)
    text = operator.shown.getvalue()
    assert f"This instance {phrase} and is listed again." in text
    assert "Keeping it lets rentals start again, and it keeps billing." in text
    assert "No earlier host key is trusted" in text
    assert done.resource.attempt_id is None
    assert current(place) == kept(label)
    assert rows(place, "SELECT count(*) FROM host_key") == [(0,)]


def _move(owner: WriterLock, op_id: str) -> None:
    stamp = local_evidence(owner.root).observed
    with installation(owner.root, owner) as tree, connection(tree.path, tree) as db:
        archive(db, stamp, op_id, 5000)


def archived(place: Site) -> None:
    """Archive every terminal operation; at least one must be eligible."""
    with writer(place.bound.root) as owner:
        with installation(owner.root, owner) as tree, connection(tree.path, tree) as db:
            found = candidates(db)
        assert found
        for op_id in found:
            _move(owner, op_id)
