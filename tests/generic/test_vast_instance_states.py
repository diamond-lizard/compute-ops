#!/usr/bin/env python3
# Check how reported Vast instance states are read, with make pytest.
"""No state hides an instance; only a doubtful identity refuses a row."""

import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok
from vast_report_support import instance, page

from compute_ops.providers.base.provider_inventory import InstanceState
from compute_ops.providers.vast.instance_inventory import list_instance_info
from compute_ops.providers.vast.instance_observation import instance_info
from compute_ops.providers.vast.vast_errors import MalformedResponseError

WORDS = {
    "creating": InstanceState.PROVISIONING,
    "starting": InstanceState.STARTING,
    "loading": InstanceState.STARTING,
    "running": InstanceState.RUNNING,
    "rebooting": InstanceState.REBOOTING,
    "stopped": InstanceState.STOPPED,
    "exited": InstanceState.STOPPED,
    "frozen": InstanceState.FROZEN,
    "offline": InstanceState.OFFLINE,
    "error": InstanceState.FAILED,
    "failed": InstanceState.FAILED,
}
UNLISTED_WORDS = ("", "unknown", "hibernating", "RUNNING", " running")


@pytest.mark.parametrize(("word", "state"), WORDS.items())
def test_a_known_word_maps_to_its_state(word: str, state: InstanceState) -> None:
    found = instance_info({"id": 19, "actual_status": word})
    assert (found.state, found.raw_state) == (state, word)


@pytest.mark.parametrize("word", UNLISTED_WORDS)
def test_other_text_is_unknown_and_kept_exactly(word: str) -> None:
    found = instance_info({"id": 19, "actual_status": word})
    assert (found.state, found.raw_state) == (InstanceState.UNKNOWN, word)


@pytest.mark.parametrize(
    ("extra", "state"),
    [
        ({"actual_status": None}, InstanceState.PROVISIONING),
        ({}, InstanceState.UNKNOWN),
        ({"actual_status": 7}, InstanceState.UNKNOWN),
        ({"actual_status": True}, InstanceState.UNKNOWN),
        ({"actual_status": ["running"]}, InstanceState.UNKNOWN),
    ],
)
def test_a_state_that_is_not_text_is_never_refused(
    extra: dict[str, object], state: InstanceState
) -> None:
    found = instance_info({"id": 19, **extra})
    assert (found.state, found.raw_state) == (state, None)


@pytest.mark.parametrize(
    "identity", [{}, {"id": None}, {"id": True}, {"id": 0}, {"id": -1}, {"id": "19"}]
)
def test_a_doubtful_identity_is_refused_whatever_the_state(
    identity: dict[str, object],
) -> None:
    with pytest.raises(MalformedResponseError):
        instance_info({**identity, "actual_status": "hibernating"})


def test_another_instances_row_is_refused() -> None:
    with pytest.raises(MalformedResponseError, match="identity does not match"):
        instance_info({"id": 20, "actual_status": "hibernating"}, expected=19)


def _rows() -> list[dict[str, object]]:
    states: tuple[object, ...] = ("running", "offline", None, "hibernating")
    return [{**instance(19 + n), "actual_status": s} for n, s in enumerate(states)]


def _listing(rows: list[dict[str, object]]) -> ScriptedTransport:
    return ScriptedTransport([ok(page(rows, len(rows)))])


def test_unusual_states_do_not_hide_any_row_of_a_listing() -> None:
    found = list_instance_info(scripted_client(_listing(_rows())))
    assert [(row.ref.native_id, row.state) for row in found] == [
        ("19", InstanceState.RUNNING),
        ("20", InstanceState.OFFLINE),
        ("21", InstanceState.PROVISIONING),
        ("22", InstanceState.UNKNOWN),
    ]


@pytest.mark.parametrize("identifier", [None, True, 0, -5, "23", 19])
def test_one_bad_identity_still_fails_the_whole_listing(identifier: object) -> None:
    rows = [*_rows(), {"id": identifier, "actual_status": "running"}]
    with pytest.raises(MalformedResponseError):
        list_instance_info(scripted_client(_listing(rows)))
