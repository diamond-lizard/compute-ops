#!/usr/bin/env python3
# Check supported backup, report, search and setup calls on disposable inputs.
"""The read operations change no state; backup writes only its own artifact."""

import json
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Never

import pytest
from destroy_answers import EMPTY, UNLISTED
from library_api_support import rig_session, session_at
from rental_selection_terms_support import ASK
from vast_rental_adapter_support import Rig

from compute_ops import DEFAULT_TOOL_IDENTITY
from compute_ops.core.state.snapshots import local_evidence
from compute_ops.maintenance import backup_state
from compute_ops.reports import (
    CheckStatus,
    InstanceQuery,
    RenderOptions,
    ReportMode,
    build_report,
    check_setup,
    render_report,
    search_instances,
)

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site


def no_pins(_path: Path) -> Never:
    message = "An installation without pins needs no fingerprint"
    raise AssertionError(message)


@pytest.mark.parametrize("explicit", [False, True], ids=["default", "to"])
def test_backup_goes_where_asked_and_never_into_the_live_tree(
    installed_site: Site, tmp_path: Path, *, explicit: bool
) -> None:
    root = installed_site.access.root
    to = tmp_path / "copy" if explicit else None
    before = local_evidence(root).observed
    path = backup_state(root, no_pins, to).path
    assert path.exists()
    assert path == to if explicit else path.parent == root / "backups"
    assert not path.is_relative_to(root / "active")
    assert local_evidence(root).observed == before


def test_partial_volume_coverage_makes_an_empty_report_incomplete(
    installed_site: Site,
) -> None:
    root = installed_site.access.root
    before = local_evidence(root).observed
    session, wire = session_at(installed_site, EMPTY, UNLISTED)
    options = RenderOptions(
        mode=ReportMode.STATUS, as_json=True, now=datetime(2026, 1, 1, tzinfo=UTC)
    )
    rendered = render_report(build_report(session), options)
    assert rendered.exit_code == 3
    document = json.loads(rendered.text)
    assert document["resources"] == []
    gap = {"provider": "vast", "kind": "volume", "coverage": "partial"}
    assert document["provider_errors"] == [gap | {"reason": None, "cause": None}]
    assert [request.method for request in wire.requests] == ["GET", "GET"]
    assert local_evidence(root).observed == before


def test_search_returns_quotes_with_opaque_handles_and_creates_nothing(
    tmp_path: Path,
) -> None:
    rig = Rig(tmp_path)
    found = search_instances(rig_session(rig), InstanceQuery(ASK.need))
    assert [quote.handle for quote in found] == [ASK.instance.native_id]
    assert not rig.wire.sent("PUT")


def test_setup_check_reports_a_missing_config_as_a_failed_check(
    tmp_path: Path,
) -> None:
    env = {"HOME": str(tmp_path)}
    results = check_setup(env, selected=tmp_path / "missing.yml")
    assert results[0].status is CheckStatus.FAILED
    assert "state directory" not in {item.name for item in results}
    assert list(tmp_path.iterdir()) == []


def test_setup_check_defaults_to_the_configured_directory(tmp_path: Path) -> None:
    results = check_setup({"XDG_CONFIG_HOME": str(tmp_path)})
    assert results[0].status is CheckStatus.FAILED
    assert str(tmp_path / DEFAULT_TOOL_IDENTITY.config_dir_name) in results[0].detail
