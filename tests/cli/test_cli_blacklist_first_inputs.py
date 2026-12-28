#!/usr/bin/env python3
# Run a first blacklist add without what it needs to ask, with make pytest.
"""A missing credential or provider setting asks nothing and creates nothing."""

from typing import TYPE_CHECKING

import pytest
from cli_blacklist_first_support import command_on, desk, refused_add
from cli_resource_action_support import Desk
from fake_transport import ScriptedTransport
from state_support import ACCOUNT

from compute_ops.core.credential_errors import CredentialError

if TYPE_CHECKING:
    from pathlib import Path


class _NoEntry(Desk):
    """A credential store without the configured entry."""

    def read_key(self, entry: str) -> str:
        self.entries.append(entry)
        message = f"No pass entry {entry}"
        raise CredentialError(message)


def test_a_missing_credential_publishes_nothing(tmp_path: Path) -> None:
    operator = _NoEntry(
        tmp_path, tmp_path / "state", ScriptedTransport([]), ACCOUNT, ["yes"]
    )
    said = refused_add(operator)
    assert said.startswith("Error: No pass entry ")
    assert (operator.prompts, len(operator.entries)) == ([], 1)
    assert not operator.root.exists()


@pytest.mark.parametrize("name", ["providers", "retry"])
def test_missing_provider_settings_create_nothing(tmp_path: Path, name: str) -> None:
    operator = desk(tmp_path, "yes")
    done = operator.invoke(
        command_on, "add", "--provider", "vast", "7", without=(name,)
    )
    assert (done.exit_code, done.stdout) == (1, ""), done.stderr
    assert name in done.stderr
    assert (operator.prompts, operator.entries) == ([], [])
    assert not operator.root.exists()
