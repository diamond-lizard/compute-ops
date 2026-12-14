#!/usr/bin/env python3
# Exercise private directory selection and cleanup with make pytest.
"""Check the selection policy without requiring a particular host mount layout."""

import stat
from pathlib import Path

import pytest
from storage_probe import Storage
from temp_storage import PERSISTENT_ROOT, ROUTINE_ROOT, Choice, choices, workspace


def test_automatic_selection_skips_missing_and_non_ram(tmp_path: Path) -> None:
    roots = [tmp_path / name for name in ("missing", "disk", "ram")]
    roots[1].mkdir()
    roots[2].mkdir()

    def probe(path: Path) -> Storage:
        return Storage("xfs", persistent=True) if path == roots[1] else Storage("tmpfs")

    candidates = (Choice(p, "automatic tmpfs", ram_only=True) for p in roots)
    with workspace(candidates, persistent=False, inspect=probe) as (base, fs, _):
        assert base.parent.parent == roots[2]
        assert fs.kind == "tmpfs"
        assert not base.exists()
        assert stat.S_IMODE(base.parent.stat().st_mode) == 0o700
    assert not base.parent.exists()


def test_routine_fallback_uses_existing_pytest_parent(tmp_path: Path) -> None:
    env = {"PYTEST_DEBUG_TEMPROOT": str(tmp_path)}
    last = list(choices(env, persistent=False))[-1]
    unknown = Storage("unknown")
    scope = workspace(iter([last]), persistent=False, inspect=lambda _: unknown)
    with scope as (base, _, reason):
        assert reason == "pytest default"
        assert base.parent.parent == tmp_path


@pytest.mark.parametrize("kind", ["tmpfs", "unknown", "overlay"])
def test_persistent_override_has_no_silent_fallback(tmp_path: Path, kind: str) -> None:
    candidates = choices({PERSISTENT_ROOT: str(tmp_path)}, persistent=True)
    with (
        pytest.raises(OSError, match=PERSISTENT_ROOT),
        workspace(candidates, persistent=True, inspect=lambda _: Storage(kind)),
    ):
        pytest.fail("accepted unverified persistent storage")


@pytest.mark.parametrize("problem", [KeyboardInterrupt, OSError])
def test_interruption_preserves_the_parent_and_never_retries(
    tmp_path: Path,
    problem: type[BaseException],
) -> None:
    marker = tmp_path / "existing"
    marker.touch()
    env = {ROUTINE_ROOT: str(tmp_path), PERSISTENT_ROOT: str(tmp_path / "other")}
    candidates = choices(env, persistent=False)
    scope = workspace(candidates, persistent=False, inspect=lambda _: Storage("tmpfs"))

    def interrupt(base: Path) -> None:
        base.mkdir()
        (base / "state").touch()
        raise problem

    with pytest.raises(problem), scope as (base, _, _reason):
        interrupt(base)
    assert list(tmp_path.iterdir()) == [marker]
    assert not base.parent.exists()


def test_persistent_checks_the_created_workspace_again(tmp_path: Path) -> None:
    def changed(path: Path) -> Storage:
        if path == tmp_path:
            return Storage("xfs", persistent=True)
        return Storage("tmpfs")

    candidates = choices({PERSISTENT_ROOT: str(tmp_path)}, persistent=True)
    with (
        pytest.raises(OSError, match="Storage changed"),
        workspace(candidates, persistent=True, inspect=changed),
    ):
        pytest.fail("unexpected filesystem change accepted")
    assert not list(tmp_path.iterdir())


def test_relative_override_is_rejected() -> None:
    with pytest.raises(ValueError, match=ROUTINE_ROOT):
        next(choices({ROUTINE_ROOT: "relative"}, persistent=False))


def test_persistent_parent_is_not_the_disposable_path(tmp_path: Path) -> None:
    env = {PERSISTENT_ROOT: str(tmp_path), ROUTINE_ROOT: "ignored"}
    disk = Storage("xfs", persistent=True)
    roots = choices(env, persistent=True)
    with workspace(roots, persistent=True, inspect=lambda _: disk) as (base, _, reason):
        assert reason == PERSISTENT_ROOT
        assert base.parent.parent == tmp_path
