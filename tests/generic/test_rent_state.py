#!/usr/bin/env python3
# Check a rental leaves one operation with its quotes and links, with make pytest.
"""Every claim is read back from a real disposable installation, also on reopen."""

from typing import TYPE_CHECKING

from fake_rental import CREATED, INSTANCE, MADE_VOLUME_ID, VOLUME, offer_answer
from fake_transport import ok
from rent_support import fresh, rent
from state_fixtures import viewed

from compute_ops.core.labels import parse_label
from compute_ops.core.state.locks import writer
from compute_ops.core.state.readiness import readiness
from compute_ops.core.state.resource_inventory import recorded_all
from compute_ops.core.state.snapshots import local_evidence
from compute_ops.core.state.term_reads import accepted_terms, attached_volume
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

LEGACY = {"instances.json", "volumes.json", "attempts.json", "host-keys.json"}


def test_one_operation_records_the_charged_quotes_and_linked_ids(
    tmp_path: Path,
) -> None:
    case = fresh(tmp_path)
    with viewed(case.root) as db:
        machine, volume = recorded_all(db)
        assert machine.target.kind is ResourceKind.INSTANCE
        assert accepted_terms(db, machine) == INSTANCE
        assert accepted_terms(db, volume) == VOLUME
        mine = ResourceId("vast", str(MADE_VOLUME_ID))
        assert attached_volume(db, machine.attempt_id or "") == mine
        assert db.execute("SELECT count(*) FROM operation").fetchone() == (1,)
        link = db.execute("SELECT fresh_attempt_id FROM instance_terms").fetchone()
        assert link == (volume.attempt_id,)
        ready = readiness(db, machine.attempt_id or "")
        assert (ready.volume, ready.mount_path) == (mine, "/volume")
        for resource in (machine, volume):
            assert resource.attempt_id is not None
            assert (
                parse_label("compute_ops", resource.target.label) == resource.attempt_id
            )


def test_a_rental_without_a_volume_links_and_mounts_nothing(tmp_path: Path) -> None:
    case = rent(tmp_path, [ok(offer_answer()), ok(CREATED)])
    with viewed(case.root) as db:
        ready = readiness(db, case.rented.attempt_id or "")
        assert (ready.volume, ready.mount_path) == (None, None)
        assert db.execute("SELECT count(*) FROM attempt").fetchone() == (1,)


def test_the_writer_is_held_from_the_first_record_to_the_last_send(
    tmp_path: Path,
) -> None:
    case = fresh(tmp_path)
    assert case.transport.held == [False, False] + [True] * 6
    assert case.owner.calls == 1
    assert len(list((case.root / "active" / "operations").glob("*.lock"))) == 1
    with writer(case.root):
        pass


def test_no_legacy_file_is_emitted_on_first_use_or_reopen(tmp_path: Path) -> None:
    case = fresh(tmp_path)
    for _ in range(2):
        assert not list(case.root.rglob("*.json"))
        assert not {path.name for path in case.root.rglob("*")} & LEGACY
        assert not (case.root / "known-hosts").exists()
        with writer(case.root):
            local_evidence(case.root)
