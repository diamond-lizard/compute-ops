#!/usr/bin/env python3
# Check manual adoption outside recovery records one live target and nothing else.
"""Both kinds on real state: provenance, unknown costs, no trust, no provider change."""

from decimal import Decimal
from typing import TYPE_CHECKING

import pytest
from adoption_fixtures import Operator, named, restored_other, run, unanswered
from adoption_recovery_support import facts
from adoption_support import LABEL, FakePort
from destroy_support import site
from state_fixtures import viewed

from compute_ops.core.recovery_permissions import recovery_pending
from compute_ops.core.state.adoption_lookup import Disposition
from compute_ops.core.state.pins import host_key
from compute_ops.core.state.resources import Provenance, recorded
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

KINDS = [(ResourceKind.INSTANCE, "9"), (ResourceKind.VOLUME, "11")]


@pytest.mark.parametrize(("kind", "native"), KINDS)
def test_a_live_unrecorded_target_is_adopted_with_manual_provenance(
    tmp_path: Path, kind: ResourceKind, native: str
) -> None:
    place = site(tmp_path)
    rates = {(kind, native): Decimal("0.45")}
    port = FakePort({(kind, native): LABEL}, rates=rates)
    operator = Operator()
    done = run(place, port, named(kind, native), operator.confirmation())
    assert (done.disposition, done.recovery_pending) == (Disposition.MANUAL, False)
    assert done.exposure.hourly == Decimal("0.45")
    saved = done.resource
    assert (saved.provenance, saved.attempt_id) == (Provenance.MANUAL, None)
    assert saved.target.label == LABEL
    with viewed(place.bound.root) as db:
        assert recorded(db, ResourceId("vast", native), kind) == saved
        assert db.execute("SELECT count(*) FROM attempt").fetchone() == (0,)
        assert db.execute("SELECT count(*) FROM readiness").fetchone() == (0,)
        assert (saved.slot is None) == (kind is ResourceKind.VOLUME)
        assert saved.slot is None or host_key(db, saved.slot) is None
    assert not recovery_pending(place.bound.root)


@pytest.mark.parametrize(("kind", "native"), KINDS)
def test_the_preview_names_the_target_label_charges_and_missing_evidence(
    tmp_path: Path, kind: ResourceKind, native: str
) -> None:
    place = site(tmp_path)
    port, operator = FakePort({(kind, native): LABEL}), Operator()
    done = run(place, port, named(kind, native), operator.confirmation())
    text = operator.shown.getvalue()
    assert f"{kind.value} vast:{native} (label {LABEL})" in text
    assert "Disposition: manual" in text
    assert "Charges: unknown; the provider showed no rate" in text
    assert "creation history, accepted prices" in text
    assert "Nothing at the provider is created, changed" in text
    assert done.exposure.hourly is None


@pytest.mark.parametrize(("kind", "native"), KINDS)
def test_the_provider_is_only_read_before_and_again_after_the_answer(
    tmp_path: Path, kind: ResourceKind, native: str
) -> None:
    place = site(tmp_path)
    port = FakePort({(kind, native): LABEL})
    before = facts(place)
    run(place, port, named(kind, native), Operator().confirmation())
    assert sorted(port.calls) == ["exposure"] * 2 + ["find"] * 2 + ["find_label"] * 2
    assert facts(place) != before


@pytest.mark.parametrize("given", [True, False])
def test_a_missing_answer_is_refused_before_the_account_is_verified(
    tmp_path: Path, *, given: bool
) -> None:
    assert unanswered(site(tmp_path), given_in_advance=given) == (0, "")


@pytest.mark.parametrize(("kind", "native"), KINDS)
def test_a_restored_attempt_from_another_tool_identity_is_never_adopted(
    tmp_path: Path, kind: ResourceKind, native: str
) -> None:
    place, attempt = restored_other(tmp_path, kind)
    before = facts(place)
    port = FakePort({(kind, native): attempt.label})
    with pytest.raises(StateError, match="complete tool label"):
        run(place, port, named(kind, native), Operator().confirmation())
    assert facts(place) == before
