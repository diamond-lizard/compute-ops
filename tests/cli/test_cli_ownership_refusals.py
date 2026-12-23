#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_ownership_refusals.py
"""Without the bound personal account nothing is listed, sent or changed."""

from typing import TYPE_CHECKING

import pytest
from cli_ownership_support import OPERATIONS, desk, owned_site, prepare
from ownership_wire import UNAVAILABLE
from report_support import tree_state

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize("name", OPERATIONS)
def test_another_account_is_refused_before_any_listing_or_mutation(
    tmp_path: Path, name: str
) -> None:
    place = owned_site(tmp_path)
    at, wire = desk(tmp_path, place.access.root, account=99)
    run = prepare(name, at, place)
    before = tree_state(place.access.root)
    done = run()
    assert tree_state(place.access.root) == before
    assert done.exit_code == 1, done.output
    assert "Account binding mismatch" in done.stderr
    assert wire.others == []


@pytest.mark.parametrize("why", UNAVAILABLE)
@pytest.mark.parametrize("name", OPERATIONS)
def test_an_unavailable_proof_refuses_without_a_listing_or_mutation(
    tmp_path: Path, name: str, why: str
) -> None:
    place = owned_site(tmp_path)
    at, wire = desk(tmp_path, place.access.root)
    changed, shown = UNAVAILABLE[why]
    vars(wire).update(changed)
    run = prepare(name, at, place)
    before = tree_state(place.access.root)
    done = run()
    assert tree_state(place.access.root) == before
    assert done.exit_code == 1, done.output
    assert shown in done.stderr
    assert "Traceback" not in done.stderr
    assert wire.others == []
