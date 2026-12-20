#!/usr/bin/env python3
# Exercise one injected identity across the rental and inventory boundaries.
"""A dispatched label belongs to only its exact tool and attempt namespace."""

from dataclasses import replace
from typing import TYPE_CHECKING

from fake_access import EchoTransport, access_in, reopened
from fake_client import scripted_client
from fake_rental import CREATED, offer_answer, request
from fake_transport import ok
from report_support import OURS, client_for, listed

from compute_ops.core.confirmation import Confirmation
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY
from compute_ops.providers.vast.reconcile import reconcile
from compute_ops.providers.vast.rent import rent_named_offer

if TYPE_CHECKING:
    from pathlib import Path


def test_injected_identity_labels_creates_and_filters_inventory(tmp_path: Path) -> None:
    tool = replace(DEFAULT_TOOL_IDENTITY, label_prefix="compute")
    access, bound, _ = access_in(tmp_path)
    transport = EchoTransport([ok(offer_answer()), ok(offer_answer()), ok(CREATED)])
    rented = rent_named_offer(
        scripted_client(transport),
        replace(access, tool=tool),
        request(),
        Confirmation(given_in_advance=True),
    )
    assert rented.attempt_id is not None
    assert transport.label == rented.target.label == f"compute_{rented.attempt_id}"

    instances = [
        listed(4242, transport.label),
        listed(2, OURS),
        listed(3, "compute_01"),
    ]
    report = reconcile(
        client_for(instances, [{"id": 4, "name": OURS}]),
        replace(reopened(bound), tool=tool),
    )
    assert [(row.kind, row.vast_id) for row in report.live] == [("instance", 4242)]
    assert report.vanished == report.unattributable == ()
