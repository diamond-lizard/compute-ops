#!/usr/bin/env python3
# Run shared volume evidence checks without inventing Vast recovery guarantees.
"""Exact identity, name evidence and attachment evidence are independent."""

from typing import TYPE_CHECKING

import pytest
from fake_client import scripted_client
from fake_provider import FakeProvider
from inventory_cases import InventoryCase, fake_ref, fake_volume
from vast_inventory_case import vast_ref, volume_rows

from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.provider_observation import (
    CompleteNegative,
    ExactMatch,
    Inconclusive,
    Unlabelled,
)
from compute_ops.providers.vast.volume_inventory import (
    get_volume_info,
)
from compute_ops.providers.vast.volume_lookup import find_volume_info

if TYPE_CHECKING:
    from compute_ops.providers.base.provider_inventory import VolumeInfo
    from compute_ops.providers.base.provider_observation import LookupResult


def _find(case: InventoryCase, *, vast: bool) -> LookupResult[VolumeInfo]:
    if not vast:
        volumes = tuple(
            fake_volume(index, label) for index, label in enumerate(case.labels)
        )
        return FakeProvider(
            volumes=volumes, readable=case.readable, complete=case.complete
        ).find_volume_by_label("wanted")
    transport = volume_rows(case)
    observed = find_volume_info(scripted_client(transport), "wanted")
    assert [
        (req.method, req.url.rsplit("/api/", 1)[1]) for req in transport.requests
    ] == [("GET", "v0/volumes/")]
    return observed


@pytest.mark.parametrize("vast", [False, True], ids=["fake", "vast"])
@pytest.mark.parametrize(
    ("case", "expected"),
    [
        (InventoryCase(("wanted", "wanted")), Inconclusive.AMBIGUOUS_MATCH),
        (InventoryCase(("wanted",), complete=False), Inconclusive.INCOMPLETE_INVENTORY),
        (InventoryCase((), readable=False), Inconclusive.FAILED_READ),
    ],
)
def test_positive_volume_name_does_not_override_missing_evidence(
    case: InventoryCase,
    expected: Inconclusive,
    *,
    vast: bool,
) -> None:
    assert _find(case, vast=vast) is expected


@pytest.mark.parametrize("vast", [False, True], ids=["fake", "vast"])
def test_an_unnamed_volume_stands_only_in_the_way_of_a_negative(*, vast: bool) -> None:
    observed = _find(InventoryCase(("wanted", None)), vast=vast)
    assert isinstance(observed, ExactMatch)
    assert observed.value.label == "wanted"
    without = _find(InventoryCase((None,)), vast=vast)
    assert isinstance(without, Unlabelled)
    assert len(without.ids) == 1


@pytest.mark.parametrize("vast", [False, True], ids=["fake", "vast"])
def test_a_whole_listing_gives_one_match_or_a_negative(*, vast: bool) -> None:
    observed = _find(InventoryCase(("wanted",)), vast=vast)
    assert isinstance(observed, ExactMatch)
    assert observed.value.label == "wanted"
    assert _find(InventoryCase(("wanted-extra",)), vast=vast) == CompleteNegative()


@pytest.mark.parametrize("vast", [False, True], ids=["fake", "vast"])
def test_exact_volume_identity_does_not_manufacture_attachment_evidence(
    *, vast: bool
) -> None:
    ref = vast_ref(1) if vast else fake_ref(ResourceKind.VOLUME, 1)
    if vast:
        transport = volume_rows(InventoryCase(("other", "wanted")))
        observed = get_volume_info(scripted_client(transport), ref)
    else:
        observed = FakeProvider(
            volumes=(fake_volume(0, "other"), fake_volume(1, "wanted"))
        ).get_volume(ref)
    assert isinstance(observed, ExactMatch)
    assert observed.value.ref == ref
    assert observed.value.label == "wanted"
    assert observed.value.attached_instances == (None if vast else ())
