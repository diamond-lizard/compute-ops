#!/usr/bin/env python3
# Check the Vast listing survey and the evidence of an instance never recorded.
"""The wire is scripted; the deletion of an unrecorded instance is real."""

from typing import TYPE_CHECKING

import pytest
from destroy_answers import EMPTY, LISTING, MISSING
from destroy_support import site
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok
from resource_fixtures import destroyed
from returned_scene_support import found

from compute_ops.core.state.deletion_types import Presence, TargetCheck
from compute_ops.core.state.returned_history import Past
from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.vast.instance_survey import survey_instance

if TYPE_CHECKING:
    from pathlib import Path

    from fake_transport import Answer


@pytest.mark.parametrize(
    ("answer", "native", "label", "seen"),
    [
        (LISTING, "9", "other", Presence.LIVE),
        (LISTING, "8", "x", Presence.LIVE),
        (LISTING, "8", "other", Presence.ABSENT),
        (EMPTY, "9", "x", Presence.ABSENT),
        (MISSING, "9", "x", Presence.UNKNOWN),
        (ok('{"instances": "none"}'), "9", "x", Presence.UNKNOWN),
    ],
)
def test_the_survey_matches_by_id_or_label_and_never_guesses(
    answer: Answer, native: str, label: str, seen: Presence
) -> None:
    client = scripted_client(ScriptedTransport([answer]))
    assert survey_instance(client, ResourceId("vast", native), label) is seen


def test_an_unrecorded_instance_destroyed_here_returns(tmp_path: Path) -> None:
    place = site(tmp_path)
    identity = ResourceId("vast", "9")
    check = TargetCheck(identity, ResourceKind.INSTANCE, Presence.LIVE)
    destroyed(place.bound, check)
    (item,) = found(place, ("9", None))
    assert (item.past, item.attempt_id, item.accepted) == (Past.DELETED, None, None)
    assert found(place, ("10", None)) == ()
