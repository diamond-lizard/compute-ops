#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_rent_auto_blacklist.py
"""A failed or too slow startup lists its machine, once and only after cleanup."""

from typing import TYPE_CHECKING

import pytest
from auto_blacklist_support import entries, reporting
from auto_blacklist_text import FAILED_REASON, LIMIT_REASON, added_line

from compute_ops.api_outcomes import Blacklisting
from compute_ops.core.rental_selection_types import Refusal, SelectionError
from compute_ops.maintenance import AddedBy, Machine, ProgramReport

if TYPE_CHECKING:
    from pathlib import Path

SAID = "docker\ndial 203.0.113.9 port 4022"
MASKED = "status exited: docker\\ndial <address> port <port>"
# What each read carries, whether it names an endpoint and whether ssh answers.
EXITED = ({"actual_status": "exited", "status_msg": SAID}, True, True)
SILENT = ({"status_msg": "pulling"}, True, False)
UNNAMED = ({"actual_status": "loading", "status_msg": "pulling layers"}, False, True)


@pytest.mark.parametrize(
    ("script", "reason", "message"),
    [
        (EXITED, FAILED_REASON, MASKED),
        (SILENT, LIMIT_REASON, "status running: pulling"),
        (UNNAMED, LIMIT_REASON, "status loading: pulling layers"),
    ],
    ids=["reported-failure", "limit-in-the-ssh-wait", "limit-in-the-endpoint-wait"],
)
def test_each_trigger_adds_one_entry_after_the_delete(
    tmp_path: Path,
    script: tuple[dict[str, object], bool, bool],
    reason: str,
    message: str,
) -> None:
    changed, named, up = script
    rig, wire = reporting(tmp_path, changed, named=named)
    rig.ssh.up, wire.watched = up, rig.access.root
    result = rig.rent()
    assert result.delivery is not None
    assert result.delivery.blacklisting is Blacklisting.ADDED
    assert added_line(reason) in result.detail
    assert "203.0.113.9" not in repr(result)
    [entry] = entries(rig.access.root)
    assert (entry.machine, entry.reason, entry.added_by) == (
        Machine("vast", 20),
        reason,
        AddedBy.PROGRAM,
    )
    assert entry.report == ProgramReport("4242", message)
    # every request, the delete among them, arrived while nothing was listed
    assert len(wire.sent("DELETE")) == 1
    assert wire.listed == [0] * len(wire.requests)
    # no retry question and no second round; a later rental is refused
    assert result.earlier == ()
    with pytest.raises(SelectionError) as caught:
        rig.rent()
    assert caught.value.reason is Refusal.BLACKLIST
    assert len(wire.sent("PUT")) == 1
