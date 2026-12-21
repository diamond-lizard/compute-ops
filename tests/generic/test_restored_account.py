#!/usr/bin/env python3
# Check the account verifier runs once per status run, on the run's own client.
"""The verifier is the checked path's callable; its answer is reused, even a refusal."""

from typing import TYPE_CHECKING

import pytest
from restored_support import GOOD, VIEW, assert_strict, provider
from retrieval_support import KEY_PATH

from compute_ops.core.reconcile_types import Reconciliation, ResourceView
from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.vast.report_instance_source import report_run
from compute_ops.providers.vast.status_view import status_rows
from compute_ops.providers.vast.vast_errors import VastApiError

pytest_plugins = ("carried_pin_fixtures",)

if TYPE_CHECKING:
    from retrieval_support import Pinned

    from compute_ops.providers.base.verified_account import VerifiedAccount
    from compute_ops.providers.vast.vast_client import VastClient

VOLUME = ResourceView(ResourceKind.VOLUME, "volume-1", ResourceId("vast", "55"), 1)
TWICE = Reconciliation(live=(VIEW, VOLUME, VIEW))


class RaisingVerifier:
    """A verifier whose provider call fails, counting how often it is asked."""

    def __init__(self) -> None:
        """Start with no calls."""
        self.calls = 0

    def __call__(self, client: VastClient) -> VerifiedAccount:
        """Fail as a refused provider call does."""
        self.calls += 1
        raise VastApiError(str(client))


def test_the_account_is_proven_once_through_the_runs_own_client(
    cloned_pin: Pinned,
) -> None:
    held = cloned_pin
    client, transport, verify = provider(GOOD, GOOD)
    rows = status_rows(report_run(client, verify), KEY_PATH, TWICE, held.lookup, 0)
    assert [row.get("endpoint_check") for row in rows] == [
        "confirmed",
        None,
        "confirmed",
    ]
    assert verify is not None
    assert verify.clients == [client]
    assert len(transport.requests) == len(rows) - 1


def test_a_refused_proof_is_remembered_and_keeps_the_saved_commands(
    cloned_pin: Pinned,
) -> None:
    held = cloned_pin
    client, _, verify = provider(GOOD, GOOD, proof=None)
    rows = status_rows(report_run(client, verify), KEY_PATH, TWICE, held.lookup, 0)
    assert verify is not None
    assert len(verify.clients) == 1
    for row in (rows[0], rows[2]):
        assert row["endpoint_check"] == "unverified"
        assert_strict(row["reach"], held, "ssh")


@pytest.mark.parametrize("rows", [1, 2])
def test_a_verifier_that_fails_gives_unverified_once(
    cloned_pin: Pinned, rows: int
) -> None:
    held = cloned_pin
    client, _, _ = provider(*([GOOD] * rows))
    failing = RaisingVerifier()
    report = Reconciliation(live=(VIEW,) * rows)
    run = report_run(client, failing)
    found = status_rows(run, KEY_PATH, report, held.lookup, 0)
    assert failing.calls == 1
    assert {row["endpoint_check"] for row in found} == {"unverified"}
    assert "not proven" in str(found[0]["endpoint_note"])
