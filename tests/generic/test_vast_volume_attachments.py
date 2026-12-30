#!/usr/bin/env python3
# Check who uses a Vast volume is read from both listings, with make pytest.
"""Scripted HTTP only; a volume is free only when both listings say so."""

from typing import TYPE_CHECKING

import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok
from vast_report_support import instance, requests
from vast_volume_users_support import DENIED, SHORT, SILENT, listed, saying, users

from compute_ops.providers.vast.volume_inventory import list_attached_volume_info

if TYPE_CHECKING:
    from compute_ops.providers.vast.http_types import HttpResponse

QUIET: tuple[object, ...] = (None, "", [], {}, [{"id": 119}], [{"volume_id": 7}])
QUIET += ([7], ["119"], ["V.119"], {"id": 7})
UNREADABLE: tuple[object, ...] = (3, "unreadable", True, [None], [{"id": None}])
UNREADABLE += ([{"id": True}], [{"id": "7"}], [True], ["x19"], [7, {}], {"a": "b"})
UNREADABLE += ([{"id": 7, "volume_id": "x19"}], [{"id": 7, "volume_id": None}])


@pytest.mark.parametrize(
    "instances",
    [
        listed(),
        listed(SILENT),
        *(saying(info) for info in QUIET),
    ],
)
def test_a_volume_is_free_when_both_listings_say_so(instances: HttpResponse) -> None:
    assert users([], instances) == ()


@pytest.mark.parametrize(
    ("entries", "instances"),
    [
        ([], SHORT),
        ([], DENIED),
        *(([], saying(info)) for info in UNREADABLE),
        ([], listed(instance(5))),
        (None, listed()),
        ({}, listed()),
        ("", listed()),
        ([{"what": "ever"}], listed(SILENT)),
        ([{"id": 6}], listed(SILENT)),
    ],
)
def test_anything_unreadable_or_incomplete_is_unknown_never_free(
    entries: object, instances: HttpResponse
) -> None:
    assert users(entries, instances) is None


NAMING: tuple[object, ...] = (19, "19", "V.19", 19.0, [{"a": [19]}], {"19": {}})
NAMING += ([{"id": "19"}], [{"id": 19.0}], [{"name": "V.19"}])


@pytest.mark.parametrize("info", NAMING)
def test_a_whole_value_in_volume_info_names_the_volume(info: object) -> None:
    assert users([], saying(info)) == ("5",)


@pytest.mark.parametrize(
    ("entries", "instances"),
    [
        ([5], DENIED),
        (["5"], SHORT),
        ([{"instance_id": 5}], DENIED),
        ([{"any": {"key": "5"}}], listed(SILENT)),
    ],
)
def test_the_volumes_own_entries_name_its_users(
    entries: object, instances: HttpResponse
) -> None:
    assert users(entries, instances) == ("5",)


def test_a_known_user_stands_beside_unreadable_rows() -> None:
    other = {**instance(6), "volume_info": "unreadable"}
    mine = {**SILENT, "volume_info": [19]}
    assert users("unreadable", listed(mine, other)) == ("5",)


def test_no_volume_reads_no_instance_listing() -> None:
    transport = ScriptedTransport([ok('{"volumes": []}')])
    assert list_attached_volume_info(scripted_client(transport)) == []
    assert requests(transport) == [("GET", "/v0/volumes/")]
