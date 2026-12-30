#!/usr/bin/env python3
# Script both Vast listings for tests of who uses volume 19.
"""Scripted HTTP only: one volume row, then the given instance answer."""

import json
from typing import TYPE_CHECKING

from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok, refused
from vast_report_support import instance, page, requests

from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.provider_observation import ExactMatch
from compute_ops.providers.vast.volume_inventory import get_attached_volume_info

if TYPE_CHECKING:
    from compute_ops.providers.vast.http_types import HttpResponse

REF = ResourceId("vast", "19")
SILENT: dict[str, object] = {**instance(5), "volume_info": None}
DENIED = refused(403, "scope", "denied")
SHORT = ok(page([SILENT], 2))


def listed(*rows: dict[str, object]) -> HttpResponse:
    """Return a complete instance listing."""
    return ok(page(list(rows), len(rows)))


def saying(info: object) -> HttpResponse:
    """Return a complete listing of one instance with ``volume_info``."""
    return listed({**SILENT, "volume_info": info})


def users(entries: object, instances: HttpResponse) -> tuple[str, ...] | None:
    """Return the users read for the volume; ``None`` entries omit the field."""
    row: dict[str, object] = {"id": 19, "machine_id": 90}
    if entries is not None:
        row["instances"] = entries
    transport = ScriptedTransport([ok(json.dumps({"volumes": [row]})), instances])
    found = get_attached_volume_info(scripted_client(transport), REF)
    assert isinstance(found, ExactMatch)
    assert requests(transport) == [("GET", "/v0/volumes/"), ("GET", "/v1/instances/")]
    refs = found.value.attached_instances
    return None if refs is None else tuple(ref.native_id for ref in refs)
