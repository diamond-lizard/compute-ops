"""Tests for verifying that a workspace volume is complete and valid."""

from pathlib import Path

import pytest
from fake_ssh import ScriptedSsh, target

from vast_engine.command_runner import CommandResult
from vast_engine.instance_access import Access
from vast_engine.volume_contents import (
    CHECKOUT_MARKER,
    MARKERS,
    VENV_MARKER,
    WEIGHTS_MARKER,
    WorkspaceIncompleteError,
    check_contents,
    missing_markers,
)

MOUNT = "/volume"


def access_answering(
    top: str, checkout: str, venv: str, tmp_path: Path
) -> Access:
    """Return an access whose three listings answer in order."""
    return Access(
        transport=ScriptedSsh(
            results=[
                CommandResult(0, top, ""),
                CommandResult(0, checkout, ""),
                CommandResult(0, venv, ""),
            ]
        ),
        target=target(),
        state_dir=tmp_path,
    )


def listings_for(markers_present: tuple[str, ...]) -> tuple[str, str, str]:
    """Return the three listings a workspace with these markers would give."""
    top = []
    checkout = []
    venv = []
    if CHECKOUT_MARKER in markers_present:
        top.append("speakjump4")
        checkout.append(".git")
    if VENV_MARKER in markers_present:
        venv.append("pyvenv.cfg")
    if WEIGHTS_MARKER in markers_present:
        top.append("weights")
    return ("\n".join(top), "\n".join(checkout), "\n".join(venv))


def test_a_complete_workspace_passes_unchallenged(tmp_path: Path) -> None:
    top, checkout, venv = listings_for(MARKERS)
    check_contents(access_answering(top, checkout, venv, tmp_path), MOUNT)


def test_every_missing_marker_is_named_in_the_refusal(tmp_path: Path) -> None:
    top, checkout, venv = listings_for(())
    with pytest.raises(WorkspaceIncompleteError) as raised:
        check_contents(access_answering(top, checkout, venv, tmp_path), MOUNT)
    for marker in MARKERS:
        assert marker in str(raised.value)


def test_a_partially_built_workspace_names_what_is_absent(tmp_path: Path) -> None:
    present: tuple[str, ...] = (MARKERS[0],)
    absent = MARKERS[1:]
    top, checkout, venv = listings_for(present)
    with pytest.raises(WorkspaceIncompleteError) as raised:
        check_contents(access_answering(top, checkout, venv, tmp_path), MOUNT)
    for marker in absent:
        assert marker in str(raised.value)


def test_missing_markers_judges_three_listings_independently() -> None:
    missing = missing_markers(
        "speakjump4\nweights", ".git", ""
    )
    assert missing == ("speakjump4/.venv/pyvenv.cfg",)
