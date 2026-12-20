#!/usr/bin/env python3
# Verify report and recovery scopes without constructing a provider client.
"""Successful access settings and missing verification remain separate."""

from pathlib import Path

import pytest

from compute_ops.config.effective_values import EffectiveSettingError, Inputs
from compute_ops.config.resolve import resolve_command
from compute_ops.config.state_inputs import StateInputs
from compute_ops.config.state_selection import StateOperation as Op
from compute_ops.config.state_selection import StateRequest

_FILE = {
    "state_dir": "/selected/state",
    "retry": {
        "initial_backoff_seconds": 1,
        "max_backoff_seconds": 8,
        "max_attempts": 2,
    },
    "providers": {"vast": {"api_key_pass_entry": "entry"}, "unavailable": None},
}


def test_reconcile_retains_other_results_without_key_or_billing_settings() -> None:
    found = resolve_command(Inputs(_FILE, {}), StateRequest(Op.RECONCILE))
    assert isinstance(found, StateInputs)
    assert found.reads is not None
    assert set(found.reads.access) == {"vast"}
    assert set(found.reads.failures) == {"unavailable"}
    assert found.key_path is None
    assert found.charges_days is None


def test_status_resolves_key_but_validates_billing_window_only_on_request() -> None:
    file = {
        **_FILE,
        "ssh_private_key_path": "~/key",
        "charges_lookback_days": "CHANGE_ME",
    }
    found = resolve_command(
        Inputs(file, {}), StateRequest(Op.STATUS), home=Path("/operator")
    )
    assert isinstance(found, StateInputs)
    assert found.key_path == Path("/operator/key")
    assert found.charges_days is None
    charges = StateRequest(Op.STATUS, charges=True)
    with pytest.raises(EffectiveSettingError, match="charges_lookback_days"):
        resolve_command(Inputs(file, {}), charges)
    billed = resolve_command(Inputs({**file, "charges_lookback_days": 14}, {}), charges)
    assert isinstance(billed, StateInputs)
    assert billed.charges_days == 14


def test_restore_from_verifies_only_incoming_scopes_when_needed() -> None:
    incoming = StateRequest(Op.RESTORE_FROM, evidenced_providers=("vast",))
    found = resolve_command(Inputs(_FILE, {}), incoming)
    assert isinstance(found, StateInputs)
    assert found.reads is not None
    assert set(found.reads.access) == {"vast"}
    assert not found.reads.failures


def test_resume_preserves_missing_access_for_evidenced_providers() -> None:
    request = StateRequest(Op.RESTORE_RESUME, evidenced_providers=("vast", "unknown"))
    found = resolve_command(Inputs(_FILE, {}), request)
    assert isinstance(found, StateInputs)
    assert found.reads is not None
    assert set(found.reads.access) == {"vast"}
    assert set(found.reads.failures) == {"unavailable", "unknown"}
    malformed = resolve_command(
        Inputs({**_FILE, "providers": "CHANGE_ME"}, {}), request
    )
    assert isinstance(malformed, StateInputs)
    assert malformed.reads is not None
    assert malformed.reads.discovery_error is not None
    assert set(malformed.reads.failures) == {"vast", "unknown"}
