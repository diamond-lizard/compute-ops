#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_rent_prior_deletions.py
"""An unfinished earlier deletion says how to finish it, on real state."""

from dataclasses import replace
from typing import TYPE_CHECKING

from destroy_resume_support import VOLUME, KindPort, resume, strand
from port_support import at
from rent_preview_support import preview, reopened
from rental_later_recovery_support import interrupted, rows

from compute_ops.core.deletion_port import Sent
from compute_ops.core.misfit_text import unfit
from compute_ops.core.rent_prior_report import prior_lines
from compute_ops.core.rent_report import Prior
from compute_ops.core.rent_types import RentResult, Status
from compute_ops.core.rental_recovery_report import Recovery
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY
from compute_ops.providers.base.verified_account import VerifiedAccount

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site

    from compute_ops.core.destroy_resume_results import Result


def said(done: tuple[Result, ...]) -> str:
    (line,) = prior_lines(Prior(done, Recovery(), DEFAULT_TOOL_IDENTITY))
    return line


def stalling() -> KindPort:
    seen: list[Presence | BaseException] = [Presence.LIVE, Presence.UNKNOWN]
    return KindPort(seen, [Sent(Reply.UNKNOWN), Sent(Reply.DELETED)])


def test_a_stalled_instance_deletion_names_the_command(installed_site: Site) -> None:
    strand(installed_site, at())
    line = said(resume(installed_site, stalling()))
    assert "1 tries remain" in line
    assert line.endswith("; to delete: compute-ops destroy-instance vast:9")


def test_a_stalled_volume_deletion_says_what_goes_first(installed_site: Site) -> None:
    strand(installed_site, at("11", VOLUME))
    line = said(resume(installed_site, stalling()))
    assert line.endswith(
        "; to delete: compute-ops destroy-volume vast:11, "
        "only after every instance using it is gone"
    )


def test_a_spent_deletion_names_its_command_once(installed_site: Site) -> None:
    strand(installed_site, at(), tries=1, before=True)
    line = said(resume(installed_site, KindPort([Presence.LIVE])))
    assert line.count("destroy-instance vast:9") == 1


def test_another_accounts_deletion_gets_no_command(installed_site: Site) -> None:
    strand(installed_site, at())
    proof = installed_site.bound.account
    other = VerifiedAccount("vast", "0002:other", proof.verified_at)
    line = said(resume(installed_site, KindPort([Presence.LIVE]), other))
    assert "has another account" in line
    assert "destroy-" not in line


def test_an_instance_which_cannot_be_destroyed_gets_no_command(
    installed_site: Site,
) -> None:
    strand(installed_site, at())
    (done,) = resume(installed_site, stalling())
    misfit = replace(done, detail=unfit("compute-ops", "vast:9"))
    assert "destroy-instance" not in said((misfit,))


def test_a_blocked_rent_says_how_to_delete_what_survives(tmp_path: Path) -> None:
    bound = interrupted(tmp_path, "instance")
    ((label,),) = rows(bound, "SELECT label FROM attempt WHERE kind = 'instance'")
    scene = reopened(bound)
    found = preview(scene)
    assert isinstance(found, RentResult)
    assert found.status is Status.BLOCKED
    assert (
        "; to delete: compute-ops destroy-volume vast:0011, only after the "
        f"instance with label {label} is gone and its rental attempt is released "
        "with forget --rental-attempt"
    ) in found.detail
    assert "destroy-instance" not in found.detail
