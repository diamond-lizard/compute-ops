#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_library_api_rental_blacklist.py
"""The library's rent refuses a blacklisted machine before consent and any create."""

from typing import TYPE_CHECKING

import pytest
from blacklist_support import REFUSAL, added, by_operator
from composed_rental_support import ANSWERED, composed_session
from fake_terminal import unexpected_prompt
from library_api_support import askers, rig_tools
from ownership_wire import Owned
from rental_selection_terms_support import ASK
from state_fixtures import ScriptedOwner, bind
from vast_rental_adapter_support import Rig
from vast_rental_wire_support import USER

from compute_ops.api import LocalState
from compute_ops.api_inputs import RentRequest
from compute_ops.lifecycle import rent
from compute_ops.types import Refusal, SelectionError

if TYPE_CHECKING:
    from pathlib import Path


def test_a_listed_machine_is_refused_with_nothing_sent(tmp_path: Path) -> None:
    rig = Rig(tmp_path / "rig")
    (tmp_path / "live").mkdir()
    bound = bind(tmp_path / "live", ScriptedOwner((ANSWERED,)))
    added(bound, by_operator(20))
    local = LocalState(bound.root, rig.access.clock)
    session = composed_session(Owned(rig.wire, USER), local)
    tools = rig_tools(rig, tmp_path / "key")
    request = RentRequest(ASK, tools.waiting)
    with pytest.raises(SelectionError) as caught:
        rent(session, request, tools, askers(unexpected_prompt))
    assert caught.value.reason is Refusal.BLACKLIST
    assert str(caught.value) == REFUSAL
    assert not rig.wire.sent("PUT")
