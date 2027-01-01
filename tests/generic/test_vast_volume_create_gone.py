#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_vast_volume_create_gone.py
"""What an unresolved volume create says: the volume, never an instance."""

from typing import TYPE_CHECKING

import pytest
from vast_volume_create_support import FRESH, attempts, rig_of, sent
from vast_volume_create_wire import VOLUMES

from compute_ops.core.rent_delivery_types import Status as Delivered
from compute_ops.providers.vast.http_types import HttpResponse

if TYPE_CHECKING:
    from pathlib import Path

SECRET = "SECRET-WIRE-TEXT"
CODED = f'{{"error": "no_such_ask", "msg": "{SECRET}"}}'.encode()
WORDED = f'{{"error": "invalid_args", "msg": "no_such_ask {SECRET}"}}'.encode()
GONE = [HttpResponse(s, body) for s in (404, 410) for body in (CODED, WORDED)]


def test_the_unresolved_message_names_the_id_the_reply_named(tmp_path: Path) -> None:
    rig, wire = rig_of(tmp_path)
    wire.listed = False
    done = rig.rent(FRESH).delivery
    assert done is not None
    assert done.status is Delivered.UNRESOLVED_VOLUME
    assert "its saved unproven ID is volume vast:55" in done.detail


@pytest.mark.parametrize("reply", GONE, ids=["404", "404-worded", "410", "410-worded"])
def test_a_gone_volume_offer_is_unresolved_and_prints_its_wire_text_only(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], reply: HttpResponse
) -> None:
    rig, wire = rig_of(tmp_path)
    wire.volume_reply, wire.listed = reply, False
    result = rig.rent(FRESH)
    done = result.delivery
    assert done is not None
    assert done.status is Delivered.UNRESOLVED_VOLUME
    said = "Vast reports the offer gone, but a created volume has not been ruled out"
    assert said in done.detail
    assert SECRET not in f"{result.detail} {done.detail}"
    printed = capsys.readouterr()
    assert f"HTTP {reply.status}" in printed.err
    assert reply.body.decode() in printed.err
    assert SECRET not in printed.out
    assert sent(wire) == [("PUT", VOLUMES)]
    assert attempts(rig) == [("volume", "unclear", None)]
