#!/usr/bin/env python3
# Check lookups beside unlabelled Vast instances through the core, with make pytest.
"""One exact match stands; without one the unlabelled instances are named."""

import json
from typing import TYPE_CHECKING

import pytest
from create_attempt_support import LOST, Sender, waiting
from creation_support import started
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok
from settle_attempt_support import Operator, access_to, pending, status

from compute_ops.core.create_attempt import create_attempt
from compute_ops.core.create_attempt_types import Created, Unresolved
from compute_ops.core.settle_attempt import Request
from compute_ops.core.settlement_refusals import (
    LiveMatchError,
    UnverifiedAbsenceError,
)
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.providers.base.provider_observation import Unlabelled
from compute_ops.providers.vast.create_attempt_lookup import VastAttemptLookup
from compute_ops.providers.vast.settle_flow import settle_vast_attempt

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from state_fixtures import Bound

    from compute_ops.providers.vast.http_types import HttpResponse

MINE = "mine"


def listed(label: str, *labels: str | None) -> HttpResponse:
    """List instances 7, 8 and on; MINE stands for the attempt's own label."""
    rows = [
        {
            "id": 7 + n,
            "label": label if name == MINE else name,
            "actual_status": "running",
        }
        for n, name in enumerate(labels)
    ]
    body = {"instances": rows, "total_instances": len(rows), "next_token": None}
    return ok(json.dumps(body))


@pytest.mark.parametrize(
    ("labels", "error", "said"),
    [
        ((MINE, None), LiveMatchError, "instance vast:7 "),
        ((None, "other", ""), UnverifiedAbsenceError, "vast:7, vast:9; label or"),
        ((MINE, None, MINE), UnverifiedAbsenceError, "several resources"),
    ],
)
def test_a_release_names_what_stands_in_its_way(
    tmp_path: Path, labels: tuple[str | None, ...], error: type[Exception], said: str
) -> None:
    bound, attempt = pending(tmp_path)
    access, _ = access_to(bound)
    transport = ScriptedTransport([listed(attempt.label, *labels)])
    request = Request(attempt.attempt_id, Operator().confirmation(), waiting()[0])
    with pytest.raises(error, match=said):
        settle_vast_attempt(scripted_client(transport), access, request)
    assert status(bound.root, attempt.attempt_id) is AttemptStatus.UNCLEAR


def test_one_match_beside_unlabelled_instances_is_adopted(
    installed_bound: Bound,
) -> None:
    with started(installed_bound) as run:
        answers = [listed(run.attempt.label, None, MINE)]
        lookup = VastAttemptLookup(scripted_client(ScriptedTransport(answers)))
        outcome = create_attempt(run, Sender([LOST]), lookup, waiting()[0])
    assert isinstance(outcome, Created)
    assert outcome.resource.target.identity.native_id == "8"


def test_no_match_beside_an_unlabelled_instance_stays_unresolved(
    installed_bound: Bound,
) -> None:
    with started(installed_bound) as run:
        answers = [listed(run.attempt.label, None)] * 100
        lookup = VastAttemptLookup(scripted_client(ScriptedTransport(answers)))
        outcome = create_attempt(run, Sender([LOST]), lookup, waiting()[0])
    assert isinstance(outcome, Unresolved)
    assert outcome.observation == Unlabelled(("7",))
