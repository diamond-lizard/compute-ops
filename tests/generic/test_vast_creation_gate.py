#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_vast_creation_gate.py
"""Proof of ownership alone never enables a paid create."""

from itertools import count
from typing import TYPE_CHECKING

import pytest
from fake_terminal import unexpected_prompt
from library_api_support import askers, rig_tools
from rental_selection_terms_support import ASK
from report_support import tree_state
from vast_rental_adapter_support import Rig

from compute_ops.api import LocalState, RetryConfig, VastSession, open_vast_session
from compute_ops.api_inputs import RentRequest
from compute_ops.lifecycle import rent
from compute_ops.types import Refusal, SelectionError

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize("existing", ["state", "no-state"])
def test_a_proven_owner_cannot_rent_through_the_library(
    tmp_path: Path, existing: str
) -> None:
    rig = Rig(tmp_path)
    root = rig.access.root if existing == "state" else tmp_path / "fresh"
    session = VastSession(rig.client, rig.owner, LocalState(root, rig.access.clock))
    tools = rig_tools(rig, tmp_path / "key")
    request = RentRequest(ASK, tools.waiting)
    before = tree_state(tmp_path)
    with pytest.raises(SelectionError, match="has not been verified") as caught:
        rent(session, request, tools, askers(unexpected_prompt))
    assert caught.value.reason is Refusal.CAPABILITY
    assert rig.wire.requests == []
    assert rig.owner.clients == []
    assert tree_state(tmp_path) == before


def test_the_public_opener_leaves_creation_off(tmp_path: Path) -> None:
    local = LocalState(tmp_path / "state", count(1).__next__)
    retry = RetryConfig(1, 1, 1)
    with open_vast_session("not-a-real-key", lambda _: None, local, retry) as session:
        assert session.instance_creation is False
