#!/usr/bin/env python3
# Check volumes are adopted by one exact label and never guessed, with make pytest.
"""Absent, unnamed and duplicated names are told apart honestly."""

import json

import pytest
from fake_access import EchoTransport
from fake_client import scripted_client
from fake_transport import ok

from compute_ops.core.label_visibility import LabelNotVisibleError
from compute_ops.providers.vast.adoption import adopted_volume_id

LABEL = "compute_ops_0123456789abcdef0123456789abcdef"


def test_a_volume_carrying_our_label_is_found_by_that_label() -> None:
    listing = json.dumps({"volumes": [{"id": 7, "machine_id": 20, "name": LABEL}]})
    transport = EchoTransport([ok(listing)])
    assert adopted_volume_id(scripted_client(transport), LABEL) == "7"


def test_volumes_reported_without_any_name_are_admitted_to_be_untellable() -> None:
    transport = EchoTransport([ok('{"volumes": [{"id": 7, "machine_id": 20}]}')])
    with pytest.raises(LabelNotVisibleError, match="cannot tell"):
        adopted_volume_id(scripted_client(transport), LABEL)


def test_one_unnamed_volume_among_named_ones_is_also_untellable() -> None:
    found = [{"id": 7, "name": LABEL}, {"id": 8, "machine_id": 20}]
    transport = EchoTransport([ok(json.dumps({"volumes": found}))])
    with pytest.raises(LabelNotVisibleError, match="cannot tell"):
        adopted_volume_id(scripted_client(transport), LABEL)


def test_two_volumes_with_the_same_label_are_never_adopted() -> None:
    found = [{"id": 7, "name": LABEL}, {"id": 8, "name": LABEL}]
    transport = EchoTransport([ok(json.dumps({"volumes": found}))])
    assert adopted_volume_id(scripted_client(transport), LABEL) is None


def test_an_account_with_no_volumes_at_all_is_an_honest_absence() -> None:
    transport = EchoTransport([ok('{"volumes": []}')])
    assert adopted_volume_id(scripted_client(transport), LABEL) is None
