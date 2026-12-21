#!/usr/bin/env python3
# Check a later rent's recheck of earlier rentals against real disposable state.
"""Exact matches are adopted once; negatives, releases and strangers change nothing."""

from typing import TYPE_CHECKING

import pytest
from create_attempt_support import Lookup, exact
from rental_later_recovery_support import interrupted, recover, rows
from state_fixtures import committed

from compute_ops.core.rental_recovery_report import Rechecked
from compute_ops.core.state.locks import writer
from compute_ops.core.state.release_evidence import ReleaseReason, Settlement
from compute_ops.core.state.settlement import release_attempt
from compute_ops.providers.base import provider_observation as obs
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.verified_account import VerifiedAccount

if TYPE_CHECKING:
    from pathlib import Path

    from state_fixtures import Bound

TABLES = ("attempt", "resource", "rental", "operation", "deletion")


def state(bound: Bound) -> list[list[tuple[object, ...]]]:
    return [rows(bound, f"SELECT * FROM {name}") for name in TABLES]  # noqa: S608


@pytest.mark.parametrize("stage", ["sent", "volume"])
def test_exact_match_is_recorded_on_the_original_attempt(
    tmp_path: Path, stage: str
) -> None:
    bound = interrupted(tmp_path, stage)
    found, _ = recover(bound, Lookup([exact("77")]))
    (item,) = found.handled
    assert [seen.outcome for seen in item.rechecks] == [Rechecked.ADOPTED]
    assert rows(bound, "SELECT provenance FROM resource") == [("recovered",)]
    assert rows(bound, "SELECT status FROM attempt") == [("confirmed",)]
    assert rows(bound, "SELECT cleanup_policy FROM rental") == [("required",)]


@pytest.mark.parametrize(
    ("stage", "answer", "outcome"),
    [
        ("instance", obs.CompleteNegative(), Rechecked.ABSENT),
        ("volume", obs.Inconclusive.LABELS_UNAVAILABLE, Rechecked.UNDECIDED),
    ],
)
def test_negative_or_unreadable_lookup_changes_nothing(
    tmp_path: Path, stage: str, answer: obs.CompleteNegative, outcome: Rechecked
) -> None:
    bound = interrupted(tmp_path, stage)
    before = state(bound)
    found, port = recover(bound, Lookup([answer]))
    (item,) = found.handled
    assert [seen.outcome for seen in item.rechecks] == [outcome]
    assert item.unresolved
    assert state(bound) == before
    assert port.looked == []


@pytest.mark.parametrize(
    ("how", "skipped"), [("account", ["no verified provider"]), ("restored", [])]
)
def test_foreign_authority_is_never_looked_up(
    tmp_path: Path, how: str, skipped: list[str]
) -> None:
    bound = interrupted(tmp_path, "volume")
    proof = VerifiedAccount("vast", "0002:other", bound.account.verified_at)
    if how == "restored":
        proof = bound.account
        with writer(bound.root) as owner, committed(owner, proof) as db:
            db.execute("UPDATE operation SET origin_installation = 'elsewhere'")
    before, lookup = state(bound), Lookup([exact("77")])
    found, _ = recover(bound, lookup, proof)
    assert [item.skipped for item in found.handled] == skipped
    assert lookup.calls == []
    assert state(bound) == before


def test_released_label_reappearing_is_reported_only(tmp_path: Path) -> None:
    bound = interrupted(tmp_path, "volume")
    sql = "SELECT attempt_id, label FROM attempt"
    attempt_id, label = (str(value) for value in rows(bound, sql)[0])
    kind, why = ResourceKind.VOLUME, ReleaseReason.SETTLEMENT
    ask = Settlement(attempt_id, kind, label, negative=True, decision=why)
    with writer(bound.root) as owner, committed(owner, bound.account) as db:
        release_attempt(db, bound.account, ask, 50)
    before = state(bound)
    found, _ = recover(bound, Lookup([exact("77")]))
    (late,) = found.late
    assert (late.kind, late.label, late.found.native_id) == (kind, label, "77")
    assert late.release.reason is why
    assert found.handled == ()
    assert found.unchecked == 0
    assert state(bound) == before
