#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_setup.py
"""Setup checks are reported together; only a personal key passes them all."""

import json
from typing import TYPE_CHECKING

import pytest
from cli_search_support import ENTRY
from cli_setup_support import Account, run, settings

from compute_ops.core.credential_errors import EmptyEntryError

if TYPE_CHECKING:
    from pathlib import Path


def written(folder: Path, **replacements: object) -> Path:
    path = folder / "config.yml"
    path.write_text(json.dumps({**settings(folder), **replacements}))
    return path


@pytest.mark.parametrize(
    ("team", "code", "owner"),
    [(None, 0, "ok"), (5, 1, "failed")],
    ids=["personal", "team"],
)
def test_every_check_is_listed_and_the_owner_is_proven_or_refused(
    tmp_path: Path, team: int | None, code: int, owner: str
) -> None:
    done = run(written(tmp_path), Account(team=team))
    lines = done.stdout.splitlines()
    assert (done.exit_code, done.stderr) == (code, "")
    outcomes = [line.split(":")[0] for line in lines]
    assert outcomes == ["ok", "ok", "ok", "ok", owner, "ok", "ok"]
    assert ("team keys are not supported" in lines[4]) is (team is not None)
    assert not (tmp_path / "state").exists()


def test_independent_settings_problems_are_reported_together(tmp_path: Path) -> None:
    done = run(written(tmp_path, image="CHANGE_ME", disk_gb=0), Account())
    first = done.stdout.splitlines()[0]
    assert done.exit_code == 1
    assert "image" in first
    assert "disk_gb" in first


def test_an_unregistered_key_fails_without_changing_the_account(
    tmp_path: Path,
) -> None:
    account = Account(registered=False)
    done = run(written(tmp_path), account)
    assert done.exit_code == 1
    assert "failed: vast SSH key registration: key not registered" in done.stdout
    assert {r.method for r in account.requests if "/ssh" in r.url} == {"GET"}


def test_an_unreadable_credential_holds_back_only_the_provider_checks(
    tmp_path: Path,
) -> None:
    def refuse(entry: str) -> str:
        raise EmptyEntryError(entry)

    account = Account()
    done = run(written(tmp_path), account, refuse)
    assert done.exit_code == 1
    assert "ok: SSH private key" in done.stdout
    assert "failed: vast credentials" in done.stdout
    assert "not attempted: vast instance search" in done.stdout
    assert ENTRY not in done.output
    assert account.requests == []


def test_an_unsupported_provider_does_not_hide_vast(tmp_path: Path) -> None:
    providers = {"vast": {"api_key_pass_entry": ENTRY}, "elsewhere": {}}
    done = run(written(tmp_path, providers=providers), Account())
    assert done.exit_code == 1
    assert "not attempted: elsewhere instance search" in done.stdout
    assert "ok: vast instance search" in done.stdout


def test_a_missing_file_points_to_init_config(tmp_path: Path) -> None:
    done = run(tmp_path / "absent.yml", Account())
    assert done.exit_code == 1
    assert "init-config" in done.stdout
    assert done.stdout.splitlines()[2] == (
        "not attempted: state directory: no usable configuration file"
    )


def test_an_unusable_state_setting_leaves_the_state_line_untried(
    tmp_path: Path,
) -> None:
    done = run(written(tmp_path, state_dir="CHANGE_ME"), Account())
    assert done.exit_code == 1
    assert done.stdout.splitlines()[2] == (
        "not attempted: state directory: state_dir is not usable"
    )
