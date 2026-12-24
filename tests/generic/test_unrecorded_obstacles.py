#!/usr/bin/env python3
# Check that a refused adoption names what has to happen first.
"""Real state and writer; records and attempts come from production writes."""

from typing import TYPE_CHECKING

from operation_support import start, update
from resource_fixtures import absent, live
from returned_adoption_support import manual_record
from returned_listing_support import showing
from returned_scene_support import deleted_record, scene_for
from state_support import ACCOUNT
from unrecorded_support import blocked

from compute_ops.core.rent_returned import check_returned
from compute_ops.core.state.attempts import mark_unclear
from compute_ops.core.state.locks import writer

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site


def test_an_unlisted_record_with_the_label_has_to_be_forgotten_first(
    installed_site: Site,
) -> None:
    record = manual_record(installed_site)
    row = ("55", record.target.label)
    text = blocked(installed_site, row)
    assert "still records instance vast:9, which is not listed" in text
    assert "'compute-ops forget --instance vast:9' first" in text
    assert "keep it with" not in text
    absent(installed_site.bound, live(record), 20, forget=True)
    assert "keep it with" in blocked(installed_site, row)


def test_an_unresolved_attempt_naming_the_instance_has_to_be_settled_first(
    installed_site: Site,
) -> None:
    label = deleted_record(installed_site)
    with writer(installed_site.bound.root) as owner:
        sent = start(owner)
        with update(owner) as db:
            mark_unclear(db, ACCOUNT, sent.attempt_id, 3, "9")
    scene = scene_for(installed_site, showing(("9", label)))
    account = installed_site.bound.account
    (text,) = check_returned(scene.access, scene.listing, account).stops
    command = f"'compute-ops forget --rental-attempt {sent.attempt_id}'"
    assert f"unresolved rental attempt {sent.attempt_id} names it" in text
    assert command in text
    assert "keep it with" not in text
