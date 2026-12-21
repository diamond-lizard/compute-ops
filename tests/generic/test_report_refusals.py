#!/usr/bin/env python3
# Check that a report refuses an unproven account and a malformed live row.
"""Nothing is guessed: an unproven or unreadable listing fails the report with 3."""

import json
from typing import TYPE_CHECKING

import pytest
from common_report_support import OURS, TOOL, report_of, seen
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok
from report_inventory_rows import batch
from report_inventory_support import Script
from resource_fixtures import adopted
from state_support import ACCOUNT
from vast_report_support import page

from compute_ops.core.reports.inventory_results import Coverage
from compute_ops.core.reports.report_service import build_report
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.provider_failures import FailureCause, ProviderFailure
from compute_ops.providers.base.verified_account import VerifiedAccount
from compute_ops.providers.vast.report_inventory import report_inventory

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from state_fixtures import Bound

INSTANCE, VOLUME = ResourceKind.INSTANCE, ResourceKind.VOLUME
FAILED = Coverage.FAILED
MALFORMED: list[dict[str, object]] = [{"id": "9"}, {"id": True}, {"id": 1.5}]
MALFORMED += [{"id": -1}, {}]


@pytest.mark.parametrize(
    "proof",
    [
        VerifiedAccount("vast", "somebody-else", 1),
        ProviderFailure(FailureCause.OWNER_PROOF_UNAVAILABLE),
    ],
    ids=["another-account", "unverified"],
)
def test_an_unproven_account_is_never_listed_and_fails_the_report(
    installed_bound: Bound, proof: VerifiedAccount | ProviderFailure
) -> None:
    adopted(installed_bound, "21", INSTANCE)
    script = Script("vast", proof, batch(seen("21", OURS)), batch())
    found = report_of(installed_bound.root, script)
    assert script.calls == ["access"]
    assert found.issues == ()
    assert (found.status_exit, found.reconcile_exit) == (3, 3)


@pytest.mark.parametrize("row", MALFORMED)
@pytest.mark.parametrize("kind", [INSTANCE, VOLUME])
def test_a_malformed_live_identifier_fails_its_listing_and_is_not_guessed(
    installed_bound: Bound, kind: ResourceKind, row: dict[str, object]
) -> None:
    named = {"actual_status": "running", "label": OURS, "name": OURS, **row}
    rows = [named] if kind is INSTANCE else []
    volumes = [named] if kind is VOLUME else []
    transport = ScriptedTransport(
        [ok(page(rows, len(rows))), ok(json.dumps({"volumes": volumes}))]
    )
    source = report_inventory(scripted_client(transport), lambda _: ACCOUNT)
    found = build_report(installed_bound.root, (source,), TOOL)
    failed = [(p.kind, p.cause) for p in found.provider_errors if p.coverage is FAILED]
    assert failed == [(kind, FailureCause.UNREADABLE_RESPONSE)]
    assert found.resources == ()
    assert (found.status_exit, found.reconcile_exit) == (3, 3)
