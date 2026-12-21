#!/usr/bin/env python3
# Check a lost delete reply is reconciled without a second pause, with make pytest.
"""The pause precedes a charged send only, never the recheck of a lost reply."""

from typing import TYPE_CHECKING

from attempt_support import FRESH
from create_attempt_support import Lookup
from destroy_resume_support import KindPort
from rental_recovery_support import failed, original, tries

from compute_ops.core.deletion_port import Sent
from compute_ops.core.destroy_resume_results import Resolved, Status
from compute_ops.core.rental_cleanup import cleanup_rental
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import Presence
from compute_ops.providers.base.provider_observation import CompleteNegative

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from state_fixtures import Bound

LIVE: list[Presence | BaseException] = [Presence.LIVE]


class LostReplyError(Exception):
    """A provider failure that leaves the reply to a sent deletion unknown."""


def test_a_lost_delete_reply_is_reconciled_without_a_second_pause(
    installed_bound: Bound,
) -> None:
    port = KindPort(LIVE, [LostReplyError(), Sent(Reply.DELETED)])
    lookup = Lookup([CompleteNegative()])
    naps: list[float] = []
    with failed(installed_bound) as run:
        resolved = Resolved(port, installed_bound.account, (LostReplyError,))
        result = cleanup_rental(
            run, lookup, resolved, naps.append, original=original(run)
        )
    assert port.sends == [("volume", "11")] * 2
    assert naps == [FRESH.cleanup_wait_s]
    assert tries(installed_bound)[-1] == ("volume", "confirmed", "deleted")
    assert [r.status for r in result.results] == [Status.DELETED]
