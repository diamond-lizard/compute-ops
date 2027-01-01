#!/usr/bin/env python3
# Check which damage of stored instance terms reads as unknown and which refuses.
"""Each case damages a real rental's rows; nothing is ever rewritten."""

from typing import TYPE_CHECKING

import pytest
from damaged_rate_support import (
    ALL,
    DISK,
    HOURLY,
    INBOUND,
    saved_rates,
    unchecked,
)
from destroy_records import fresh_rental
from destroy_support import site
from restore_preflight_support import active_database, damage
from state_fixtures import viewed

from compute_ops.core.state.damaged_price import damaged_rates
from compute_ops.core.state.damaged_record import UnreadableRecordError
from compute_ops.core.state.term_reads import read_terms
from compute_ops.core.state.terms import InstanceTerms
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

_OUTBOUND = (
    "UPDATE instance_terms SET outbound_mode = 'published', "
    "outbound_rate = 'x', outbound_unit = 'GB'"
)
_ATTEMPT = "SELECT attempt_id FROM attempt WHERE kind = 'instance'"


@pytest.mark.parametrize(
    ("sql", "unknown"),
    [
        (HOURLY, ["hourly_rate"]),
        (INBOUND, ["inbound_rate"]),
        (_OUTBOUND, ["outbound_rate"]),
        (ALL, ["hourly_rate", "inbound_rate", "outbound_rate"]),
    ],
)
def test_a_damaged_rate_alone_reads_as_unknown(
    tmp_path: Path, sql: str, unknown: list[str]
) -> None:
    place = site(tmp_path / "s")
    fresh_rental(place)
    root = place.access.root
    damage(active_database(root), sql)
    before = saved_rates(root)
    with viewed(root) as db:
        attempt = db.execute(_ATTEMPT).fetchone()[0]
        terms = read_terms(db, attempt, ResourceKind.INSTANCE)
    assert isinstance(terms, InstanceTerms)
    assert damaged_rates(terms) == unknown
    assert terms.disk_gb == 64
    assert saved_rates(root) == before


def test_another_damaged_field_is_still_unreadable(tmp_path: Path) -> None:
    place = site(tmp_path / "s")
    fresh_rental(place)
    root = place.access.root
    unchecked(root, DISK)
    with viewed(root) as db:
        attempt = db.execute(_ATTEMPT).fetchone()[0]
        with pytest.raises(UnreadableRecordError) as refused:
            read_terms(db, attempt, ResourceKind.INSTANCE)
    assert isinstance(refused.value.__cause__, ValueError)
    said = f"The accepted terms of creation attempt {attempt} cannot be read"
    assert str(refused.value) == said
