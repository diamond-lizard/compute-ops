#!/usr/bin/env python3
# Exercise the storage preflight boundary with make pytest.
"""Try the next candidate only before handing the workspace to the suite."""

from typing import TYPE_CHECKING

import pytest
from storage_probe import Storage
from temp_storage import PERSISTENT_ROOT, Choice, choices, workspace

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path


@pytest.mark.parametrize("persistent", [False, True])
@pytest.mark.parametrize("failure", ["capacity", "changed"])
def test_rejected_child_is_cleaned_before_trying_next_parent(
    tmp_path: Path,
    *,
    persistent: bool,
    failure: str,
) -> None:
    first = tmp_path / "first"
    second = tmp_path / "second"
    first.mkdir()
    second.mkdir()
    marker = first / "existing"
    marker.touch()
    storage = Storage("xfs", persistent=True) if persistent else Storage("tmpfs")

    def probe(path: Path) -> Storage:
        if path == second:
            assert list(first.iterdir()) == [marker]
        if path.parent != first:
            return storage
        if failure == "capacity":
            message = "Insufficient space after creation"
            raise OSError(message)
        return Storage("unknown")

    candidates = (Choice(p, p.name, ram_only=not persistent) for p in (first, second))
    with workspace(candidates, persistent=persistent, inspect=probe) as selected:
        base, observed, reason = selected
        assert base.parent.parent == second
        assert observed == storage
        assert reason == second.name
    assert list(first.iterdir()) == [marker]
    assert not list(second.iterdir())


def test_explicit_parent_reports_child_failure_without_fallback(tmp_path: Path) -> None:
    def probe(path: Path) -> Storage:
        if path == tmp_path:
            return Storage("xfs", persistent=True)
        message = "Child inspection failed"
        raise OSError(message)

    parents = choices({PERSISTENT_ROOT: str(tmp_path)}, persistent=True)
    with (
        pytest.raises(OSError, match="Child inspection failed"),
        workspace(parents, persistent=True, inspect=probe),
    ):
        pytest.fail("failed override must not fall back")
    assert not list(tmp_path.iterdir())


def test_suite_error_never_requests_a_second_candidate(tmp_path: Path) -> None:
    def parents() -> Iterator[Choice]:
        yield Choice(tmp_path, "first")
        pytest.fail("a suite failure must not restart selection")

    scope = workspace(parents(), persistent=False, inspect=lambda _: Storage("tmpfs"))
    message = "Test failure after handoff"
    with pytest.raises(OSError, match=message), scope:
        raise OSError(message)
    assert not list(tmp_path.iterdir())
