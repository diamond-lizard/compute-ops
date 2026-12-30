#!/usr/bin/env python3
# Check what a mount wait does when the account cannot be read or is another one.
"""An unread account is tried again; a different account ends the wait at once."""

from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING

import pytest
from state_support import ACCOUNT
from vast_volume_readiness_support import GuestSsh, linked, ready

from compute_ops.core import readiness_terms as terms
from compute_ops.core.rental_selection_types import Refusal, SelectionError
from compute_ops.core.state.rental import MountLevel
from compute_ops.providers.vast.vast_errors import MalformedResponseError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.providers.base.verified_account import VerifiedAccount
    from compute_ops.providers.vast.vast_client import VastClient

LINK = [{"id": 11}]
UNREAD = MalformedResponseError("read the account", "scripted")
OTHER = replace(ACCOUNT, account_id="another")


@dataclass
class Verifier:
    """Give each scripted answer once, then the last one again."""

    answers: list[VerifiedAccount | MalformedResponseError | None]
    calls: int = field(default=0)

    def __call__(self, _client: VastClient) -> VerifiedAccount | None:
        """Count the call, then raise or return the scripted answer."""
        self.calls += 1
        answer = self.answers[min(self.calls, len(self.answers)) - 1]
        if isinstance(answer, MalformedResponseError):
            raise answer
        return answer


@pytest.mark.parametrize("unread", [None, UNREAD], ids=["unproven", "unread"])
def test_an_account_read_which_recovers_is_waited_for(
    tmp_path: Path, unread: MalformedResponseError | None
) -> None:
    ssh, verify = GuestSsh(), Verifier([unread, unread, ACCOUNT])
    facts = ready(tmp_path, ssh, linked(LINK), verify=verify)
    assert facts.achieved is MountLevel.EXACT
    assert (verify.calls, ssh.mount_reads()) == (3, 1)


@pytest.mark.parametrize("unread", [None, UNREAD], ids=["unproven", "unread"])
def test_an_account_never_read_fails_only_at_the_deadline(
    tmp_path: Path, unread: MalformedResponseError | None
) -> None:
    ssh, verify = GuestSsh(), Verifier([unread])
    with pytest.raises(terms.AttachmentNotVerifiedError):
        ready(tmp_path, ssh, linked(LINK), verify=verify)
    assert verify.calls > 1
    assert ssh.mount_reads() == 0


def test_a_different_account_fails_at_once(tmp_path: Path) -> None:
    ssh, verify = GuestSsh(), Verifier([OTHER])
    with pytest.raises(SelectionError) as caught:
        ready(tmp_path, ssh, linked(LINK), verify=verify)
    assert caught.value.reason is Refusal.ACCOUNT
    assert (verify.calls, ssh.mount_reads()) == (1, 0)
