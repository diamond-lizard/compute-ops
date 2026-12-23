#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_ownership_midway.py
"""A proof which fails or changes at the question stops under the writer lock."""

from functools import partial
from typing import TYPE_CHECKING

import pytest
from cli_ownership_questions import READS, question
from cli_ownership_support import desk
from ownership_wire import UNAVAILABLE
from report_support import tree_state

from compute_ops.cli.resource_action_records import adopt_command
from compute_ops.core.state.locks import writer

if TYPE_CHECKING:
    from pathlib import Path

    from click.testing import Result
    from ownership_wire import Owned

FAILURES = ("401", "5xx", "lost")


def stopped(done: Result, shown: str) -> None:
    assert done.exit_code == 1, done.output
    assert shown in done.stderr
    assert "Traceback" not in done.stderr
    errors = [line for line in done.stderr.splitlines() if "Error: " in line]
    assert len(errors) == 1


def fail(why: str, wire: Owned) -> None:
    vars(wire).update(UNAVAILABLE[why][0])


@pytest.mark.parametrize("why", FAILURES)
@pytest.mark.parametrize("name", READS)
def test_a_proof_failing_at_the_question_changes_nothing(
    tmp_path: Path, name: str, why: str
) -> None:
    asked = question(name, tmp_path, partial(fail, why))
    before = tree_state(asked.root)
    stopped(asked.run(), UNAVAILABLE[why][1])
    assert {sent.method for sent in asked.wire.others} == {"GET"}
    assert len(asked.wire.others) == len(READS[name])
    assert tree_state(asked.root) == before
    with writer(asked.root):
        pass


@pytest.mark.parametrize("why", FAILURES)
def test_a_proof_failing_at_the_storage_question_creates_no_state(
    tmp_path: Path, why: str
) -> None:
    root = tmp_path / "fresh"
    at, wire = desk(tmp_path, root)
    at.replies, at.during = ["yes"], partial(fail, why, wire)
    stopped(at.invoke(adopt_command, "--instance", "vast:9"), UNAVAILABLE[why][1])
    assert not (root / "active").exists()
    assert not (root / "publication.v1").exists()
    assert wire.others == []
    with writer(root, create=True):
        pass


@pytest.mark.parametrize(
    ("name", "shown"),
    [
        ("destroy-volume", "different resource or account"),
        ("forget-attempt", "Account binding mismatch"),
        ("record-host-key", "account changed"),
    ],
)
def test_an_account_switched_at_the_question_changes_nothing(
    tmp_path: Path, name: str, shown: str
) -> None:
    asked = question(name, tmp_path, lambda wire: setattr(wire, "account", 99))
    before = tree_state(asked.root)
    stopped(asked.run(), shown)
    assert len(asked.wire.others) == len(READS[name])
    assert {sent.method for sent in asked.wire.others} == {"GET"}
    assert tree_state(asked.root) == before
