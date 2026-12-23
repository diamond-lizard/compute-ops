#!/usr/bin/env python3
# Run the same instance evidence scenarios against two independent backends.
"""Recovery requires a unique label and a complete readable observation."""

from typing import TYPE_CHECKING
from urllib.parse import parse_qs, urlsplit

import pytest
from fake_client import scripted_client
from fake_provider import FakeProvider
from inventory_cases import InventoryCase, fake_instance, fake_ref
from vast_inventory_case import instance_pages, vast_ref

from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.provider_inventory import InstanceState
from compute_ops.providers.base.provider_observation import (
    CompleteNegative,
    ExactMatch,
    Inconclusive,
)
from compute_ops.providers.vast.instance_inventory import find_instance_info

if TYPE_CHECKING:
    from compute_ops.providers.base.provider_inventory import InstanceInfo
    from compute_ops.providers.base.provider_observation import LookupResult


def _find(case: InventoryCase, *, vast: bool) -> LookupResult[InstanceInfo]:
    if not vast:
        instances = tuple(
            fake_instance(index, label, known=case.state_known)
            for index, label in enumerate(case.labels)
        )
        fake = FakeProvider(
            instances=instances, readable=case.readable, complete=case.complete
        )
        return fake.find_by_label("wanted")
    transport = instance_pages(case)
    observed = find_instance_info(scripted_client(transport), "wanted")
    requests = transport.requests
    queries = [{"limit": ["25"]}]
    if case.readable and len(case.labels) >= 2:
        queries.append({"limit": ["25"], "after_token": ["page-two"]})
    assert [parse_qs(urlsplit(req.url).query) for req in requests] == queries
    assert {req.method for req in requests} == {"GET"}
    return observed


@pytest.mark.parametrize("vast", [False, True], ids=["fake", "vast"])
def test_only_the_full_label_on_the_last_page_matches(*, vast: bool) -> None:
    result = _find(InventoryCase(("wanted-extra", "wanted")), vast=vast)
    assert isinstance(result, ExactMatch)
    assert result.value.ref == (
        vast_ref(1) if vast else fake_ref(ResourceKind.INSTANCE, 1)
    )
    assert result.value.state is InstanceState.RUNNING
    assert result.value.endpoint is None


@pytest.mark.parametrize("vast", [False, True], ids=["fake", "vast"])
@pytest.mark.parametrize(
    ("case", "expected"),
    [
        (InventoryCase(("wanted-extra",)), CompleteNegative()),
        (InventoryCase(("wanted", "wanted")), Inconclusive.AMBIGUOUS_MATCH),
        (
            InventoryCase(("wanted", "other"), complete=False),
            Inconclusive.INCOMPLETE_INVENTORY,
        ),
        (InventoryCase((), complete=False), Inconclusive.INCOMPLETE_INVENTORY),
        (InventoryCase((), readable=False), Inconclusive.FAILED_READ),
    ],
)
def test_instance_label_evidence_does_not_collapse_to_absence(
    case: InventoryCase,
    expected: CompleteNegative | Inconclusive,
    *,
    vast: bool,
) -> None:
    assert _find(case, vast=vast) == expected


@pytest.mark.parametrize("vast", [False, True], ids=["fake", "vast"])
def test_an_unlabelled_neighbour_does_not_hide_the_match(*, vast: bool) -> None:
    assert isinstance(_find(InventoryCase(("wanted", None)), vast=vast), ExactMatch)


@pytest.mark.parametrize("vast", [False, True], ids=["fake", "vast"])
def test_an_unfamiliar_state_does_not_hide_the_labelled_instance(*, vast: bool) -> None:
    result = _find(InventoryCase(("wanted",), state_known=False), vast=vast)
    assert isinstance(result, ExactMatch)
    assert result.value.ref == (
        vast_ref(0) if vast else fake_ref(ResourceKind.INSTANCE, 0)
    )
    assert result.value.state is InstanceState.UNKNOWN
    assert result.value.raw_state == "new-provider-state"
