#!/usr/bin/env python3
# Check that a damaged Vast create reply leaves only its candidate ID, with make pytest.
"""The reply can hold a secret key; nothing else of it may be kept or shown."""

import json
from typing import TYPE_CHECKING

import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok
from vast_rental_adapter_support import Rig
from vast_rental_wire_support import NEW, Wire, answer

from compute_ops.core.rent_delivery_types import Status as Delivered
from compute_ops.providers.vast.http_types import HttpResponse
from compute_ops.providers.vast.vast_errors import MalformedResponseError
from compute_ops.providers.vast.vast_instances import create_instance

if TYPE_CHECKING:
    from pathlib import Path

SECRET = "SECRET-INSTANCE-KEY"
LEAKY: dict[str, object] = {"success": False, "new_contract": NEW}
LEAKY |= {"key": SECRET, "msg": SECRET, "error": SECRET}
BODY = json.dumps(LEAKY).encode()
DAMAGED = HttpResponse(200, BODY)


@pytest.mark.parametrize(
    ("value", "kept"),
    [
        (42, "42"),
        (True, None),
        (0, None),
        (-5, None),
        ("42", None),
        (42.0, None),
        (None, None),
    ],
)
@pytest.mark.parametrize("success", [{}, {"success": False}], ids=["missing", "false"])
def test_only_a_positive_whole_number_is_kept_as_a_candidate(
    value: object, kept: str | None, success: dict[str, object]
) -> None:
    reply = json.dumps({**success, "new_contract": value, "key": SECRET})
    transport = ScriptedTransport([ok(reply)])
    with pytest.raises(MalformedResponseError) as failure:
        create_instance(scripted_client(transport), 7, {})
    assert failure.value.provider_failure.candidate_id == kept
    assert SECRET not in f"{failure.value} {failure.value.provider_failure}"


class Unlisted(Wire):
    """The create lands, but listings omit it; only its ID read shows it."""

    seen_label: str | None = None

    def listing(self) -> HttpResponse:
        """Answer a complete inventory with no rows."""
        if self.record is not None and self.seen_label is not None:
            self.record = {**self.record, "label": self.seen_label}
        return answer({"instances": [], "total_instances": 0, "next_token": None})


def test_a_damaged_reply_is_adopted_only_by_the_candidates_exact_label(
    tmp_path: Path,
) -> None:
    rig = Rig(tmp_path, wire=Unlisted())
    rig.wire.reply = DAMAGED
    done = rig.rent().delivery
    assert done is not None
    assert done.status is Delivered.READY
    assert done.instance is not None
    assert done.instance.target.identity.native_id == str(NEW)


@pytest.mark.parametrize("status", [200, 400, 404, 410, 429, 500])
def test_a_damaged_reply_is_printed_whole_and_never_stored_or_reported(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
    status: int,
) -> None:
    rig = Rig(tmp_path, wire=Unlisted())
    rig.wire.reply = HttpResponse(status, BODY)
    assert isinstance(rig.wire, Unlisted)
    rig.wire.seen_label = "someone-else"
    result = rig.rent()
    done = result.delivery
    assert done is not None
    assert done.status is Delivered.UNRESOLVED_INSTANCE
    assert f"vast:{NEW} is live with a different label" in done.detail
    assert "someone-else" not in done.detail
    files = (p.read_bytes() for p in rig.access.root.rglob("*") if p.is_file())
    assert not any(SECRET.encode() in data for data in files)
    shown = capsys.readouterr()
    assert SECRET not in f"{result} {shown.out} {caplog.text}"
    assert f"HTTP {status}" in shown.err
    assert BODY.decode() in shown.err
