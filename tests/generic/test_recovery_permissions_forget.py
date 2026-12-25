#!/usr/bin/env python3
# Check forgetting and settling under restoration recovery need a fresh answer.
"""Both resource kinds and the attempt selector; only the answers are scripted."""

import io
from typing import TYPE_CHECKING

import pytest
from destroy_ledger import recorded
from installation_support import restore_copy
from port_support import forget_absent
from recovery_execution_support import actions
from recovery_permissions_support import Answers, gated, restored_kind
from settle_attempt_support import FakeLookup, access_to, pending, status
from settle_run_support import run
from state_fixtures import viewed

from compute_ops.core.confirmation import Confirmation, ConfirmationRequiredError
from compute_ops.core.forgetting import ForgetDeclinedError
from compute_ops.core.settle_attempt import SettlementDeclinedError
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.core.state.recovery import pending_recovery
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.snapshots import local_evidence
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.provider_observation import CompleteNegative

if TYPE_CHECKING:
    from pathlib import Path

KINDS = [(ResourceKind.INSTANCE, "9"), (ResourceKind.VOLUME, "11")]


def asking(reply: str | None, out: io.StringIO | None = None) -> Confirmation:
    """Return a confirmation asked of an injected operator, with no terminal."""
    shown = io.StringIO() if out is None else out
    return Confirmation(ask=Answers(reply), output=shown, input_stream=io.StringIO())


@pytest.mark.parametrize(("kind", "native"), KINDS)
def test_an_injected_asker_forgets_under_recovery_and_the_gate_stays(
    tmp_path: Path, kind: ResourceKind, native: str
) -> None:
    place = restored_kind(tmp_path, kind)
    forget_absent(place, kind, native, asking("yes"))
    assert recorded(place) == ()
    assert actions(place.bound.root)[0] == "forget"
    assert gated(place)


@pytest.mark.parametrize("reply", ["no", None])
def test_a_decline_or_the_end_of_input_forgets_nothing(
    tmp_path: Path, reply: str | None
) -> None:
    place = restored_kind(tmp_path, ResourceKind.VOLUME)
    with pytest.raises(ForgetDeclinedError):
        forget_absent(place, ResourceKind.VOLUME, "11", asking(reply))
    assert (recorded(place), actions(place.bound.root)) == ((("volume", "11"),), [])


def test_advance_consent_and_nobody_to_ask_forget_nothing(tmp_path: Path) -> None:
    place = restored_kind(tmp_path, ResourceKind.INSTANCE)
    out = io.StringIO()
    advance = Confirmation(given_in_advance=True, output=out)
    with pytest.raises(StateError, match="omit advance consent"):
        forget_absent(place, ResourceKind.INSTANCE, "9", advance)
    assert out.getvalue() == ""
    silent = Confirmation(output=out, input_stream=io.StringIO())
    with pytest.raises(ConfirmationRequiredError, match="Restoration recovery"):
        forget_absent(place, ResourceKind.INSTANCE, "9", silent)
    assert (recorded(place), actions(place.bound.root)) == ((("instance", "9"),), [])


@pytest.mark.parametrize("reply", ["yes", "no", None])
def test_an_attempt_is_released_only_on_a_yes_and_recovery_stays(
    tmp_path: Path, reply: str | None
) -> None:
    bound, attempt = pending(tmp_path, volume=True)
    restore_copy(bound.root, local_evidence(bound.root).observed)
    access, _ = access_to(bound)
    lookup, released = FakeLookup([CompleteNegative()]), reply == "yes"
    if released:
        run(access, lookup, attempt.attempt_id, asking(reply))
    else:
        with pytest.raises(SettlementDeclinedError):
            run(access, lookup, attempt.attempt_id, asking(reply))
    expected = AttemptStatus.RELEASED if released else AttemptStatus.UNCLEAR
    assert status(bound.root, attempt.attempt_id) is expected
    with viewed(bound.root) as db:
        assert pending_recovery(db) is not None
