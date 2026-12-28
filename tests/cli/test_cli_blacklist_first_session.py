#!/usr/bin/env python3
# Run a first blacklist add around its provider session, with make pytest.
"""A stored entry is reported as stored, and state found meanwhile is used."""

from contextlib import contextmanager
from dataclasses import replace
from typing import TYPE_CHECKING

from cli_blacklist_first_support import ADDED, add, command_on, desk
from cli_resource_action_support import Desk
from fake_transport import ScriptedTransport
from library_api_support import empty_account
from state_support import ACCOUNT

from compute_ops.core.state.snapshots import local_evidence
from compute_ops.maintenance import DurableStorage, bind_state, read_blacklist

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from pathlib import Path

    import click

    from compute_ops.api import LocalState, RetryConfig, VastSession
    from compute_ops.cli.resource_action_host import ResourceHost

UNCLOSED = "Closing the provider session failed (RuntimeError)."


def _unclosable(machine: Callable[[], ResourceHost]) -> click.Command:
    """Build the commands over sessions which fail to close."""
    host = machine()
    opener = host.session.open_session

    @contextmanager
    def session(
        key: str, local: LocalState, retry: RetryConfig
    ) -> Iterator[VastSession]:
        with opener(key, local, retry) as opened:
            yield opened
        message = "not closed"
        raise RuntimeError(message)

    actions = replace(host.session, open_session=session)
    return command_on(lambda: replace(host, session=actions))


def test_a_session_which_fails_to_close_keeps_the_entry(tmp_path: Path) -> None:
    operator = desk(tmp_path, "yes")
    done = operator.invoke(_unclosable, "add", "--provider", "vast", "7")
    assert (done.exit_code, done.stdout) == (0, ADDED), done.stderr
    assert done.stderr.splitlines()[-1] == UNCLOSED
    assert len(read_blacklist(operator.root).entries) == 1


class _Overtaken(Desk):
    """Another process creates the state while the credential is read."""

    def read_key(self, entry: str) -> str:
        session = empty_account(self.root, ACCOUNT)
        bind_state(session, DurableStorage(self.folder))
        return super().read_key(entry)


def test_state_found_before_the_question_gets_an_ordinary_add(
    tmp_path: Path,
) -> None:
    root = tmp_path / "state"
    operator = _Overtaken(tmp_path, root, ScriptedTransport([]), ACCOUNT)
    done = add(operator)
    assert (done.exit_code, done.stdout) == (0, ADDED), done.stderr
    assert (operator.prompts, len(operator.entries)) == ([], 1)
    assert len(read_blacklist(root).entries) == 1
    observed = local_evidence(root).observed
    assert observed is not None
    assert observed.revision == 2
