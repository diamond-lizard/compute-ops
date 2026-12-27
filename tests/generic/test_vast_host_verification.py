#!/usr/bin/env python3
# Decode an offer's verification status and hold a rental to it, make pytest.
"""Only Vast's documented text is a status; anything else is ``unknown``."""

import json
from typing import TYPE_CHECKING

import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok
from vast_rental_adapter_support import Rig
from vast_rental_wire_support import OFFER

from compute_ops.core.rent_types import Status
from compute_ops.providers.base.provider_filters import Requirement
from compute_ops.providers.vast.instance_quote_search import named_instance_quote

if TYPE_CHECKING:
    from pathlib import Path

NEED = Requirement(gpu_count=1, vram_per_gpu_gb=16, disk_gb=64)


def decoded(fields: dict[str, object]) -> dict[str, object]:
    """Read one scripted offer through the real quote decoding."""
    transport = ScriptedTransport([ok(json.dumps({"offers": [{**OFFER, **fields}]}))])
    quote = named_instance_quote(scripted_client(transport), 77, NEED)
    return dict(quote.extras["vast"])


@pytest.mark.parametrize("status", ["verified", "deverified", "unverified"])
def test_a_documented_status_is_shown_as_written(status: str) -> None:
    assert decoded({"verification": status})["verification"] == status


@pytest.mark.parametrize(
    "fields",
    [
        {},
        {"verified": True},
        {"verification": None},
        {"verification": True},
        {"verification": 1},
        {"verification": ["verified"]},
        {"verification": "Verified"},
        {"verification": "verified "},
        {"verification": "pending"},
        {"verification": ""},
    ],
)
def test_anything_else_is_unknown_and_never_verified(
    fields: dict[str, object],
) -> None:
    found = decoded(fields)
    assert found["verification"] == "unknown"
    assert "verified" not in found


@pytest.mark.parametrize(
    ("before", "after", "shown"),
    [
        ({"verification": "verified"}, {"verification": "deverified"}, "verified"),
        ({"verification": "verified"}, {}, "verified"),
        ({"verification": "deverified"}, {"verification": "verified"}, "deverified"),
        ({}, {"verification": "unverified"}, "unknown"),
    ],
)
def test_a_status_changed_after_consent_rents_nothing(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    before: dict[str, object],
    after: dict[str, object],
    shown: str,
) -> None:
    rig = Rig(tmp_path)
    rig.wire.offers = [{**OFFER, **before}]

    def consented(seen: Rig) -> None:
        seen.wire.offers = [{**OFFER, **after}]

    result = rig.rent(change=consented)
    assert f"  vast.verification: {shown}\n" in capsys.readouterr().err
    assert result.status is Status.STALE
    assert "instance quote changed (vast.verification)" in result.detail
    assert rig.wire.sent("PUT") == []
