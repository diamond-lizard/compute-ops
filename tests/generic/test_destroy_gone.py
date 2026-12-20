#!/usr/bin/env python3
# Check destroying a vanished target closes its pending deletion, sending nothing.
"""Interrupted tries are closed as gone, then the record is forgotten."""

from typing import TYPE_CHECKING

import pytest
from destroy_answers import EMPTY, GONE, LIVE, deletes
from destroy_gone_support import interrupted, vanished_preview
from destroy_ledger import deletions, recorded
from destroy_records import instance
from destroy_recovery_support import asked, destroy_interactively, restore
from destroy_support import destroy_instance, site
from destroy_transports import Crashing
from fake_transport import ScriptedTransport
from forget_support import answered, forget
from recovery_site_checks import require_settled_site

from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.vast.instance_states import InstanceAbsentError

if TYPE_CHECKING:
    from pathlib import Path


def test_a_gone_instance_with_a_pending_deletion_is_closed_without_a_send(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    interrupted(place)
    preview = vanished_preview(place, [GONE])
    assert preview.absent
    assert "nothing is sent" in preview.detail
    transport = ScriptedTransport([GONE])
    with pytest.raises(InstanceAbsentError, match="pending deletion is now closed"):
        destroy_instance(place, transport, preview=preview)
    assert deletes(transport.requests) == []
    assert deletions(place) == (("instance", "9", "gone"),)
    assert recorded(place) == (("instance", "9"),)
    forget(place, ResourceKind.INSTANCE, 9, EMPTY, EMPTY)
    assert recorded(place) == ()
    require_settled_site(place)


def test_a_gone_instance_under_recovery_closes_with_an_interactive_answer(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    instance(place)
    restore(place)
    with pytest.raises(RuntimeError, match="killed"):
        destroy_interactively(place, Crashing([LIVE]))
    with pytest.raises(StateError, match="Unfinished work"):
        require_settled_site(place)
    preview = vanished_preview(place, [GONE])
    transport = ScriptedTransport([GONE])
    with pytest.raises(InstanceAbsentError, match="pending deletion is now closed"):
        destroy_instance(place, transport, asked(place), preview=preview)
    assert deletes(transport.requests) == []
    assert deletions(place) == (("instance", "9", "gone"),)
    forget(place, ResourceKind.INSTANCE, 9, EMPTY, EMPTY, confirmation=answered())
    require_settled_site(place)
