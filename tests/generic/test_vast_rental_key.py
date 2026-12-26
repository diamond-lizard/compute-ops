#!/usr/bin/env python3
# Check whole Vast rentals refuse when the SSH key is not proven registered.
"""Before consent or between consent and create; no key is ever registered."""

from typing import TYPE_CHECKING
from urllib.parse import urlsplit

import pytest
from fake_transport import refused
from rental_selection_support import key
from vast_rental_adapter_support import Rig
from vast_rental_wire_support import PUBKEY, USER, Wire

from compute_ops.core.rental_selection_types import Refusal, SelectionError

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops.providers.vast.http_types import HttpRequest, HttpResponse


class KeyWire(Wire):
    """A rental wire whose key listing can be answered with a refusal."""

    ssh_reply: HttpResponse | None = None

    def send(self, request: HttpRequest) -> HttpResponse:
        """Answer the key listing as scripted, and every other route as usual."""
        path = urlsplit(request.url).path
        if self.ssh_reply is None or path != "/api/v0/ssh/":
            return super().send(request)
        self.requests.append(request)
        return self.ssh_reply


OURS = {"user_id": USER, "public_key": PUBKEY}
MISSING = (Refusal.KEY_MISSING, "key not registered")
UNCHECKED = (Refusal.KEY_UNCHECKED, "registration unverified")
FAULTS: dict[str, tuple[dict[str, object], tuple[Refusal, str]]] = {
    "empty": ({"keys": []}, MISSING),
    "other-key": ({"keys": [{**OURS, "public_key": key("b")}]}, MISSING),
    "deleted": ({"keys": [{**OURS, "deleted_at": 1.0}]}, MISSING),
    "other-user": ({"keys": [{**OURS, "user_id": USER + 1}]}, UNCHECKED),
    "404": ({"ssh_reply": refused(404, "refused", "denied")}, UNCHECKED),
    "403": ({"ssh_reply": refused(403, "refused", "denied")}, UNCHECKED),
}


def assert_refused(
    rig: Rig, change: Callable[[Rig], object], expected: tuple[Refusal, str]
) -> None:
    with pytest.raises(SelectionError) as caught:
        rig.rent(change=change)
    reason, text = expected
    assert caught.value.reason is reason
    assert text in str(caught.value)
    sent = rig.wire.requests
    ssh = {r.method for r in sent if "/ssh" in urlsplit(r.url).path}
    assert ssh == {"GET"}
    assert not rig.wire.sent("PUT")


@pytest.mark.parametrize(("fault", "expected"), FAULTS.values(), ids=FAULTS)
def test_an_unproven_key_refuses_before_consent(
    tmp_path: Path, fault: dict[str, object], expected: tuple[Refusal, str]
) -> None:
    wire, asked = KeyWire(), list[Rig]()
    vars(wire).update(fault)
    assert_refused(Rig(tmp_path, wire=wire), asked.append, expected)
    assert not asked


@pytest.mark.parametrize(("fault", "expected"), FAULTS.values(), ids=FAULTS)
def test_a_key_unproven_after_consent_sends_no_create(
    tmp_path: Path, fault: dict[str, object], expected: tuple[Refusal, str]
) -> None:
    wire, asked = KeyWire(), list[Rig]()

    def change(rig: Rig) -> None:
        asked.append(rig)
        vars(wire).update(fault)

    assert_refused(Rig(tmp_path, wire=wire), change, expected)
    assert len(asked) == 1
