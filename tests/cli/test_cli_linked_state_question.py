#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_linked_state_question.py
"""The whole question about creating state, for each kind of location."""

from pathlib import Path

import pytest
from cli_linked_question_text import (
    EARLIER,
    EFFECTS,
    FOUND,
    LINK,
    REAL,
    STORAGE,
    WHERE,
    WHERE_LINKED,
)

from compute_ops.cli.ancestor_climb import ClimbStop
from compute_ops.cli.durable_ancestor import DurableAncestor
from compute_ops.cli.first_state_question import first_state_question
from compute_ops.cli.shown_storage import ShownStorage
from compute_ops.core.state.filesystem import Mount, native_filesystem
from compute_ops.core.state.state_root import real_root


def shown(configured: str, stop: ClimbStop) -> ShownStorage:
    path = Path(FOUND[stop][0])
    ancestor = DurableAncestor(path, stop, Mount(1, 2), (1, 3))
    return ShownStorage(Path(REAL), Path(configured), ancestor, native_filesystem())


@pytest.mark.parametrize("stop", list(FOUND), ids=lambda stop: stop.name)
@pytest.mark.parametrize("through", [True, False], ids=["link", "no-link"])
def test_the_question_is_worded_exactly(stop: ClimbStop, *, through: bool) -> None:
    configured = "/home/u/state" if through else REAL
    link = LINK if through else ""
    expected = (
        f"No records were found in the state directory:\n  {REAL}\n{link}\n"
        f"{STORAGE}{FOUND[stop][1]}\n\n{EFFECTS}\n{EARLIER}"
        f"{WHERE_LINKED if through else WHERE}"
    )
    question = first_state_question(shown(configured, stop), "0001:owner")
    assert question == expected


def test_a_path_cannot_break_the_layout() -> None:
    hostile = shown("/home/u/a\nb\x1b", ClimbStop.MOUNT_EDGE)
    question = first_state_question(hostile, "0001:owner")
    assert "\n  /home/u/a\\nb\\x1b\n" in question
    assert "\x1b" not in question


def test_a_relative_path_is_not_called_a_link() -> None:
    relative = Path("no-such-state-directory")
    root = real_root(relative)
    fs = native_filesystem()
    found = ShownStorage.find(configured=relative, root=root, fs=fs)
    assert (root, found.linked()) == (Path.cwd() / relative, [])
    found.require_unchanged()


def test_a_doubled_leading_slash_is_not_called_a_link(tmp_path: Path) -> None:
    doubled = Path(f"/{tmp_path / 'state'}")
    root = real_root(doubled)
    fs = native_filesystem()
    found = ShownStorage.find(configured=doubled, root=root, fs=fs)
    assert (doubled.anchor, found.linked()) == ("//", [])
    found.require_unchanged()
