#!/usr/bin/env python3
# Classify recorded resources a verified listing no longer shows, and failed destroys.
"""Absence needs a bound, verified, complete listing of that exact kind."""

from typing import TYPE_CHECKING

import pytest
from report_inventory_rows import batch
from report_inventory_support import Script
from report_issue_support import (
    THEIRS,
    delete_in_flight,
    issues_for,
    seen_instance,
    seen_volume,
)
from resource_fixtures import adopted
from state_support import ACCOUNT

from compute_ops.core.reports.issues import IssueType
from compute_ops.core.state.locks import writer
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.provider_failures import FailureCause, ProviderFailure
from compute_ops.providers.base.provider_outcomes import ProviderCallError
from compute_ops.providers.base.verified_account import VerifiedAccount

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from report_inventory_support import Answer
    from state_fixtures import Bound

    from compute_ops.providers.base.provider_inventory import InstanceInfo

INSTANCE, VOLUME = ResourceKind.INSTANCE, ResourceKind.VOLUME
ERROR = ProviderCallError(ProviderFailure(FailureCause.SERVER), "unavailable")
OTHER = VerifiedAccount("vast", "someone-else", 1)


def test_a_missing_record_is_unexpected_and_joins_by_kind(
    installed_bound: Bound,
) -> None:
    item = adopted(installed_bound, "21", INSTANCE)
    script = Script(
        "vast",
        ACCOUNT,
        batch(seen_instance("22", THEIRS)),
        batch(seen_volume("21")),
    )
    (found,) = issues_for(installed_bound.root, script)
    expected = (IssueType.UNEXPECTED_DISAPPEARANCE, INSTANCE, item.target.identity)
    assert (found.type, found.kind, found.ref) == expected
    assert (found.provider, found.attempt_id, found.delete_id) == ("vast", None, None)
    assert found.action


def test_presence_by_id_holds_even_under_a_foreign_label(
    installed_bound: Bound,
) -> None:
    adopted(installed_bound, "21", INSTANCE)
    script = Script("vast", ACCOUNT, batch(seen_instance("21", THEIRS)))
    assert issues_for(installed_bound.root, script) == ()


@pytest.mark.parametrize(
    ("kind", "proof", "instances"),
    [
        (INSTANCE, ACCOUNT, batch(complete=False)),
        (INSTANCE, ACCOUNT, ERROR),
        (INSTANCE, OTHER, batch()),
        (VOLUME, ACCOUNT, batch()),
    ],
    ids=["partial", "failed", "unverified-account", "unsupported-kind"],
)
def test_absence_is_never_inferred_without_complete_verified_coverage(
    installed_bound: Bound,
    kind: ResourceKind,
    proof: VerifiedAccount,
    instances: Answer[InstanceInfo],
) -> None:
    adopted(installed_bound, "21", kind)
    script = Script("vast", proof, instances)
    assert issues_for(installed_bound.root, script) == ()


def test_only_an_active_delete_explains_a_missing_record(
    installed_bound: Bound,
) -> None:
    root = installed_bound.root
    item = adopted(installed_bound, "21", INSTANCE)
    with writer(root) as owner:
        delete_in_flight(owner, installed_bound, item)
        assert issues_for(root, Script("vast", ACCOUNT, batch())) == ()
    (found,) = issues_for(root, Script("vast", ACCOUNT, batch()))
    assert (found.type, found.ref) == (
        IssueType.GONE_AFTER_DESTROY,
        item.target.identity,
    )
