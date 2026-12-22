#!/usr/bin/env python3
# Check the preview keeps stored accepted terms apart from the live exposure.
"""Real restored attempts and instances; manual adoption has no accepted terms."""

from decimal import Decimal
from typing import TYPE_CHECKING

import pytest
from adoption_fixtures import Operator, named, run
from adoption_recovery_support import restored_incomplete, restored_unresolved
from adoption_support import LABEL, FakePort
from attempt_support import INSTANCE, VOLUME
from destroy_support import site
from state_fixtures import viewed

from compute_ops.core.state.term_reads import accepted_terms
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.terms import Quote

HOST, DISK = ResourceKind.INSTANCE, ResourceKind.VOLUME
LIVE = Decimal("0.99")
STORED = {
    HOST: ["compute 0.012345678901234567890123456789 USD/hour"],
    DISK: ["storage 0.09 USD/GB-month", "storage 0.001 USD/hour"],
}


def line(operator: Operator, head: str) -> str:
    """Return the one preview line that carries ``head``."""
    (found,) = [x for x in operator.shown.getvalue().splitlines() if head in x]
    return found


@pytest.mark.parametrize(
    ("kind", "native", "quote"), [(HOST, "9", INSTANCE), (DISK, "11", VOLUME)]
)
def test_a_restored_attempts_stored_terms_are_not_the_live_rate(
    tmp_path: Path, kind: ResourceKind, native: str, quote: Quote
) -> None:
    place, attempt = restored_unresolved(tmp_path, kind)
    assert attempt.quote == quote
    port = FakePort({(kind, native): attempt.label}, rates={(kind, native): LIVE})
    operator = Operator()
    run(place, port, named(kind, native), operator.confirmation())
    stored, now = line(operator, "Accepted terms:"), line(operator, "Charges:")
    assert all(rate in stored for rate in STORED[kind])
    assert f"offer {quote.handle}, attempt {attempt.attempt_id}" in stored
    assert "0.99" not in stored
    assert "0.99 USD per hour as shown now" in now


def test_a_retained_instance_shows_known_zero_and_not_applicable_terms(
    tmp_path: Path,
) -> None:
    place, found = restored_incomplete(tmp_path)
    with viewed(place.bound.root) as db:
        assert accepted_terms(db, found) == INSTANCE
    port, operator = FakePort({(HOST, "9"): found.target.label}), Operator()
    run(place, port, named(HOST, "9"), operator.confirmation())
    stored = line(operator, "Accepted terms:")
    assert "inbound 0 USD/GB" in stored
    assert "outbound not applicable" in stored
    assert line(operator, "Charges:").endswith("the provider showed no rate for it")
    assert "SSH readiness, host-key pin" in line(operator, "Missing evidence:")


@pytest.mark.parametrize(("kind", "native"), [(HOST, "9"), (DISK, "11")])
def test_a_manual_adoption_has_no_accepted_terms_and_creates_none(
    tmp_path: Path, kind: ResourceKind, native: str
) -> None:
    place = site(tmp_path)
    port = FakePort({(kind, native): LABEL}, rates={(kind, native): LIVE})
    operator = Operator()
    run(place, port, named(kind, native), operator.confirmation())
    stored = line(operator, "Accepted terms:")
    assert "none; a manual adoption has no accepted terms" in stored
    assert "0.99 USD per hour as shown now" in line(operator, "Charges:")
    with viewed(place.bound.root) as db:
        assert db.execute("SELECT count(*) FROM attempt").fetchone() == (0,)
