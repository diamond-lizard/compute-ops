#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_damaged_instance_price.py
"""destroy-instance and forget go on over a damaged price of an instance."""

from typing import TYPE_CHECKING

import pytest
from cli_damaged_records_support import damaged, tables
from cli_resource_action_destroy_support import DESTROY, desk, sent
from cli_resource_action_support import Desk
from damaged_rate_support import ALL, HOURLY, INBOUND, UNKNOWN, saved_rates
from destroy_answers import DELETED, EMPTY, LIVE
from destroy_ledger import recorded
from destroy_records import instance
from destroy_support import site
from destroy_transports import Crashing
from fake_transport import ScriptedTransport

from compute_ops.cli.resource_action_forget import forget_command

if TYPE_CHECKING:
    from pathlib import Path

PRICE = f"its accepted price is {UNKNOWN}"


@pytest.mark.parametrize("sql", [HOURLY, INBOUND, ALL])
def test_destroy_instance_goes_on(tmp_path: Path, sql: str) -> None:
    place = site(tmp_path / "s")
    instance(place)
    root = place.access.root
    damaged(root, sql)
    before = saved_rates(root)
    at = desk(place, tmp_path, LIVE, LIVE, DELETED, EMPTY)
    done = at.invoke(DESTROY, "vast:9", "--yes")
    assert done.exit_code == 0, (done.stderr, done.exception)
    assert (PRICE in done.stderr) is (sql != INBOUND)
    assert "Destroyed instance vast:9." in done.stdout
    assert sent(at) == ["/api/v0/instances/9/"]
    assert recorded(place) == ()
    assert saved_rates(root) == before


def test_a_cut_short_destruction_is_run_again(tmp_path: Path) -> None:
    place = site(tmp_path / "s")
    instance(place)
    root = place.access.root
    damaged(root, HOURLY)
    before = saved_rates(root)
    proof = place.bound.account
    cut = Desk(tmp_path, root, Crashing([LIVE, LIVE]), proof)
    first = cut.invoke(DESTROY, "vast:9", "--yes")
    assert isinstance(first.exception, RuntimeError), first.stderr
    at = desk(place, tmp_path, LIVE, LIVE, DELETED, EMPTY)
    done = at.invoke(DESTROY, "vast:9", "--yes")
    assert done.exit_code == 0, (done.stderr, done.exception)
    assert sent(at) == ["/api/v0/instances/9/"]
    assert recorded(place) == ()
    assert saved_rates(root) == before


@pytest.mark.parametrize("force", [(), ("--force",)], ids=["plain", "force"])
@pytest.mark.parametrize("sql", [HOURLY, INBOUND, ALL])
def test_forget_goes_on(tmp_path: Path, sql: str, force: tuple[str, ...]) -> None:
    place = site(tmp_path / "s")
    instance(place)
    root = place.access.root
    damaged(root, sql)
    before = saved_rates(root)
    wire = ScriptedTransport([EMPTY, EMPTY])
    at = Desk(tmp_path, root, wire, place.bound.account, ["yes"])
    done = at.invoke(forget_command, "--instance", "vast:9", *force)
    assert done.exit_code == 0, (done.stderr, done.exception)
    assert recorded(place) == ()
    assert saved_rates(root) == before


def test_a_declined_forget_changes_nothing(tmp_path: Path) -> None:
    place = site(tmp_path / "s")
    instance(place)
    root = place.access.root
    damaged(root, HOURLY)
    before = tables(root)
    wire = ScriptedTransport([EMPTY, EMPTY])
    at = Desk(tmp_path, root, wire, place.bound.account, ["no"])
    done = at.invoke(forget_command, "--instance", "vast:9", "--force")
    assert done.exit_code == 1, (done.stderr, done.exception)
    assert tables(root) == before
