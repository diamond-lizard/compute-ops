#!/usr/bin/env python3
# Drive every targeted and local-only state command through the same resolver.
"""Unrelated provider or rental settings never block a local operation."""

from pathlib import Path

import pytest

from compute_ops.config.effective_values import EffectiveSettingError, Inputs
from compute_ops.config.resolve import resolve_command
from compute_ops.config.state_inputs import StateInputs
from compute_ops.config.state_selection import StateOperation as Op
from compute_ops.config.state_selection import StateRequest

_STATE = "~/state"
_READ = {
    "state_dir": _STATE,
    "retry": {
        "initial_backoff_seconds": 1,
        "max_backoff_seconds": 8,
        "max_attempts": 2,
    },
    "providers": {
        "vast": {"api_key_pass_entry": "secret-reference"},
        "elsewhere": None,
    },
}
_HOME = Path("/operator-home")


@pytest.mark.parametrize("op", [Op.BACKUP, Op.MIGRATE, Op.RESTORE_FROM])
def test_local_commands_check_state_only(op: Op) -> None:
    found = resolve_command(
        Inputs({"state_dir": _STATE, "providers": "CHANGE_ME", "retry": []}, {}),
        StateRequest(op),
        home=_HOME,
    )
    assert found == StateInputs(_HOME / "state")


@pytest.mark.parametrize(
    "op", [Op.FORGET_INSTANCE, Op.FORGET_VOLUME, Op.ADOPT, Op.RECORD_HOST_KEY]
)
def test_target_commands_do_not_need_rental_cleanup_ssh_or_other_access(op: Op) -> None:
    found = resolve_command(Inputs(_READ, {}), StateRequest(op, "vast"), home=_HOME)
    assert isinstance(found, StateInputs)
    assert found.reads is not None
    assert set(found.reads.access) == {"vast"}
    assert found.cleanup is None
    assert found.lock_wait_seconds is None
    assert found.key_path is None


@pytest.mark.parametrize("op", [Op.DESTROY_INSTANCE, Op.DESTROY_VOLUME])
def test_new_destroy_requires_limits_but_resume_does_not_replace_them(op: Op) -> None:
    with pytest.raises(EffectiveSettingError, match="cleanup_destroy_attempts"):
        resolve_command(Inputs(_READ, {}), StateRequest(op, "vast"), home=_HOME)
    data = {**_READ, "cleanup_destroy_attempts": 1, "cleanup_destroy_wait_seconds": 5}
    found = resolve_command(Inputs(data, {}), StateRequest(op, "vast"), home=_HOME)
    assert isinstance(found, StateInputs)
    assert found.cleanup is not None
    assert (found.cleanup.attempts, found.cleanup.wait_seconds) == (1, 5)
    pending = resolve_command(
        Inputs(_READ, {}),
        StateRequest(op, "vast", saved_delete_budget=True),
        home=_HOME,
    )
    assert isinstance(pending, StateInputs)
    assert pending.cleanup is None


def test_forget_attempt_uses_settlement_but_not_delete_policy() -> None:
    req = StateRequest(Op.FORGET_ATTEMPT, "vast")
    with pytest.raises(EffectiveSettingError, match="lock_wait_seconds"):
        resolve_command(Inputs(_READ, {}), req, home=_HOME)
    found = resolve_command(
        Inputs({**_READ, "lock_wait_seconds": 9}, {}), req, home=_HOME
    )
    assert isinstance(found, StateInputs)
    assert found.lock_wait_seconds == 9
    assert found.cleanup is None


def test_settlement_provider_cannot_be_inferred_from_configuration() -> None:
    with pytest.raises(EffectiveSettingError, match="qualified target provider"):
        StateRequest(Op.FORGET_ATTEMPT)
