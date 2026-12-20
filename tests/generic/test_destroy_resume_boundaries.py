#!/usr/bin/env python3
# Check what resuming refuses: other accounts, unknown evidence and restored work.
"""Nothing is sent or rewritten, and every refusal says what may still bill."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from destroy_ledger import deletions, try_outcomes
from destroy_recovery_support import restore
from destroy_resume_support import KindPort, resume, strand
from destroy_support import site
from port_support import at
from state_support import ACCOUNT

from compute_ops.core.destroy_resume import resume_interrupted
from compute_ops.core.destroy_resume_results import Status
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.locks import writer
from compute_ops.core.state.schema import StateError

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site

STRANDED = (("instance", "9", "pending"),)


def unchanged(place: Site, port: KindPort) -> None:
    assert port.sends == []
    assert (deletions(place), try_outcomes(place)) == (STRANDED, ("in_flight",))


def test_an_unavailable_provider_is_reported_and_nothing_changes(
    installed_site: Site,
) -> None:
    place = installed_site
    strand(place, at())
    port = KindPort([Presence.LIVE])
    (done,) = resume(place, port, provider="elsewhere")
    assert done.status is Status.UNRESOLVED
    assert "instance vast:9" in done.detail
    assert "billing" in done.detail
    assert port.calls == []
    unchanged(place, port)


def test_a_proof_for_another_account_neither_reads_nor_sends(
    installed_site: Site,
) -> None:
    place = installed_site
    strand(place, at())
    port = KindPort([Presence.LIVE])
    other = replace(ACCOUNT, account_id="0002:other")
    (done,) = resume(place, port, proof=other)
    assert done.status is Status.ACCOUNT
    assert port.calls == []
    unchanged(place, port)


def test_unknown_evidence_is_reported_without_a_send_or_a_ledger_change(
    installed_site: Site,
) -> None:
    place = installed_site
    strand(place, at())
    port = KindPort([Presence.UNKNOWN])
    (done,) = resume(place, port)
    assert done.status is Status.UNKNOWN
    assert port.calls == [("inventory", "instance", "9")]
    unchanged(place, port)


def test_nothing_resumes_while_a_restoration_recovery_is_pending(
    installed_site: Site,
) -> None:
    place = installed_site
    strand(place, at())
    restore(place)
    port = KindPort([Presence.LIVE])
    assert resume(place, port) == ()
    assert port.calls == []
    unchanged(place, port)


def test_a_writer_for_another_root_is_refused_before_any_provider_is_resolved(
    installed_site: Site, tmp_path: Path
) -> None:
    named: list[str] = []
    other = site(tmp_path / "elsewhere")
    root = installed_site.access.root
    with writer(root) as owner, pytest.raises(StateError, match="different state"):
        resume_interrupted(owner, other.access, named.append, other.naps)
    assert named == []
