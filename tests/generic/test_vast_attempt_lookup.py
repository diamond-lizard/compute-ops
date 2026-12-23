#!/usr/bin/env python3
# Check Vast label lookups report observed targets only, with make pytest.
"""Instances use the strict inventory; a volume never becomes a proven match."""

import json
from typing import TYPE_CHECKING

import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok, refused

from compute_ops.core.state.resources import Target
from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.base.provider_observation import (
    CompleteNegative,
    ExactMatch,
    Inconclusive,
    Unlabelled,
)
from compute_ops.providers.vast.create_attempt_lookup import VastAttemptLookup

if TYPE_CHECKING:
    from collections.abc import Sequence

    from fake_transport import Answer

LABEL = "compute_ops_" + "ab" * 16


def _instances(*labels: str | None) -> Answer:
    rows = [
        {"id": 19 + n, "label": name, "actual_status": "running"}
        for n, name in enumerate(labels)
    ]
    body = {"instances": rows, "total_instances": len(rows), "next_token": None}
    return ok(json.dumps(body))


def _volumes(*names: str) -> Answer:
    rows = [{"id": 7 + n, "name": name} for n, name in enumerate(names)]
    return ok(json.dumps({"volumes": rows, "next_token": None}))


def _observe(kind: ResourceKind, answers: Sequence[Answer]) -> tuple[object, list[str]]:
    transport = ScriptedTransport(answers)
    found = VastAttemptLookup(scripted_client(transport)).observe(kind, LABEL)
    return found, [request.method for request in transport.requests]


def test_a_unique_exact_instance_is_reported_as_the_target_observed() -> None:
    found, methods = _observe(ResourceKind.INSTANCE, [_instances("other", LABEL)])
    target = Target(ResourceId("vast", "20"), ResourceKind.INSTANCE, LABEL)
    assert found == ExactMatch(target)
    assert methods == ["GET"]


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        (_instances("other"), CompleteNegative()),
        (_instances(LABEL, LABEL), Inconclusive.AMBIGUOUS_MATCH),
        (_instances("other", None), Unlabelled(("20",))),
        (refused(403, "scope", "no"), Inconclusive.FAILED_READ),
    ],
)
def test_instance_evidence_that_cannot_decide_is_never_a_match(
    answer: Answer, expected: object
) -> None:
    found, methods = _observe(ResourceKind.INSTANCE, [answer])
    assert found == expected
    assert set(methods) == {"GET"}


def test_an_unlisted_state_does_not_hide_the_attempts_instance() -> None:
    row = {"id": 19, "label": LABEL, "actual_status": "hibernating"}
    body = {"instances": [row], "total_instances": 1, "next_token": None}
    found, methods = _observe(ResourceKind.INSTANCE, [ok(json.dumps(body))])
    target = Target(ResourceId("vast", "19"), ResourceKind.INSTANCE, LABEL)
    assert found == ExactMatch(target)
    assert methods == ["GET"]


def test_a_uniquely_named_volume_still_proves_nothing_under_current_evidence() -> None:
    found, methods = _observe(ResourceKind.VOLUME, [_volumes(LABEL)])
    assert found is Inconclusive.INCOMPLETE_INVENTORY
    assert methods == ["GET"]
