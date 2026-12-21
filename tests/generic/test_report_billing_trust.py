#!/usr/bin/env python3
# Check that unproven accounts, failed kinds and local changes never mix evidence.
"""No ledger is read for an unproven provider; a changed frame refuses the report."""

from typing import TYPE_CHECKING

import pytest
from common_report_support import broken
from report_billing_ledgers import INSTANCE, Ledgers, with_ledger
from report_billing_support import explicit, listing, states
from report_inventory_rows import batch
from report_inventory_support import Script
from resource_fixtures import adopted
from state_support import ACCOUNT

from compute_ops.core.reports.inventory_results import Coverage, Reason
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.verified_account import VerifiedAccount

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from state_fixtures import Bound


def test_a_proof_for_another_account_is_never_trusted_to_read_charges(
    installed_bound: Bound,
) -> None:
    kept = adopted(installed_bound, "0021", INSTANCE)
    wrong = VerifiedAccount("vast", "somebody-else", 1)
    script = Script("vast", wrong, batch(listing(kept)))
    reader = Ledgers()
    report = explicit(installed_bound.root, with_ledger(script, reader))
    assert reader.asked == []
    assert states(report) == [("vast", None, "unavailable")]
    assert [p.reason for p in report.provider_errors] == [Reason.ACCOUNT_MISMATCH]
    assert report.status_exit == 3


def test_a_failed_neighbouring_kind_does_not_stop_reading_the_listed_kind(
    installed_bound: Bound,
) -> None:
    kept = adopted(installed_bound, "0021", INSTANCE)
    script = Script("vast", ACCOUNT, batch(listing(kept)), broken())
    reader = Ledgers()
    report = explicit(installed_bound.root, with_ledger(script, reader))
    assert reader.natives() == ["0021"]
    assert states(report) == [("vast", "0021", "available")]
    assert [(p.kind, p.coverage) for p in report.provider_errors] == [
        (ResourceKind.VOLUME, Coverage.FAILED)
    ]
    assert report.status_exit == 3


def test_a_local_change_during_a_ledger_read_refuses_the_whole_report(
    installed_bound: Bound,
) -> None:
    kept = adopted(installed_bound, "0021", INSTANCE)
    script = Script("vast", ACCOUNT, batch(listing(kept)))
    reader = Ledgers(during=lambda: adopted(installed_bound, "0022", INSTANCE))
    with pytest.raises(StateError):
        explicit(installed_bound.root, with_ledger(script, reader))
    assert reader.natives() == ["0021"]
