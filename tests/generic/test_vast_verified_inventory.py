#!/usr/bin/env python3
# Test complete, unfiltered label evidence without making network calls.
"""Partial Vast inventory must establish neither a match nor an absence."""

import json
from typing import TYPE_CHECKING
from urllib.parse import parse_qs, urlsplit

import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok, refused

from compute_ops.providers.base.provider_observation import (
    CompleteNegative,
    ExactMatch,
    Inconclusive,
    Unlabelled,
)
from compute_ops.providers.vast.verified_inventory import observe_instance_label

if TYPE_CHECKING:
    from compute_ops.providers.base.provider_observation import LookupResult


def page(rows: list[dict[str, object]], count: int, token: str | None = None) -> str:
    """Encode one inventory page with its advertised total and next cursor."""
    return json.dumps(
        {"instances": rows, "total_instances": count, "next_token": token}
    )


def test_exact_inventory_match_must_be_unfiltered_and_read_through_last_page() -> None:
    match = {"id": 2, "label": "tool"}
    first = page([{"id": 1, "label": "tool-extra"}], 2, "cursor")
    transport = ScriptedTransport([ok(first), ok(page([match], 2))])
    assert observe_instance_label(scripted_client(transport), "tool") == ExactMatch(
        match
    )
    queries = [parse_qs(urlsplit(request.url).query) for request in transport.requests]
    assert queries == [{"limit": ["25"]}, {"limit": ["25"], "after_token": ["cursor"]}]


@pytest.mark.parametrize(
    "last",
    [
        '{"instances": [{"id": 2}], "total_instances": 3}',
        '{"instances": [{"id": 2}], "total_instances": 3, "next_token": false}',
        '{"instances": [{"id": 1}], "total_instances": 3, "next_token": null}',
        '{"instances": [{"id": true}], "total_instances": 3, "next_token": null}',
        page([{"id": 2}], 2),
        page([{"id": 2}], 3),
        page([{"id": 2}], 3, "cursor"),
        page([], 3, "not-the-same-cursor"),
    ],
)
def test_partial_inventory_cannot_confirm_even_a_visible_match(last: str) -> None:
    first = page([{"id": 1, "label": "tool"}], 3, "cursor")
    transport = ScriptedTransport([ok(first), ok(last)])
    result = observe_instance_label(scripted_client(transport), "tool")
    assert result is Inconclusive.INCOMPLETE_INVENTORY
    assert len(transport.requests) == 2


@pytest.mark.parametrize(
    ("rows", "expected"),
    [
        ([], CompleteNegative()),
        ([{"id": 1, "label": "other"}], CompleteNegative()),
        ([{"id": 1}], Unlabelled(("1",))),
        (
            [{"id": 1, "label": "other"}, {"id": 2, "label": ""}],
            Unlabelled(("2",)),
        ),
        (
            [{"id": 1, "label": "tool"}, {"id": 2, "label": None}],
            ExactMatch({"id": 1, "label": "tool"}),
        ),
        (
            [{"id": 1, "label": "tool"}, {"id": 2, "label": "tool"}],
            Inconclusive.AMBIGUOUS_MATCH,
        ),
    ],
)
def test_complete_traversal_does_not_imply_visible_or_unique_labels(
    rows: list[dict[str, object]], expected: LookupResult[dict[str, object]]
) -> None:
    transport = ScriptedTransport([ok(page(rows, len(rows)))])
    assert observe_instance_label(scripted_client(transport), "tool") == expected


def test_a_failed_later_page_is_not_an_empty_inventory() -> None:
    first = page([{"id": 1, "label": "tool"}], 2, "cursor")
    transport = ScriptedTransport([ok(first), refused(403, "forbidden", "read denied")])
    assert (
        observe_instance_label(scripted_client(transport), "tool")
        is Inconclusive.FAILED_READ
    )
