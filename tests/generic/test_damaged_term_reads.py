#!/usr/bin/env python3
# Check that stored terms which cannot be rebuilt are named as a damaged record.
"""Each case damages one amount of a real rental's rows."""

from typing import TYPE_CHECKING

import pytest
from destroy_records import fresh_rental
from destroy_support import site
from restore_preflight_support import active_database, damage
from state_fixtures import viewed

from compute_ops.core.state.damaged_record import UnreadableRecordError
from compute_ops.core.state.term_reads import read_terms
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

_OUTBOUND = (
    "UPDATE instance_terms SET outbound_mode = 'published', "
    "outbound_rate = 'x', outbound_unit = 'GB'"
)


@pytest.mark.parametrize(
    ("kind", "sql"),
    [
        (ResourceKind.INSTANCE, "UPDATE instance_terms SET hourly_rate = 'x'"),
        (ResourceKind.INSTANCE, "UPDATE instance_terms SET inbound_rate = 'x'"),
        (ResourceKind.INSTANCE, _OUTBOUND),
        (ResourceKind.VOLUME, "UPDATE volume_terms SET price_per_gb_month = 'x'"),
        (ResourceKind.VOLUME, "UPDATE volume_terms SET quoted_hourly = 'x'"),
        (ResourceKind.VOLUME, "UPDATE volume_terms SET quoted_hourly = NULL"),
    ],
)
def test_an_unreadable_amount_is_an_unreadable_record(
    tmp_path: Path, kind: ResourceKind, sql: str
) -> None:
    place = site(tmp_path / "s")
    fresh_rental(place)
    root = place.access.root
    damage(active_database(root), sql)
    with viewed(root) as db:
        query = "SELECT attempt_id FROM attempt WHERE kind = ?"
        attempt = db.execute(query, (kind.value,)).fetchone()[0]
        with pytest.raises(UnreadableRecordError) as refused:
            read_terms(db, attempt, kind)
    assert isinstance(refused.value.__cause__, ValueError)
    said = f"The accepted terms of creation attempt {attempt} cannot be read"
    assert str(refused.value) == said
