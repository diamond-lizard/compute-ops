#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_rent_auto_blacklist_login.py
"""A refused key is no fault of the machine unless the last login said otherwise."""

from dataclasses import replace
from typing import TYPE_CHECKING

from auto_blacklist_support import entries, reporting
from auto_blacklist_text import LIMIT_REASON, OPTION, added_line
from refusing_ssh import Refusing
from rental_selection_terms_support import ASK

from compute_ops.api_outcomes import Blacklisting

if TYPE_CHECKING:
    from pathlib import Path


def test_a_refused_last_login_at_the_limit_adds_nothing(tmp_path: Path) -> None:
    rig, _ = reporting(tmp_path)
    rig.ssh = Refusing(10**6)
    result = rig.rent()
    assert result.delivery is not None
    assert "InstanceNeverReadyError" in result.detail
    assert result.delivery.blacklisting is Blacklisting.NOT_APPLICABLE
    assert OPTION in result.detail
    assert entries(rig.access.root) == ()


def test_a_refusal_followed_by_silence_until_the_limit_lists(tmp_path: Path) -> None:
    rig, _ = reporting(tmp_path)
    rig.ssh = Refusing(2)
    rig.ssh.up = False
    result = rig.rent()
    assert added_line(LIMIT_REASON) in result.detail
    assert len(entries(rig.access.root)) == 1


def test_a_login_refused_for_its_whole_period_adds_nothing(tmp_path: Path) -> None:
    rig, _ = reporting(tmp_path)
    rig.ssh = Refusing(10**6)
    longer = replace(ASK, policy=replace(ASK.policy, readiness_timeout_s=1200))
    result = rig.rent(longer)
    assert "SshAuthenticationError" in result.detail
    assert OPTION in result.detail
    assert entries(rig.access.root) == ()


def test_a_ready_rental_says_nothing_of_the_blacklist(tmp_path: Path) -> None:
    rig, _ = reporting(tmp_path)
    result = rig.rent()
    assert result.delivery is not None
    note = result.delivery.blacklist_note
    assert (result.delivery.blacklisting, note) == (Blacklisting.NOT_APPLICABLE, "")
    assert entries(rig.access.root) == ()
