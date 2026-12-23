#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_ownership_reports.py
"""Status says why an account is unverified and never calls resources missing."""

import json
from typing import TYPE_CHECKING

import pytest
from cli_ownership_support import owned_site
from cli_report_support import Machine
from cli_report_wire import Listings
from destroy_records import instance
from ownership_wire import UNAVAILABLE, UNPROVEN, Owned, verifier
from vast_report_support import instance as listed

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize("why", [*UNAVAILABLE, "other-account"])
def test_status_without_the_account_lists_and_concludes_nothing(
    tmp_path: Path, why: str
) -> None:
    place = owned_site(tmp_path)
    instance(place)
    inner = Listings()
    wire = Owned(inner)
    changed, _ = UNAVAILABLE.get(why, ({"account": 99}, ""))
    vars(wire).update(changed)
    machine = Machine(tmp_path, place.access.root, wire=wire, verifier=verifier())
    done = machine.run("status", machine.config(), "--json")
    assert done.exit_code == 3, done.output
    (problem,) = json.loads(done.stdout)["provider_errors"]
    wanted = "account_mismatch" if why == "other-account" else "account_unverified"
    assert problem["reason"] == wanted
    assert "disappearance" not in done.stdout
    assert "gone_after" not in done.stdout
    assert inner.requests == []


def test_status_explains_an_unproven_key_in_words(tmp_path: Path) -> None:
    place = owned_site(tmp_path)
    wire = Owned(Listings(), team=5)
    machine = Machine(tmp_path, place.access.root, wire=wire, verifier=verifier())
    done = machine.run("status", machine.config())
    assert done.exit_code == 3
    assert UNPROVEN in done.stdout
    assert "team keys are not supported" in done.stdout


def test_status_lists_instances_and_stays_incomplete_for_volumes(
    tmp_path: Path,
) -> None:
    place = owned_site(tmp_path)
    ours = {**listed(9), "label": instance(place).target.label}
    wire = Owned(Listings(rows=[ours], foreign=1))
    machine = Machine(tmp_path, place.access.root, wire=wire, verifier=verifier())
    done = machine.run("status", machine.config(), "--json")
    assert done.exit_code == 3, done.output
    document = json.loads(done.stdout)
    (row,) = document["resources"]
    assert (row["id"], row["owned"], row["recorded"]) == ("9", True, True)
    (other,) = document["other_resources"]
    assert (other["provider"], other["count"], other["rows"]) == ("vast", 1, [])
    (gap,) = document["provider_errors"]
    assert (gap["kind"], gap["coverage"]) == ("volume", "partial")
