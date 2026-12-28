#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_linked_state_restore.py
"""A restore installs at neither place once the link it showed has changed."""

from contextlib import contextmanager
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

import pytest
from cli_restore_support import Machine, plain_backup
from installation_support import install
from link_support import linked, retargeting, two_places
from restore_install_script import OTHER
from state_support import ACCOUNT

from compute_ops.core.state.snapshots import local_evidence

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from compute_ops import VerifiedAccount
    from compute_ops.api import LocalState, RetryConfig, VastSession
    from compute_ops.providers.vast.vast_client import VastClient


@dataclass
class _Moving(Machine):
    """Point the link to ``target`` while being asked."""

    target: str = "second"

    def answer(self, prompt: str) -> str:
        """Change the link, then give the scripted reply."""
        retargeting(self.root, self.folder / self.target)()
        return super().answer(prompt)


@dataclass
class _MovingLater(Machine):
    """Point the link elsewhere at the account proof made under the lock."""

    proofs: int = 0

    def prove(self, _client: VastClient) -> VerifiedAccount:
        """Count the proofs and change the link at the second."""
        self.proofs += 1
        if self.proofs > 1:
            retargeting(self.root, self.folder / "second")()
        return ACCOUNT

    @contextmanager
    def session(
        self, key: str, local: LocalState, _retry: RetryConfig
    ) -> Iterator[VastSession]:
        """Open the usual session under the counting proof."""
        with super().session(key, local, _retry) as opened:
            yield replace(opened, verify=self.prove)


@pytest.mark.parametrize("target", ["second", "gone"], ids=["moved", "broken"])
def test_a_restore_refuses_a_link_changed_during_the_question(
    tmp_path: Path, target: str
) -> None:
    first, second, link = two_places(tmp_path)
    machine = _Moving(tmp_path, proof=ACCOUNT, target=target)
    result = machine.run("--from", str(plain_backup(tmp_path)))
    assert (result.exit_code, machine.asked) == (1, 1), result.stderr
    assert f"through a symbolic link:\n  {link}\n" in result.stderr
    assert "restored records survive a crash" in result.stderr
    assert "create a new database" not in result.stderr
    assert "storage location changed" in result.stderr
    assert list(first.iterdir()) == list(second.iterdir()) == []
    assert not (tmp_path / "gone").exists()


def test_a_restore_to_an_unusable_path_says_nothing_changed(tmp_path: Path) -> None:
    linked(tmp_path / "state", tmp_path / "gone")
    machine = Machine(tmp_path, proof=ACCOUNT)
    result = machine.run("--from", str(plain_backup(tmp_path)))
    assert (result.exit_code, machine.asked) == (1, 0), result.stderr
    assert "Cannot use state directory" in result.stderr
    assert "; nothing was changed" in result.stderr
    assert not (tmp_path / "gone").exists()


def test_a_restore_looks_again_under_the_writer_lock(tmp_path: Path) -> None:
    first, second, _ = two_places(tmp_path)
    before = install(first, OTHER)
    machine = _MovingLater(tmp_path)
    result = machine.run("--from", str(plain_backup(tmp_path)))
    assert (result.exit_code, machine.proofs) == (1, 2), result.stderr
    assert "storage location changed" in result.stderr
    assert local_evidence(first).observed == before
    assert list(second.iterdir()) == []
