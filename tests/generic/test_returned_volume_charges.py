#!/usr/bin/env python3
# Check an acknowledged, still listed instance needs only the charge acknowledgement.
"""Real state: the instance is recorded gone, listed again and then destroyed."""

from typing import TYPE_CHECKING

from attempt_support import FRESH
from resource_fixtures import live
from returned_volume_support import gone_rental
from state_fixtures import decided, viewed

from compute_ops.core.state.delete_evidence import DeleteReport, Reply
from compute_ops.core.state.delete_intent import Consent
from compute_ops.core.state.deletion_types import DeleteBudget
from compute_ops.core.state.deletions import Deletion
from compute_ops.core.state.locks import writer
from compute_ops.core.state.operation_effects import Receipt
from compute_ops.core.state.operation_handoff import debit, settle
from compute_ops.core.state.operations import begin
from compute_ops.core.state.outstanding import Obligation, outstanding
from compute_ops.core.state.resources import recorded
from compute_ops.providers.base.identity import ResourceId, ResourceKind

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site

INSTANCE = ResourceId("vast", "9"), ResourceKind.INSTANCE
VOLUME = ResourceId("vast", "11"), ResourceKind.VOLUME


def test_the_owed_volume_is_only_disclosed(installed_site: Site) -> None:
    gone_rental(installed_site, FRESH, "11", "9")
    bound = installed_site.bound
    with viewed(bound.root) as db:
        record = recorded(db, *INSTANCE)
        assert outstanding(db) == {VOLUME: Obligation.RESUME}
    assert record is not None
    consent = Consent(live(record), DeleteBudget(1, 30), confirmed=True)
    account = bound.account
    with writer(bound.root) as owner:
        intent = begin(owner, decided(owner, account, 40), consent)
        assert isinstance(intent, Deletion)
        spent = debit(owner, decided(owner, account, 41), intent, live(record))
        reply = Receipt(spent, DeleteReport(Reply.DELETED))
        settle(owner, decided(owner, account, 42), reply)
    with viewed(bound.root) as db:
        assert outstanding(db) == {
            INSTANCE: Obligation.DISCLOSE,
            VOLUME: Obligation.DISCLOSE,
        }
