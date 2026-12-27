#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_library_api_rental_admission.py
"""Through the public composition: what the library rents and what it refuses."""

from typing import TYPE_CHECKING

import pytest
from composed_rental_support import bound_root, composed_session
from fake_terminal import unexpected_prompt
from library_api_support import askers, rig_tools
from ownership_wire import UNPROVEN, Owned
from rental_selection_terms_support import ASK
from report_support import tree_state
from test_vast_rental_volumes import ASKED, VolumeWire
from vast_rental_adapter_support import Rig
from vast_rental_wire_support import USER

from compute_ops.api import LocalState
from compute_ops.api_inputs import RentRequest
from compute_ops.core.rent_types import Status
from compute_ops.lifecycle import rent
from compute_ops.types import Refusal, SelectionError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.rental_selection_types import RentalSelection


def test_a_rental_without_a_volume_is_rented_after_one_create(tmp_path: Path) -> None:
    rig = Rig(tmp_path / "rig")
    local = LocalState(bound_root(tmp_path / "live"), rig.access.clock)
    session = composed_session(Owned(rig.wire, USER), local)
    tools = rig_tools(rig, tmp_path / "key")
    request = RentRequest(ASK, tools.waiting)
    result = rent(session, request, tools, askers(lambda _: "yes"))
    assert result.status is Status.RENTED
    assert len(rig.wire.sent("PUT")) == 1


@pytest.mark.parametrize(("named", "text"), ASKED.values(), ids=ASKED)
def test_a_volume_rental_is_refused_with_nothing_sent_or_written(
    tmp_path: Path, named: RentalSelection, text: str
) -> None:
    rig = Rig(tmp_path / "rig", wire=VolumeWire())
    root = bound_root(tmp_path / "live")
    local = LocalState(root, rig.access.clock)
    session = composed_session(Owned(rig.wire, USER), local)
    tools = rig_tools(rig, tmp_path / "key")
    request = RentRequest(named, tools.waiting)
    before = tree_state(root)
    with pytest.raises(SelectionError) as caught:
        rent(session, request, tools, askers(unexpected_prompt))
    assert caught.value.reason is Refusal.VOLUME
    assert text in str(caught.value)
    assert not rig.wire.sent("PUT")
    assert tree_state(root) == before


def test_an_unproven_account_sends_no_create(tmp_path: Path) -> None:
    rig = Rig(tmp_path / "rig")
    root = bound_root(tmp_path / "live")
    wire = Owned(rig.wire, USER, team=5)
    session = composed_session(wire, LocalState(root, rig.access.clock))
    tools = rig_tools(rig, tmp_path / "key")
    request = RentRequest(ASK, tools.waiting)
    before = tree_state(root)
    with pytest.raises(SelectionError) as caught:
        rent(session, request, tools, askers(unexpected_prompt))
    assert caught.value.reason is Refusal.ACCOUNT
    assert UNPROVEN in str(caught.value)
    assert wire.others == []
    assert tree_state(root) == before
